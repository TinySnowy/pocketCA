"""Generate engine-labelled rows: python scripts/generate.py --seed 1 --n 500 --out data/rows_v0.jsonl"""
import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from payroll_engine.families import ask, exit as ex, more as mo, switch as sw  # noqa: E402

# (sampler, weight). Weights target CLAUDE.md's ~45/40/15 mix (switch / exit / ask-don't-guess).
FAMILIES = [
    # switch and TDS: 45
    (sw.two_employers, 13), (sw.form122, 7), (sw.bonus_near_rebate, 6), (sw.old_regime_switch, 4),
    (mo.form122_undeclared, 4), (mo.epf_ceiling, 3), (mo.pt_two_states, 3), (mo.offer_compare, 3), (mo.regime_at_filing, 2),
    # exit and F&F: 40
    (ex.gratuity_case, 10), (ex.fnf, 6), (ex.deduction_cap_case, 4), (ex.retrenchment_case, 5),
    (ex.notice_recovery_case, 4), (ex.statutory_bonus_case, 3), (mo.epf_withdrawal, 3), (mo.fnf_timelines, 2),
    (mo.clawback_case, 3),
    # ask, don't guess: 15
    (ask.switch_missing_regime, 3), (ask.switch_missing_prev_tds, 3), (ask.form122_missing_prev, 3),
    (ask.gratuity_missing_type, 3), (ask.leave_missing_policy, 3),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--format", default="base", choices=["base", "steps", "think", "working"],
                    help="base: house style | steps: granular arithmetic as the steps | think: arithmetic as reasoning")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    samplers, weights = zip(*FAMILIES)
    rows = []
    for i in range(a.n):
        f = rng.choices(samplers, weights)[0]
        # each row gets its own child seed so a row is reproducible on its own
        row = f(random.Random(rng.getrandbits(64)))
        rows.append(row.to_json(a.seed, i, a.format))
    Path(a.out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    print(f"wrote {len(rows)} rows to {a.out}")
    print(Counter(r["meta"]["family"] for r in rows).most_common())


if __name__ == "__main__":
    main()
