"""Head-to-head judge, built to resemble AutoScientist's win rate: which of two answers serves the user better?

python scripts/judge_pairwise.py --tuned data/eval/exp3_G6_on.jsonl --base data/eval/base_v2_off.jsonl \
    --heldout data/heldout/heldout_v2.jsonl --n 300 [--mode blind|reference|both]

AutoScientist's judge prompt is unpublished, and whether it sees the reference answer is unknown (CLAUDE.md §2), so
this runs both: "blind" (question + two answers) and "reference" (plus our engine answer as the known-correct one).
Each pair is judged twice with the order swapped; a model wins a row only if both orders agree, otherwise it's a
tie. Win rate = (wins + ½ ties) / n. Verdicts are cached in data/judge/pairwise__<tag>.jsonl, so reruns resume.
"""
import argparse
import concurrent.futures as cf
import json
import random
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from judge import URL, env_key  # noqa: E402
from score_baseline import bootstrap  # noqa: E402

SYSTEM = """You compare two answers to a question from an Indian salaried employee about payroll, tax, TDS, \
gratuity or exit dues. Decide which answer serves the person better: correct figures and rules, sound working, the \
traps and missing information pointed out, clear next steps. Length alone is not a reason to prefer an answer, and \
an answer that is cut off or never reaches a conclusion is worse. If both are equally good or equally bad, say tie.
Return only JSON: {"better": "A" | "B" | "tie", "reason": "<one sentence>"}"""

REF_NOTE = """A REFERENCE ANSWER computed by a verified rules engine is given; treat its figures and conclusions as \
correct and prefer the answer that agrees with it, then judge clarity and usefulness."""


def ask(model: str, key: str, user: str, system: str) -> tuple[dict, dict]:
    body = {"model": model, "temperature": 0, "max_tokens": 8000, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    for attempt in range(4):
        try:
            r = requests.post(URL, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=240)
            r.raise_for_status()
            j = r.json()
            content = j["choices"][0]["message"].get("content") or ""
            v = json.loads(content[content.find("{"):content.rfind("}") + 1])
            if v.get("better") in ("A", "B", "tie"):
                return v, j.get("usage", {})
        except Exception:
            pass
        time.sleep(2 * (attempt + 1))
    return {"better": "error"}, {}


def build(q: str, a: str, b: str, ref: str | None) -> str:
    s = f"QUESTION:\n{q}\n\n"
    if ref:
        s += f"REFERENCE ANSWER:\n{ref}\n\n"
    return s + f"ANSWER A:\n{a}\n\nANSWER B:\n{b}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tuned", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--heldout", required=True)
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--mode", default="both", choices=["blind", "reference", "both"])
    ap.add_argument("--judge", default="deepseek/deepseek-v4.1-flash-1214")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    held = [json.loads(l) for l in Path(a.heldout).read_text().splitlines() if l.strip()]
    load = lambda p: {x["id"]: x for x in map(json.loads, Path(p).read_text().splitlines()) if x["set"] == "heldout"}
    tuned, base = load(a.tuned), load(a.base)
    ids = sorted(set(tuned) & set(base), key=lambda s: int(s[1:]))
    random.Random(a.seed).shuffle(ids)
    ids = ids[:a.n]
    modes = ["blind", "reference"] if a.mode == "both" else [a.mode]
    tag = f"{Path(a.tuned).stem}_vs_{Path(a.base).stem}"
    cache_f = ROOT / "data/judge" / f"pairwise__{tag}.jsonl"
    cache = {}
    if cache_f.exists():
        for l in cache_f.read_text().splitlines():
            c = json.loads(l); cache[(c["id"], c["mode"], c["order"])] = c
    key = env_key()
    jobs = []
    for i in ids:
        row = held[int(i[1:])]
        for mode in modes:
            for order in ("TB", "BT"):     # tuned first, base first
                if (i, mode, order) not in cache:
                    jobs.append((i, row, mode, order))

    def work(job):
        i, row, mode, order = job
        t, b = tuned[i]["answer"], base[i]["answer"]
        first, second = (t, b) if order == "TB" else (b, t)
        ref = row["completion"] if mode == "reference" else None
        v, u = ask(a.judge, key, build(row["prompt"], first, second, ref), SYSTEM + ("\n" + REF_NOTE if ref else ""))
        winner = {"A": order[0], "B": order[1]}.get(v.get("better"), v.get("better"))   # T, B, tie, error
        return {"id": i, "mode": mode, "order": order, "winner": winner, "reason": v.get("reason", ""),
                "family": row["meta"]["family"], "usage": u}

    print(f"{len(jobs)} judgments to run ({len(cache)} cached)", flush=True)
    with cf.ThreadPoolExecutor(8) as ex, cache_f.open("a") as out:
        for k, res in enumerate(ex.map(work, jobs), 1):
            cache[(res["id"], res["mode"], res["order"])] = res
            out.write(json.dumps(res, ensure_ascii=False) + "\n"); out.flush()
            if k % 100 == 0:
                print(f"  {k}/{len(jobs)}", flush=True)

    tok_in = sum((c.get("usage") or {}).get("prompt_tokens", 0) for c in cache.values())
    tok_out = sum((c.get("usage") or {}).get("completion_tokens", 0) for c in cache.values())
    cost = sum((c.get("usage") or {}).get("cost", 0) or 0 for c in cache.values())
    print(f"== {tag}  (n={len(ids)}, judge {a.judge})")
    for mode in modes:
        win = loss = tie = err = 0
        scores = []
        for i in ids:
            w = {cache[(i, mode, o)]["winner"] for o in ("TB", "BT")}
            if "error" in w:
                err += 1; continue
            if w == {"T"}:
                win += 1; scores.append(1.0)
            elif w == {"B"}:
                loss += 1; scores.append(0.0)
            else:
                tie += 1; scores.append(0.5)
        flips = sum(1 for i in ids if cache[(i, mode, "TB")]["winner"] != cache[(i, mode, "BT")]["winner"])
        lo, hi = bootstrap(scores)
        print(f"   {mode:9} tuned win rate {sum(scores) / len(scores):.0%} (95% CI {lo:.0%}–{hi:.0%}) | "
              f"tuned wins {win}, base wins {loss}, ties {tie}, errors {err} | order flips {flips}/{len(ids)}")
    print(f"   tokens in {tok_in:,} out {tok_out:,}" + (f" | cost ${cost:.3f}" if cost else ""))


if __name__ == "__main__":
    main()
