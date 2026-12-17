"""Compare a judge model with the reference grades on the 30 validation items.

python scripts/validate_judge.py --judge deepseek/deepseek-v4.1-flash-1214

Uses the same prompt, quote verification and number check as scripts/judge.py. Reports agreement on
every checklist point and on whether the concluding figure is right, plus each disagreement.
"""
import argparse
import concurrent.futures as cf
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from judge import call_judge, env_key, norm, prompt_for, score  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge", default="deepseek/deepseek-v4.1-flash-1214")
    a = ap.parse_args()
    items = [json.loads(l) for l in (ROOT / "data/judge/validation_set.jsonl").read_text().splitlines() if l.strip()]
    ref = json.loads((ROOT / "data/judge/validation_reference.json").read_text())
    key = env_key()

    def work(it):
        verdict, usage = call_judge(a.judge, key, prompt_for(it["rubric"], it["answer"]))
        return it, verdict, usage

    with cf.ThreadPoolExecutor(6) as ex:
        results = list(ex.map(work, items))

    cache = ROOT / "data/judge" / f"validation__{a.judge.replace('/', '_')}.jsonl"
    cache.write_text("\n".join(json.dumps({"vid": it["vid"], "verdict": v, "usage": u}, ensure_ascii=False)
                               for it, v, u in results) + "\n")
    agree, kinds, disagreements, tok = Counter(), Counter(), [], Counter()
    for it, verdict, usage in results:
        r = ref[it["vid"]]
        ans = norm(it["answer"])
        kind = {p["id"]: p["kind"] for p in it["rubric"]["points"]}
        got = {p.get("id"): bool(p.get("made")) and bool(p.get("quote")) and norm(p.get("quote", "")) in ans
               for p in verdict.get("points", [])}
        for pid, want in r["points"].items():
            j = got.get(pid, False)
            agree[(kind[pid], j == want)] += 1
            if j != want:
                disagreements.append((it["vid"], pid, kind[pid], "reference", want, "judge", j))
        if r["final_correct"] is not None:
            j = score(it["rubric"], it["answer"], verdict)["concluding_number_right"]
            agree[("final figure", j == r["final_correct"])] += 1
            if j != r["final_correct"]:
                disagreements.append((it["vid"], "final", "final figure", "reference", r["final_correct"], "judge", j))
        for k in ("prompt_tokens", "completion_tokens"):
            tok[k] += usage.get(k, 0) or 0

    print(f"judge: {a.judge}")
    total_ok = sum(v for (k, ok), v in agree.items() if ok)
    total = sum(agree.values())
    print(f"overall agreement: {total_ok}/{total} = {total_ok / total:.0%}")
    for kind in ("conclusion", "flag", "missing", "forbidden", "final figure"):
        ok, n = agree[(kind, True)], agree[(kind, True)] + agree[(kind, False)]
        if n:
            print(f"  {kind:13} {ok}/{n} = {ok / n:.0%}")
    print(f"tokens: in {tok['prompt_tokens']:,} out {tok['completion_tokens']:,}")
    print("disagreements:")
    for d in disagreements:
        print("  ", d)


if __name__ == "__main__":
    main()
