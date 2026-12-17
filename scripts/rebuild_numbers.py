"""Rebuild the full engine numbers (trace intermediates included) for a held-out file made before traces existed.

python scripts/rebuild_numbers.py data/heldout/heldout.jsonl --seed 100

generate.py gives row i the child seed rng.getrandbits(64) after one rng.choices call, whatever the family list,
so each row is re-run from its own seed through every sampler; the one whose prompt matches the stored prompt
exactly is the same scenario, and its engine numbers are kept. Rows that don't match are reported, not guessed.
Writes <file stem>.numbers.json: {row index: [engine numbers]}.
"""
import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from generate import FAMILIES  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--seed", type=int, required=True)
    a = ap.parse_args()
    held = [json.loads(l) for l in Path(a.file).read_text().splitlines() if l.strip()]
    n = max(r["meta"]["idx"] for r in held) + 1
    rng = random.Random(a.seed)
    seeds = []
    for _ in range(n):
        rng.random()                       # what rng.choices(samplers, weights) consumes
        seeds.append(rng.getrandbits(64))
    out, miss = {}, []
    for i, r in enumerate(held):
        s = seeds[r["meta"]["idx"]]
        for f, _ in FAMILIES:
            try:
                row = f(random.Random(s))
            except Exception:
                continue
            if row.prompt == r["prompt"] and row.family == r["meta"]["family"]:
                out[i] = sorted(row.to_json(a.seed, r["meta"]["idx"], "working")["meta"]["engine_numbers"])
                break
        else:
            miss.append((i, r["meta"]["family"]))
    dest = Path(a.file).with_suffix(".numbers.json")
    dest.write_text(json.dumps(out))
    print(f"rebuilt {len(out)}/{len(held)} rows → {dest}; unmatched {len(miss)} {miss[:10]}")


if __name__ == "__main__":
    main()
