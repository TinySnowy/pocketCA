"""Generate answers with vLLM for the held-out rows and the 33 test cases (base or base + LoRA).

python scripts/eval_model.py --model <Qwen3.5-4B dir> [--lora <adapter dir>] --out <answers.jsonl> \
    --heldout data/heldout/heldout.jsonl --cases data/test_cases.json

Thinking off, Qwen's recommended non-thinking sampling (CLAUDE.md section 8), the same settings for every model.
Scoring happens locally with scripts/score_eval.py.
"""
import argparse
import json
from pathlib import Path

from vllm import LLM, SamplingParams
from vllm.lora.request import LoRARequest

REC_NOTHINK = dict(temperature=0.7, top_p=0.8, top_k=20, min_p=0.0, presence_penalty=1.5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--lora")
    ap.add_argument("--out", required=True)
    ap.add_argument("--heldout", required=True)
    ap.add_argument("--cases", required=True)
    ap.add_argument("--max-tokens", type=int, default=2048)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    items = [{"set": "heldout", "id": f"h{i}", "prompt": r["prompt"]}
             for i, r in enumerate(json.loads(l) for l in Path(a.heldout).read_text().splitlines() if l.strip())]
    items += [{"set": "cases", "id": c["id"], "prompt": c["prompt"]} for c in json.loads(Path(a.cases).read_text())]

    llm = LLM(model=a.model, dtype="bfloat16", max_model_len=8192, gpu_memory_utilization=0.85, seed=a.seed,
              enable_lora=bool(a.lora), max_lora_rank=64, limit_mm_per_prompt={"image": 0, "video": 0})
    sp = SamplingParams(max_tokens=a.max_tokens, seed=a.seed, **REC_NOTHINK)
    lora = LoRARequest("payroll", 1, a.lora) if a.lora else None
    convs = [[{"role": "user", "content": it["prompt"]}] for it in items]
    outs = llm.chat(convs, sp, lora_request=lora, chat_template_kwargs={"enable_thinking": False})
    with open(a.out, "w") as f:
        for it, o in zip(items, outs):
            c = o.outputs[0]
            f.write(json.dumps({**it, "answer": c.text, "finish_reason": c.finish_reason, "tokens": len(c.token_ids)},
                               ensure_ascii=False) + "\n")
    print(f"wrote {len(items)} answers to {a.out}")


if __name__ == "__main__":
    main()
