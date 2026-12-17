"""Build the 100-question domain set's files: the questions (data/domain/domain100.jsonl) and, for each answer file
given, the matching answers re-keyed h0..h99 so judge_neutral.py can pair tuned and base answers.
python scripts/domain_subset.py data/eval/gen_run6.jsonl data/eval/gen_base.jsonl ...
"""
import json, sys
from pathlib import Path
idx = json.load(open("data/domain/domain100_idx.json"))
ev = [json.loads(l) for l in open("data/domain/eval_general190.jsonl")]
Path("data/domain/domain100.jsonl").write_text("\n".join(json.dumps(ev[i], ensure_ascii=False) for i in idx) + "\n")
for f in sys.argv[1:]:
    a = {x["id"]: x for x in map(json.loads, open(f)) if x.get("set") == "heldout"}
    out = [{**a[f"h{i}"], "id": f"h{j}"} for j, i in enumerate(idx)]
    p = Path(f).with_name(Path(f).stem + "_d100.jsonl"); p.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in out) + "\n")
    print(p, len(out))
