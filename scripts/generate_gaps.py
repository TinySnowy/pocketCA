"""Targeted rows for three coverage gaps found in v11 (verified against row metadata, 17 Dec 2026):

  - low salaries in professional-tax rows (no first salary below ₹15,000; KA/TG/MH lower bands barely seen)
  - F&F timeline questions asked before anything is late (all 88 v11 rows were 15-100 days late)
  - refunds at filing (59 of 867 switch rows with a final balance, 7%)

python scripts/generate_gaps.py --seed 300 --out data/rows_gaps.jsonl

Same engine, samplers and renderer as scripts/generate.py; the samplers' defaults are untouched (regenerating v10
from seed 6 is byte-identical). Refund rows use the unchanged two_employers sampler and keep only engine refunds.
"""
import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from payroll_engine.families import more as mo, switch as sw  # noqa: E402


def refund_row(rng: random.Random):
    for _ in range(500):
        row = sw.two_employers(random.Random(rng.getrandbits(64)))
        if row.values.get("balance", 0) < 0:
            return row
    raise RuntimeError("no refund scenario in 500 draws")


PLAN = [
    ("pt_low", 100, lambda r: mo.pt_two_states(r, lo=8000, hi=30000)),
    ("fnf_early", 50, lambda r: mo.fnf_timelines(r, mode="early")),
    ("fnf_between", 50, lambda r: mo.fnf_timelines(r, mode="between")),
    ("refund", 100, refund_row),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    rows, i = [], 0
    for tag, n, fn in PLAN:
        for _ in range(n):
            row = fn(random.Random(rng.getrandbits(64)))
            j = row.to_json(a.seed, i, "working")
            j["meta"]["gap"] = tag
            rows.append(j); i += 1
    Path(a.out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    print(f"wrote {len(rows)} rows to {a.out}")
    print(Counter((r["meta"]["gap"], r["meta"]["family"]) for r in rows).most_common())


if __name__ == "__main__":
    main()
