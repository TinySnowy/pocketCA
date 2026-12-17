"""Batched answers with transformers (vLLM isn't usable on this server's CUDA 12.8 driver).

python scripts/eval_hf.py --model <Qwen3.5-4B dir> [--lora <adapter dir>] --out <answers.jsonl> \
    --heldout <heldout.jsonl> --cases <test_cases.json> [--bs 24] [--max-new 1536]

Greedy decoding with thinking off, identical for every model, so base and tuned are compared alike.
--sample uses Qwen's recommended sampling instead (model card; presence penalty on generated tokens, as in vLLM),
to check that an answer survives the decoding AutoScientist is likely to use.
Output rows match scripts/score_eval.py: {set, id, prompt, answer, finish_reason, tokens}.
"""
import argparse
import json
import time
from pathlib import Path

import torch
from transformers import AutoModelForImageTextToText, AutoTokenizer, LogitsProcessor, LogitsProcessorList

# Qwen3.5-4B model card recommendations
SAMPLING = {True: dict(temperature=1.0, top_p=0.95, top_k=20, presence=1.5),
            False: dict(temperature=0.7, top_p=0.8, top_k=20, presence=1.5)}


class PresencePenalty(LogitsProcessor):
    """Subtract a flat penalty from every token already generated (prompt tokens are not penalised)."""

    def __init__(self, penalty, prompt_len):
        self.penalty, self.prompt_len = penalty, prompt_len

    def __call__(self, input_ids, scores):
        gen = input_ids[:, self.prompt_len:]
        if gen.shape[1]:
            seen = torch.zeros_like(scores, dtype=torch.bool).scatter_(1, gen, True)
            scores = scores - self.penalty * seen
        return scores


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--lora")
    ap.add_argument("--out", required=True)
    ap.add_argument("--heldout", required=True)
    ap.add_argument("--cases", required=True)
    ap.add_argument("--bs", type=int, default=24)
    ap.add_argument("--max-new", type=int, default=1536)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--think", action="store_true", help="thinking on; reasoning is split from the answer")
    ap.add_argument("--sample", action="store_true", help="Qwen's recommended sampling instead of greedy")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--system", help="file with a system prompt prepended to every question (default: none)")
    a = ap.parse_args()
    sys_msg = [{"role": "system", "content": Path(a.system).read_text().strip()}] if a.system else []

    items = [{"set": "heldout", "id": f"h{i}", "prompt": r["prompt"]}
             for i, r in enumerate(json.loads(l) for l in Path(a.heldout).read_text().splitlines() if l.strip())]
    items += [{"set": "cases", "id": c["id"], "prompt": c["prompt"]} for c in json.loads(Path(a.cases).read_text())]
    if a.limit:
        items = items[:a.limit]

    tok = AutoTokenizer.from_pretrained(a.model, padding_side="left")
    model = AutoModelForImageTextToText.from_pretrained(a.model, dtype=torch.bfloat16).to("cuda").eval()
    if a.lora:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, a.lora).merge_and_unload().eval()
    texts = [tok.apply_chat_template(sys_msg + [{"role": "user", "content": it["prompt"]}], tokenize=False,
                                     add_generation_prompt=True, enable_thinking=a.think) for it in items]
    order = sorted(range(len(items)), key=lambda i: len(texts[i]))
    done = {}
    t0 = time.time()
    for b in range(0, len(order), a.bs):
        idx = order[b:b + a.bs]
        enc = tok([texts[i] for i in idx], return_tensors="pt", padding=True, add_special_tokens=False).to("cuda")
        kw = dict(do_sample=False)
        if a.sample:
            torch.manual_seed(a.seed + b)
            sp = SAMPLING[a.think]
            kw = dict(do_sample=True, temperature=sp["temperature"], top_p=sp["top_p"], top_k=sp["top_k"],
                      logits_processor=LogitsProcessorList([PresencePenalty(sp["presence"], enc["input_ids"].shape[1])]))
        with torch.no_grad():
            out = model.generate(**enc, max_new_tokens=a.max_new, pad_token_id=tok.pad_token_id, **kw)
        for j, i in enumerate(idx):
            gen = out[j, enc["input_ids"].shape[1]:]
            n = int((gen != tok.pad_token_id).sum())
            text = tok.decode(gen, skip_special_tokens=True)
            reasoning = ""
            if a.think and "</think>" in text:
                reasoning, text = text.split("</think>", 1)
            done[i] = {"answer": text.strip(), "reasoning": reasoning.replace("<think>", "").strip(),
                       "finish_reason": "length" if n >= a.max_new else "stop", "tokens": n}
        print(f"{min(b + a.bs, len(order))}/{len(order)} answers, {time.time() - t0:.0f}s", flush=True)
    with open(a.out, "w") as f:
        for i, it in enumerate(items):
            f.write(json.dumps({**it, **done[i]}, ensure_ascii=False) + "\n")
    print(f"wrote {len(items)} answers to {a.out}")


if __name__ == "__main__":
    main()
