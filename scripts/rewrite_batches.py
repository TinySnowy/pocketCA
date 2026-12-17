"""Build input batches for the prose rewrite (docs/rewrite_instructions.md).

python scripts/rewrite_batches.py --train data/rows_v9_base.train.jsonl --select flagged --run pilot --size 60

--select flagged: rows whose prompt matches a v8 row the DeepSeek reviewer marked major or minor (their issues are
attached as hints); --select all: every row. Prompt styles are assigned from a fixed seed: 30% keep, the rest spread
evenly over the six rewrite styles. Writes data/rewrite/<run>/in/batch_NNN.jsonl and a manifest.
"""
import argparse
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STYLES = ["whatsapp", "long_email", "hinglish", "document_paste", "messy", "extra_details"]


def split_completion(c: str) -> tuple[str, str]:
    working, answer = c.split("**Answer**", 1)
    return working.rstrip(), answer.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--select", choices=["flagged", "all"], default="flagged")
    ap.add_argument("--run", required=True)
    ap.add_argument("--size", type=int, default=60)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--limit", type=int, default=0, help="only the first N selected rows (smoke test)")
    a = ap.parse_args()
    rows = [json.loads(l) for l in Path(a.train).read_text().splitlines() if l.strip()]
    hints = {}
    v8 = [json.loads(l) for l in (ROOT / "data/rows_v8_working.train.jsonl").read_text().splitlines() if l.strip()]
    for l in (ROOT / "data/judge/review_ref__rows_v8_working.train.jsonl").read_text().splitlines():
        x = json.loads(l)
        if x["verdict"].get("severity") in ("major", "minor"):
            hints[v8[x["idx"]]["prompt"]] = x["verdict"].get("issues", [])
    idx = [i for i, r in enumerate(rows) if a.select == "all" or r["prompt"] in hints]
    rng = random.Random(a.seed)
    rng.shuffle(idx)                      # batches mix families
    if a.limit:
        idx = idx[:a.limit]
    out_dir = ROOT / "data/rewrite" / a.run / "in"
    out_dir.mkdir(parents=True, exist_ok=True)
    items = []
    for i in idx:
        r = rows[i]
        working, answer = split_completion(r["completion"])
        style = "keep" if rng.random() < 0.3 else rng.choice(STYLES)
        items.append({"id": f"v9-{i}", "family": r["meta"]["family"], "facts": r["meta"]["facts"],
                      "values": r["meta"]["values"], "dropped": r["meta"]["dropped"], "prompt": r["prompt"],
                      "working": working, "answer": answer, "review_issues": hints.get(r["prompt"], []),
                      "prompt_style": style})
    batches = [items[k:k + a.size] for k in range(0, len(items), a.size)]
    for b, batch in enumerate(batches):
        (out_dir / f"batch_{b:03d}.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in batch) + "\n")
    manifest = {"train": a.train, "select": a.select, "rows": len(items), "batches": len(batches), "size": a.size,
                "seed": a.seed, "styles": {s: sum(x["prompt_style"] == s for x in items) for s in ["keep"] + STYLES}}
    (out_dir.parent / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
