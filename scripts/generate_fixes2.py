"""Second targeted batch (17 Dec 2026): families where run 4 slipped once in the Gemini family test.
leave encashment (multiplied monthly pay by days), joining-bonus clawback (misread pro-rata), EPF withdrawal near
the ₹50,000 TDS threshold (compared ₹1,98,000 with ₹50,000 wrongly). Same samplers and engine as generate.py.

python scripts/generate_fixes2.py --seed 500 --out data/rows_fixes2.jsonl
"""
import argparse, json, random, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from payroll_engine.families import ask, more as mo  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--seed", type=int, required=True); ap.add_argument("--out", required=True)
ap.add_argument("--n", type=int, default=100); a = ap.parse_args()
rng = random.Random(a.seed); child = lambda: random.Random(rng.getrandbits(64))
rows = [ask.leave_missing_policy(child()) for _ in range(a.n)] + [mo.clawback_case(child()) for _ in range(a.n)]
near = 0
while near < a.n:
    r = mo.epf_withdrawal(child())
    if 20000 <= r.facts["balance"] <= 250000 and r.facts["years"] < 5:
        rows.append(r); near += 1
out = []
for i, r in enumerate(rows):
    j = r.to_json(a.seed, i, "working"); j["meta"]["fix"] = "fixes2"; out.append(j)
Path(a.out).write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n")
print(len(out), Counter(x["meta"]["family"] for x in out))
