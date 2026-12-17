"""Assemble agent output files (data/rewrite/<run>/out/<batch>/<id>.txt: the prompt, a line '=====ANSWER=====',
then the answer) into data/rewrite/<run>/out/<batch>.jsonl for validate_rewrite.py.

python scripts/assemble_rewrite.py --run pilot
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEP = "=====ANSWER====="


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    a = ap.parse_args()
    out = ROOT / "data/rewrite" / a.run / "out"
    for d in sorted(p for p in out.iterdir() if p.is_dir()):
        rows, bad = [], []
        for f in sorted(d.glob("*.txt")):
            t = f.read_text()
            if SEP not in t:
                bad.append(f.name); continue
            prompt, answer = t.split(SEP, 1)
            rows.append({"id": f.stem, "prompt": prompt.strip(), "answer": answer.strip()})
        (out / f"{d.name}.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
        print(f"{d.name}: {len(rows)} rows" + (f", {len(bad)} malformed {bad[:3]}" if bad else ""))


if __name__ == "__main__":
    main()
