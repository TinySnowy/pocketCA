"""Write the Adaption upload file (prompt + completion only) from a training file, after a final leak check.

python scripts/export_upload.py --train data/rows_v11.train.jsonl --out data/upload/v11_full.jsonl

Rewritten prompts are new text, so the held-out check from split.py is repeated here: any row whose prompt is a
near-duplicate (MinHash >= gate.DUP_THRESHOLD) of a held-out prompt (data/heldout/*.jsonl) or one of the 33 test-case
prompts is dropped, as are exact duplicate prompts within the file. Also checks that every completion keeps the
working-first shape.
"""
import argparse
import json
import sys
from pathlib import Path

from datasketch import MinHashLSH

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from gate import DUP_THRESHOLD, NUM_PERM, minhash  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    lsh = MinHashLSH(threshold=DUP_THRESHOLD, num_perm=NUM_PERM)
    k = 0
    for f in sorted((ROOT / "data/heldout").glob("*.jsonl")):
        if f.stem.endswith("_raw"):
            continue
        for l in f.read_text().splitlines():
            if l.strip():
                lsh.insert(f"h{k}", minhash(json.loads(l)["prompt"])); k += 1
    for c in json.loads((ROOT / "data/test_cases.json").read_text()):
        lsh.insert(f"t{c['id']}", minhash(c["prompt"])); k += 1
    rows = [json.loads(l) for l in Path(a.train).read_text().splitlines() if l.strip()]
    seen, out, drops = set(), [], {"leak": 0, "exact dup": 0, "shape": 0}
    for r in rows:
        p, c = r["prompt"].strip(), r["completion"].strip()
        fam = r.get("meta", {}).get("family", "")
        general = fam.startswith("general_")   # prose answers: no Working by design
        domain = fam.startswith("domain_")     # rewritten Adaption domain rows: free-form answers, no house footer
        shape_ok = (bool(c) and "**Working**" not in c) if domain else \
            (c.startswith("**") and "**Working**" not in c) if general else \
            (c.startswith("**Working**") and "\n**Answer**\n" in c)
        if not (shape_ok and (domain or c.splitlines()[-1].startswith("_Based on"))):
            drops["shape"] += 1; continue
        if p in seen:
            drops["exact dup"] += 1; continue
        if lsh.query(minhash(p)):
            drops["leak"] += 1; continue
        seen.add(p); out.append({"prompt": p, "completion": c})
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in out) + "\n")
    print(f"{len(rows)} in, {len(out)} out ({k} held-out/test prompts checked); dropped {drops} → {a.out}")


if __name__ == "__main__":
    main()
