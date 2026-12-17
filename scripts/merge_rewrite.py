"""Merge the DeepSeek full-context rewrite and the kept Sonnet pilot rows into one validated training file.

python scripts/merge_rewrite.py --train data/rows_v10_base.train.jsonl --out data/rows_v11.train.jsonl

Sources: data/rewrite/ds_full/raw.jsonl (DeepSeek pass 1), data/rewrite/ds_full_pass2/raw.jsonl (DeepSeek second pass
on the rows pass 1 failed validation, with the failure reason as a hint; used only where pass 1 fails) and data/rewrite/pilot/out (Sonnet, only the ids in
data/rewrite/sonnet_keep.json). Every row goes through validate_rewrite.validate; a row that fails keeps its
original v10 prompt and completion. The rejection log is written to data/rewrite/ds_full/merge_log.jsonl.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_rewrite import validate  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = [json.loads(l) for l in Path(a.train).read_text().splitlines() if l.strip()]
    outs = {}
    keep = set(json.loads((ROOT / "data/rewrite/sonnet_keep.json").read_text()))
    for f in sorted((ROOT / "data/rewrite/pilot/out").glob("*.jsonl")):
        for l in f.read_text().splitlines():
            if l.strip():
                x = json.loads(l); i = int(x["id"].split("-")[1])
                if i in keep:
                    outs[i] = (x, "sonnet")
    second = {}
    for run, dest in (("ds_full", outs), ("ds_full_pass2", second)):
        f = ROOT / "data/rewrite" / run / "raw.jsonl"
        for l in (f.read_text().splitlines() if f.exists() else []):
            x = json.loads(l); i = int(x["id"].split("-")[1])
            if "error" not in x and i not in keep:
                dest[i] = (x, "deepseek")
    merged, reasons, log = list(rows), Counter(), []
    for i, r in enumerate(rows):
        if i not in outs:
            reasons["no rewrite"] += 1; log.append({"id": i, "reason": "no rewrite"}); continue
        x, src = outs[i]
        why, m = validate(r, x)
        if why and i in second:
            why2, m2 = validate(r, second[i][0])
            if not why2:
                why, m, src = None, m2, "deepseek-pass2"
        if why:
            key = why.split(" [")[0].split(" (")[0] if why.startswith(("gate", "new number", "length", "date")) else why
            reasons[f"{src}: {key.split(' 2')[0]}"] += 1; log.append({"id": i, "src": src, "reason": why})
        else:
            used = second[i][0] if src == "deepseek-pass2" else x
            m["meta"] = {**m["meta"], "rewritten": src, "thinking_off": len(used.get("attempts", [])) > 1}
            merged[i] = m; reasons[f"{src}: accepted"] += 1
    (ROOT / "data/rewrite/ds_full/merge_log.jsonl").write_text("\n".join(json.dumps(x) for x in log) + "\n")
    Path(a.out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in merged) + "\n")
    for k, v in reasons.most_common():
        print(f"  {v:5d}  {k}")
    print(f"wrote {a.out}: {len(merged)} rows")


if __name__ == "__main__":
    main()
