"""Verification gate (CLAUDE.md pipeline step 7).

python scripts/gate.py data/rows_v0.jsonl --out data/rows_v0.gated.jsonl

Drops a row when:
  - number:  a ₹ figure in the completion is neither an engine number nor a rule constant
  - fact:    a numeric fact from meta is missing from the prompt (parse-back)
  - ask:     an ask-don't-guess row has no Missing facts section
  - leak:    the prompt is a near-duplicate of a 33-case prompt
  - dup:     exact or MinHash ≥ 0.85 duplicate of an earlier prompt
Reports drop counts by reason, plus word-count warnings (house style is 150–350 words).
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

from datasketch import MinHash, MinHashLSH

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from payroll_engine.parse import amounts, rupee_amounts  # noqa: E402

# statutory constants an answer may quote without an engine computation behind them
RULE_CONSTANTS = {75000, 50000, 60000, 1200000, 500000, 10000, 2000000, 25000, 15000, 21000, 7000, 12500, 18000, 150000,
                  # PT slab bounds and monthly / half-yearly rates (engine.pt_month, pt_tamil_nadu_halfyear);
                  # EPF September ceiling shares (16/30 of ₹15,000, 14/30 of ₹25,000)
                  7500, 6000, 9000, 12000, 20000, 30000, 40000, 45000, 60000, 75000, 100000,
                  100, 175, 200, 300, 150, 110, 130, 140, 170, 208, 180, 425, 930, 1025, 1250, 8000, 11667,
                  1800, 2360, 3000,   # PF at the ceiling: a month to Aug, Sep prorated, a month from Oct
                  250000, 400000, 800000, 1000000, 1600000, 2000000, 2400000, 1275000, 2500000}   # slab bounds; ₹25L leave-encashment cap
DUP_THRESHOLD = 0.85
NUM_PERM = 128


def shingles(text: str, k: int = 5) -> set[str]:
    t = re.sub(r"\s+", " ", text.lower())
    return {t[i:i + k] for i in range(max(1, len(t) - k + 1))}


def minhash(text: str) -> MinHash:
    m = MinHash(num_perm=NUM_PERM)
    for s in shingles(text):
        m.update(s.encode())
    return m


def numeric_facts(facts: dict) -> list[int]:
    return [v for v in facts.values() if isinstance(v, int) and not isinstance(v, bool) and v >= 100]


def check_row(row: dict) -> str | None:
    meta = row["meta"]
    allowed = set(meta["engine_numbers"]) | RULE_CONSTANTS | set(numeric_facts(meta["facts"]))
    bad = [x for x in rupee_amounts(row["completion"] + "\n" + row.get("reasoning", "")) if x not in allowed]
    if bad:
        return f"number:{bad[:3]}"
    in_prompt = set(amounts(row["prompt"], min_value=1))
    missing = [v for v in numeric_facts(meta["facts"]) if v not in in_prompt]
    if missing:
        return f"fact:{missing[:3]}"
    if meta["dropped"] and "**Missing facts**" not in row["completion"]:
        return "ask:no-missing-section"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = [json.loads(l) for l in Path(a.path).read_text().splitlines() if l.strip()]

    test_lsh = MinHashLSH(threshold=DUP_THRESHOLD, num_perm=NUM_PERM)
    for c in json.loads((ROOT / "data" / "test_cases.json").read_text()):
        test_lsh.insert(c["id"], minhash(c["prompt"]))

    lsh = MinHashLSH(threshold=DUP_THRESHOLD, num_perm=NUM_PERM)
    seen_exact, seen_completion, kept, reasons, examples = set(), set(), [], Counter(), {}
    words = []
    for i, row in enumerate(rows):
        reason = check_row(row)
        if reason is None:
            mh = minhash(row["prompt"])
            norm = re.sub(r"\s+", " ", row["prompt"].lower()).strip()
            if test_lsh.query(mh):
                reason = "leak"
            elif norm in seen_exact or lsh.query(mh) or row["completion"] in seen_completion:
                reason = "dup"
            else:
                seen_exact.add(norm)
                seen_completion.add(row["completion"])
                lsh.insert(str(i), mh)
        if reason:
            key = reason.split(":")[0]
            reasons[key] += 1
            examples.setdefault(key, (row["meta"]["family"], reason))
            continue
        kept.append(row)
        words.append(len(row["completion"].split()))

    Path(a.out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in kept) + "\n")
    print(f"in {len(rows)}  kept {len(kept)}  dropped {len(rows) - len(kept)}")
    for k, v in reasons.most_common():
        print(f"  drop {k:7} {v:5}   e.g. {examples[k]}")
    if words:
        short = sum(w < 150 for w in words)
        long_ = sum(w > 350 for w in words)
        print(f"words: min {min(words)} median {sorted(words)[len(words) // 2]} max {max(words)}; "
              f"<150: {short}, >350: {long_}")
    print("kept by family:", Counter(r["meta"]["family"] for r in kept).most_common())


if __name__ == "__main__":
    main()
