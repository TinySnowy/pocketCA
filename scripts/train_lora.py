"""LoRA SFT of Qwen3.5-4B on our rows, as a local proxy for AutoScientist (CLAUDE.md section 7).

python scripts/train_lora.py --train data/rows_v2.train.jsonl --model <Qwen3.5-4B dir> --out <adapter dir> [--limit N]

- Chat format with thinking off (the same as evaluation); loss on the answer tokens only.
- LoRA on the language model's linear layers; the vision tower is untouched.
- Saves a standard PEFT adapter (usable by vLLM and for merging).
"""
import argparse
import json
import math
import random
import re
from pathlib import Path

import torch
from peft import LoraConfig, get_peft_model
from transformers import (AutoModelForImageTextToText, AutoTokenizer, Trainer, TrainingArguments,
                          set_seed)


def encode(tok, prompt: str, completion: str, max_len: int, reasoning: str | None = None, robust: bool = False):
    """Prompt via the chat template; the completion is everything after it. With `reasoning`, the
    calculation goes in the thinking block (thinking on); without it, thinking is off.
    robust: the thinking-on prompt (ends "<think>\n") with an empty think block, so the model itself learns to
    emit "</think>" and then the answer. It then answers the same way whether it's served with thinking on or off."""
    msgs = [{"role": "user", "content": prompt}]
    think = reasoning is not None or robust
    prompt_text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=think)
    reply = {"role": "assistant", "content": completion, **({"reasoning_content": reasoning} if think else {})}
    full_text = tok.apply_chat_template(msgs + [reply], tokenize=False, enable_thinking=think)
    assert full_text.startswith(prompt_text), "chat template: prompt is not a prefix of the full conversation"
    p_ids = tok(prompt_text, add_special_tokens=False)["input_ids"]
    c_ids = tok(full_text[len(prompt_text):], add_special_tokens=False)["input_ids"]
    ids = (p_ids + c_ids)[:max_len]
    labels = ([-100] * len(p_ids) + c_ids)[:max_len]
    return {"input_ids": ids, "labels": labels}


class Collator:
    def __init__(self, pad_id: int):
        self.pad_id = pad_id

    def __call__(self, batch):
        n = max(len(b["input_ids"]) for b in batch)
        ids = torch.full((len(batch), n), self.pad_id, dtype=torch.long)
        labels = torch.full((len(batch), n), -100, dtype=torch.long)
        mask = torch.zeros((len(batch), n), dtype=torch.long)
        for i, b in enumerate(batch):
            k = len(b["input_ids"])
            ids[i, :k] = torch.tensor(b["input_ids"])
            labels[i, :k] = torch.tensor(b["labels"])
            mask[i, :k] = 1
        return {"input_ids": ids, "labels": labels, "attention_mask": mask}


def language_lora_targets(model) -> str:
    """Regex for every nn.Linear in the language model (not the vision tower or lm_head)."""
    leaves = {name.split(".")[-1] for name, mod in model.named_modules()
              if isinstance(mod, torch.nn.Linear) and "language_model" in name and "visual" not in name}
    return r".*language_model.*\.(" + "|".join(sorted(map(re.escape, leaves))) + r")$"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0, help="use only the first N rows (after shuffling)")
    ap.add_argument("--epochs", type=float, default=2)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--r", type=int, default=16)
    ap.add_argument("--alpha", type=int, default=32)
    ap.add_argument("--bs", type=int, default=4)
    ap.add_argument("--grad-accum", type=int, default=4)
    ap.add_argument("--max-len", type=int, default=2048)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--robust", action="store_true", help="thinking-on prompt + empty think block (see encode)")
    a = ap.parse_args()
    set_seed(a.seed)

    rows = [json.loads(l) for l in Path(a.train).read_text().splitlines() if l.strip()]
    random.Random(a.seed).shuffle(rows)
    if a.limit:
        rows = rows[:a.limit]
    tok = AutoTokenizer.from_pretrained(a.model)
    data = [encode(tok, r["prompt"], r["completion"], a.max_len, r.get("reasoning"), a.robust) for r in rows]
    lens = sorted(len(d["input_ids"]) for d in data)
    print(f"rows {len(data)} | tokens median {lens[len(lens) // 2]} max {lens[-1]} | "
          f"truncated {sum(1 for r in rows if len(encode(tok, r['prompt'], r['completion'], 10**9, r.get('reasoning'), a.robust)['input_ids']) > a.max_len)}")

    model = AutoModelForImageTextToText.from_pretrained(a.model, dtype=torch.bfloat16)
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    targets = language_lora_targets(model)
    print("LoRA targets:", targets)
    model = get_peft_model(model, LoraConfig(r=a.r, lora_alpha=a.alpha, lora_dropout=0.05, target_modules=targets,
                                             task_type="CAUSAL_LM"))
    model.print_trainable_parameters()

    total_steps = math.ceil(len(data) / (a.bs * a.grad_accum)) * a.epochs
    args = TrainingArguments(output_dir=a.out, per_device_train_batch_size=a.bs, gradient_accumulation_steps=a.grad_accum,
                             num_train_epochs=a.epochs, learning_rate=a.lr, lr_scheduler_type="cosine",
                             warmup_steps=max(1, int(0.03 * total_steps)),  # transformers 5 dropped warmup_ratio
                             bf16=True, logging_steps=10, save_strategy="no", report_to="none", seed=a.seed,
                             remove_unused_columns=False, dataloader_num_workers=2)
    Trainer(model=model, args=args, train_dataset=data, data_collator=Collator(tok.pad_token_id or tok.eos_token_id)).train()
    model.save_pretrained(a.out)
    tok.save_pretrained(a.out)
    (Path(a.out) / "run_args.json").write_text(json.dumps(vars(a), indent=2))
    print("saved adapter to", a.out)


if __name__ == "__main__":
    main()
