"""Merge an AutoScientist LoRA into Qwen/Qwen3.5-4B and write a release folder, then smoke-test it.

python scripts/merge_release.py --base <Qwen3.5-4B dir @ 851bf6e8> --lora <adapter dir> --out <release dir>

Writes: merged weights (safetensors), the base model's tokenizer / processor / chat-template files, and the adapter
itself under adapter/ with base_model_name_or_path pointed at Qwen/Qwen3.5-4B (AutoScientist writes its training
provider's private copy, togethercomputer/Qwen3.5-4B). The smoke test loads the merged folder fresh and checks that
greedy answers match the base+adapter answers token for token on two prompts, with thinking off (the mode the
model was trained and evaluated in).
"""
import argparse
import json
import shutil
from pathlib import Path

import torch
from transformers import AutoModelForImageTextToText, AutoTokenizer

PROMPTS = ["switched jobs in oct. old co paid 9L apr-sep, new co 9L oct-mar, both cut 0 tds. new regime. do i owe anything?",
           "Leaving my job. last basic ₹47,500/month. worked here 4 years 3 months. HR says no gratuity before 5 years. True?"]


def generate(model, tok, prompts):
    texts = [tok.apply_chat_template([{"role": "user", "content": p}], tokenize=False, add_generation_prompt=True,
                                     enable_thinking=False) for p in prompts]
    outs = []
    for t in texts:
        enc = tok(t, return_tensors="pt", add_special_tokens=False).to("cuda")
        with torch.no_grad():
            o = model.generate(**enc, max_new_tokens=700, do_sample=False, pad_token_id=tok.pad_token_id)
        outs.append(tok.decode(o[0, enc["input_ids"].shape[1]:], skip_special_tokens=True))
    return outs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--lora", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    from peft import PeftModel
    tok = AutoTokenizer.from_pretrained(a.base)
    model = AutoModelForImageTextToText.from_pretrained(a.base, dtype=torch.bfloat16).to("cuda").eval()
    model = PeftModel.from_pretrained(model, a.lora).merge_and_unload().eval()
    ref = generate(model, tok, PROMPTS)
    model.save_pretrained(out, safe_serialization=True)
    for f in Path(a.base).iterdir():   # tokenizer, processor and chat-template files from the official base
        if f.is_file() and not f.name.startswith("model") and f.name not in ("config.json", "README.md", "generation_config.json"):
            shutil.copy(f, out / f.name)
    ad = out / "adapter"; ad.mkdir(exist_ok=True)
    for f in ("adapter_model.safetensors", "adapter_config.json"):
        shutil.copy(Path(a.lora) / f, ad / f)
    cfg = json.loads((ad / "adapter_config.json").read_text())
    cfg["base_model_name_or_path"] = "Qwen/Qwen3.5-4B"
    (ad / "adapter_config.json").write_text(json.dumps(cfg, indent=2))
    del model; torch.cuda.empty_cache()
    m2 = AutoModelForImageTextToText.from_pretrained(out, dtype=torch.bfloat16).to("cuda").eval()
    got = generate(m2, AutoTokenizer.from_pretrained(out), PROMPTS)
    for p, r, g in zip(PROMPTS, ref, got):
        print("MATCH" if r == g else "DIFFERS", "|", p[:60])
        print("   ", g[:400].replace("\n", " | "))
    print("files:", sorted(x.name for x in out.iterdir()))


if __name__ == "__main__":
    main()
