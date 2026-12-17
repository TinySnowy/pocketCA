"""Build train / held-out files with no near-duplicates across them (CLAUDE.md rule 6).

python scripts/split.py --train data/rows_v2.gated.jsonl --heldout-seed 100 --heldout-n 600 --heldout-name heldout_v2

Held-out rows come from a separate seed, pass the same gate, and live in data/heldout/ (git-ignored,
never uploaded). Any training row whose prompt is a near-duplicate (MinHash ≥ 0.85) of a prompt in any held-out
file in data/heldout/ is dropped from training.
"""
import argparse
import json
import random
import subprocess
import sys
from pathlib import Path

from datasketch import MinHashLSH

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from gate import DUP_THRESHOLD, NUM_PERM, minhash  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--heldout-seed", type=int, default=100)
    ap.add_argument("--heldout-n", type=int, default=600)
    ap.add_argument("--heldout-name",
                    help="build a new held-out set under this stem (never overwrites); omit to only dedupe "
                         "against the held-out sets that already exist")
    a = ap.parse_args()
    hdir = ROOT / "data" / "heldout"
    hdir.mkdir(parents=True, exist_ok=True)
    if a.heldout_name:
        raw, gated = hdir / f"{a.heldout_name}_raw.jsonl", hdir / f"{a.heldout_name}.jsonl"
        if gated.exists():
            sys.exit(f"{gated} exists; earlier arms were scored on it. Pick a new --heldout-name.")
        py = sys.executable
        subprocess.run([py, str(ROOT / "scripts/generate.py"), "--seed", str(a.heldout_seed), "--n", str(a.heldout_n),
                        "--out", str(raw)], check=True, stdout=subprocess.DEVNULL)
        subprocess.run([py, str(ROOT / "scripts/gate.py"), str(raw), "--out", str(gated)], check=True,
                       stdout=subprocess.DEVNULL)
        print(f"held-out: {len(gated.read_text().splitlines())} rows → {gated.relative_to(ROOT)}")
    lsh = MinHashLSH(threshold=DUP_THRESHOLD, num_perm=NUM_PERM)
    # every held-out set, old and new, so no training row leaks into any of them
    k = 0
    for f in sorted(hdir.glob("*.jsonl")):
        if f.stem.endswith("_raw"):
            continue
        for l in f.read_text().splitlines():
            if l.strip():
                lsh.insert(f"h{k}", minhash(json.loads(l)["prompt"])); k += 1
    train = [json.loads(l) for l in Path(a.train).read_text().splitlines() if l.strip()]
    kept = [r for r in train if not lsh.query(minhash(r["prompt"]))]
    out = Path(a.train).with_name(Path(a.train).stem.replace(".gated", "") + ".train.jsonl")
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in kept) + "\n")
    print(f"train: {len(train)} in, {len(train) - len(kept)} dropped as near-duplicates of held-out, {len(kept)} → {out}")


if __name__ == "__main__":
    main()
