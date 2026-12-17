"""Audit gold traces as a chain: every ₹ figure on a Working line must come from the prompt, a rule constant or
an earlier Working line; every ₹ figure in the Answer must come from the Working. A figure that appears without
working is one the model has to produce in its head, which is where tuned arms go wrong.

python scripts/audit_chain.py data/rows_v7_working.train.jsonl [--show 2]
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from payroll_engine.parse import amounts, rupee_amounts  # noqa: E402
from check_numbers import CONSTANTS  # noqa: E402
from gate import numeric_facts  # noqa: E402


def near(x, pool):
    return any(abs(x - p) <= 1 for p in pool)


def audit(row):
    """[(where, figure, line)] for every figure that arrives without working."""
    working, answer = row["completion"].split("**Answer**", 1)
    have = set(amounts(row["prompt"], min_value=1)) | CONSTANTS | set(numeric_facts(row["meta"]["facts"]))
    gaps = []
    for line in working.splitlines()[1:]:
        lhs = re.split(r"=|→", line)[0]            # what's left of "=" (or "→" on a rounding line) is the input
        for x in rupee_amounts(lhs):
            if x >= 100 and not near(x, have):
                gaps.append(("working", x, line.strip()))
        have |= set(rupee_amounts(line))
    for x in rupee_amounts(answer):
        if x >= 100 and not near(x, have):
            gaps.append(("answer", x, ""))
    return gaps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--show", type=int, default=1)
    a = ap.parse_args()
    rows = [json.loads(l) for l in Path(a.file).read_text().splitlines() if l.strip()]
    n, bad, ex = Counter(), Counter(), defaultdict(list)
    for r in rows:
        f = r["meta"]["family"]; n[f] += 1
        g = audit(r)
        if g:
            bad[f] += 1
            if len(ex[f]) < a.show:
                ex[f].append(g[0])
    for f in sorted(n, key=lambda f: -bad[f] / n[f]):
        if bad[f]:
            print(f"{f:28} {bad[f]:4}/{n[f]:<4} {bad[f] / n[f]:5.0%}   e.g. {ex[f]}")
    print(f"rows with a figure that arrives without working: {sum(bad.values())}/{len(rows)}; "
          f"clean families: {sum(1 for f in n if not bad[f])}/{len(n)}")


if __name__ == "__main__":
    main()
