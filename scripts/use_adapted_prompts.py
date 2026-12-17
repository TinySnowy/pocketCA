"""Use Adaptive Data's enhanced prompts safely, and measure what it did to our answers.

python scripts/use_adapted_prompts.py --adapted data/adaptive/v11x_adapted.jsonl --train data/rows_v11x.train.jsonl \
    --out data/rows_v11xa.train.jsonl

The adapted file is Adaptive Data's output for v11x (recipe: prompt_rephrase + deduplication). For every row:
  - enhanced prompt: kept only if scripts/validate_rewrite.py's prompt checks pass against the original row (every
    amount, date, place, regime, gender, contract type and work week kept; no new number; deliberately dropped facts
    still missing; no added resignation/notice/F&F/retrenchment). Otherwise the original prompt stays.
  - completion: always our original, engine-verified one. The enhanced completion is never trained on; we only
    measure how many of them lost or changed an engine figure, for the dataset card.
Rows Adaptive Data removed as duplicates stay in the training file (they passed our own dedup).
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from validate_rewrite import validate  # noqa: E402
from payroll_engine.parse import rupee_amounts  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapted", required=True)
    ap.add_argument("--train", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = [json.loads(l) for l in Path(a.train).read_text().splitlines() if l.strip()]
    by_prompt = {r["prompt"].strip(): i for i, r in enumerate(rows)}
    adapted = [json.loads(l) for l in Path(a.adapted).read_text().splitlines() if l.strip()]
    reasons, comp = Counter(), Counter()
    out = list(rows)
    seen = set()
    for x in adapted:
        op = (x.get("original_prompt") or "").strip()
        i = by_prompt.get(op)
        if i is None:
            reasons["no matching original row"] += 1; continue
        seen.add(i)
        r = rows[i]
        ep = (x.get("enhanced_prompt") or "").strip()
        if not ep or ep == op:
            reasons["prompt unchanged"] += 1
        else:
            answer = r["completion"].split("**Answer**", 1)[1].strip() if "**Answer**" in r["completion"] else None
            if answer is None:      # general rows have no working split; v11x has none, but stay safe
                reasons["no answer split"] += 1
            else:
                why, merged = validate(r, {"prompt": ep, "answer": answer})
                if why:
                    reasons[f"rejected: {why.split(' [')[0][:40]}"] += 1
                else:
                    out[i] = {**r, "prompt": ep, "meta": {**r["meta"], "prompt_source": "adaptive_data"}}
                    reasons["enhanced prompt kept"] += 1
        ec = x.get("enhanced_completion") or ""
        if ec:   # measurement only: did the platform's rewrite keep our engine figures?
            gold = set(rupee_amounts(r["completion"]))
            got = set(rupee_amounts(ec))
            comp["completions compared"] += 1
            comp["lost an engine figure"] += bool(gold - got)
            comp["added a figure not in ours"] += bool(got - gold)
            comp["dropped the Working section"] += "**Working**" not in ec
    reasons["not returned by Adaptive Data (dedup)"] = len(rows) - len(seen)
    Path(a.out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in out) + "\n")
    print("prompts:", dict(reasons.most_common()))
    print("enhanced completions (not trained on):", dict(comp))
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
