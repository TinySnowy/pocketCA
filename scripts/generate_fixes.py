"""Targeted rows for the families run 1 got wrong most on held-out (17 Dec 2026, current-rules gold):
gratuity add-back (40%: skipped the 50% add-back), EPF withdrawal (47%: mixed up nil / 10% / 20% TDS) and
professional tax across states (38%: invented PT for no-PT states, missed West Bengal's October revision).

python scripts/generate_fixes.py --seed 400 --out data/rows_fixes.jsonl

Same samplers, engine and renderer as scripts/generate.py (defaults untouched). Rows are drawn with the unchanged
samplers and kept by rejection so each target is balanced: add-back rows only where the add-back is non-zero; EPF
rows evenly across the four TDS outcomes; PT rows as drawn.
"""
import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from payroll_engine.families import exit as ex, more as mo  # noqa: E402


def epf_case(row) -> str:
    f, v = row.facts, row.values
    if f["years"] >= 5:
        return "nil_5y"
    if v["tds"] == 0:
        return "nil_under_50k"
    return "pan_10" if abs(v["tds"] - 0.10 * f["balance"]) < 2 else "nopan_20"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=200)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    child = lambda: random.Random(rng.getrandbits(64))
    rows = []
    # gratuity add-back: only rows whose working actually adds allowances back
    while sum(r.family == "gratuity_addback" for r in rows) < a.n:
        r = ex.gratuity_case(child())
        if r.family == "gratuity_addback" and any("Add-back:" in l and "= ₹0" not in l for l in r.calc):
            rows.append(r)
    # EPF withdrawal: balanced across the four outcomes
    quota, got = a.n // 4, Counter()
    while sum(got.values()) < 4 * quota:
        r = mo.epf_withdrawal(child())
        k = epf_case(r)
        if got[k] < quota:
            got[k] += 1; rows.append(r)
    # professional tax across two states
    rows += [mo.pt_two_states(child()) for _ in range(a.n)]
    out = []
    for i, r in enumerate(rows):
        j = r.to_json(a.seed, i, "working"); j["meta"]["fix"] = r.family; out.append(j)
    Path(a.out).write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n")
    print(f"wrote {len(out)} rows to {a.out}; EPF cases {dict(got)}")
    print(Counter(x["meta"]["family"] for x in out))


if __name__ == "__main__":
    main()
