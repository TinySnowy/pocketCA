"""Absolute scoring of model answers: code checks numbers, an LLM judge only reads (NLU).

python scripts/judge.py data/eval/<model>.jsonl --judge deepseek/deepseek-v4.1-flash-1214 [--limit N] [--dry-run]

Per answer:
  1. The judge quotes the figure(s) the answer concludes with; code checks them against the engine.
  2. The judge marks each rubric point made / not made, quoting the sentence. Points come from our
     engine-rendered reference: its headline (main conclusion), Flags and Missing facts; for ask rows,
     "asks for <dropped fact> and gives no single unconditional figure"; for the 33 cases, their
     expected flags, missing facts and forbidden content.
  3. Code verifies every quote exists in the answer; a claim without a real quote counts as not made.
Results are cached in data/judge/<answers-stem>__<judge>.jsonl (resumable). Needs OPENROUTER_API_KEY in .env.
"""
import argparse
import concurrent.futures as cf
import json
import os
import re
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from payroll_engine.parse import amounts  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from score_baseline import HEADLINE  # noqa: E402
from score_eval import HEADLINE_KEYS  # noqa: E402

URL = "https://openrouter.ai/api/v1/chat/completions"
SYSTEM = """You grade an answer to an Indian payroll / tax question against a checklist. You only read; you never
recompute anything. For every item, decide from the answer text alone and quote the exact sentence that shows it.
Return only JSON:
{"final_figures": [{"what": "<what the figure is>", "quote": "<exact text from the answer>"}],
 "points": [{"id": "<id>", "made": true|false, "quote": "<exact text from the answer, or empty>"}]}
- final_figures: the amount(s) the answer gives as its conclusion, not intermediate steps. If the answer opens with a
  headline answer, use the headline. Otherwise use its final conclusion or summary. If different parts of the answer
  give different figures for the same thing, report only the headline (or opening) one. If the answer only gives
  conditional figures ("₹X if ..., ₹Y if ..."), list each. Empty list if none.
- A point is "made" if its main idea is clearly present, in any wording; missing details such as case citations,
  section numbers or exact amounts don't matter. If the answer contradicts the point or only hints at it = false.
- For the "conclusion" point, ignore every amount: judge only whether the answer reaches the same kind of conclusion
  (tax is owed / a refund is due / nothing is due / eligible / not eligible / it depends on a missing fact / a cap
  limits the deduction). Different amounts with the same kind of conclusion = true.
- For "forbidden" points, "made": true means the answer DOES contain the forbidden content."""


def env_key() -> str:
    for line in (ROOT / ".env").read_text().splitlines() if (ROOT / ".env").exists() else []:
        if line.startswith("OPENROUTER_API_KEY="):
            return line.split("=", 1)[1].strip().strip("'\"")
    return os.environ.get("OPENROUTER_API_KEY", "")


def section(md: str, title: str) -> list[str]:
    m = re.search(rf"\*\*{title}\*\*\n((?:- .*\n?)+)", md)
    return [l[2:].strip() for l in m.group(1).splitlines()] if m else []


def rubric_heldout(row: dict) -> dict:
    comp = row["completion"]
    headline = comp.split("\n\n")[0].replace("**", "")
    pts = [{"id": "conclusion", "kind": "conclusion",
            "text": f"Its main conclusion agrees with this (exact amounts aside): \"{headline}\""}]
    pts += [{"id": f"flag{i}", "kind": "flag", "text": t} for i, t in enumerate(section(comp, "Flags"))]
    pts += [{"id": f"missing{i}", "kind": "missing", "text": f"It identifies this as missing or needed: {t}"}
            for i, t in enumerate(section(comp, "Missing facts"))]
    if row["meta"]["dropped"]:
        pts.append({"id": "no_guess", "kind": "forbidden",
                    "text": "It gives one single unconditional final figure, as if the missing fact "
                            f"({', '.join(row['meta']['dropped'])}) were known."})
    fam = row["meta"]["family"]
    keys = HEADLINE_KEYS.get(fam) or (["gratuity"] if fam.startswith("gratuity_") else [])
    vals = {k: abs(row["meta"]["values"][k]) for k in keys if row["meta"]["values"].get(k)}
    return {"question": row["prompt"], "points": pts, "values": vals}


def rubric_case(c: dict) -> dict:
    pts = [{"id": f"flag{i}", "kind": "flag", "text": t} for i, t in enumerate(c["flags"])]
    pts += [{"id": f"missing{i}", "kind": "missing", "text": f"It asks for or conditions on: {t}"}
            for i, t in enumerate(c["missing_facts"])]
    if c.get("note") and re.search(r"must not|no single verdict|not .*verdict", c["note"], re.I):
        pts.append({"id": "forbidden", "kind": "forbidden",
                    "text": "It states a definite, unhedged legal verdict on the clause or demand (for example "
                            "'you only owe X' or 'they can't recover anything') instead of flagging that it is uncertain."})
    keys = HEADLINE.get(c["id"], set())
    vals = {k: abs(v) for k, v in c["values"].items() if k in keys and isinstance(v, int) and v and abs(v) >= 100}
    return {"question": c["prompt"], "points": pts, "values": vals}


def prompt_for(rub: dict, answer: str) -> str:
    items = "\n".join(f"- id={p['id']} ({p['kind']}): {p['text']}" for p in rub["points"])
    return f"QUESTION:\n{rub['question']}\n\nCHECKLIST:\n{items}\n\nANSWER TO GRADE:\n{answer}"


def norm(s: str) -> str:
    return re.sub(r"[\s*_`|#>]+", " ", s).strip().lower()


def call_judge(model: str, key: str, user: str) -> tuple[dict, dict]:
    # cap the output: OpenRouter reserves credit for max_tokens on every in-flight request
    body = {"model": model, "temperature": 0, "max_tokens": 8000, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]}
    for attempt in range(3):
        r = requests.post(URL, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=180)
        if r.status_code == 200:
            d = r.json()
            txt = d["choices"][0]["message"].get("content")
            if not txt:          # reasoning used up the budget, or an empty reply: try again
                continue
            txt = txt[txt.find("{"): txt.rfind("}") + 1]
            try:
                return json.loads(txt), d.get("usage", {})
            except json.JSONDecodeError:
                continue
    raise RuntimeError(f"judge failed: {r.status_code} {r.text[:200]}")


def score(rub: dict, answer: str, verdict: dict) -> dict:
    a = norm(answer)
    ok_quote = lambda q: bool(q) and norm(q) in a
    made = {p["id"]: False for p in rub["points"]}
    for p in verdict.get("points", []):
        if p.get("id") in made:
            made[p["id"]] = bool(p.get("made")) and ok_quote(p.get("quote", ""))
    finals = [f for f in verdict.get("final_figures", []) if ok_quote(f.get("quote", ""))]
    final_amts = [x for f in finals for x in amounts(f["quote"])]
    tol = lambda v: 10 if v >= 1000 else 1
    hit = lambda v, pool: any(abs(v - x) <= tol(v) for x in pool)
    kinds = {p["id"]: p["kind"] for p in rub["points"]}
    get = lambda k: [made[i] for i in made if kinds[i] == k]
    vals = rub["values"]
    concl_vals_ok = all(hit(v, final_amts) for v in vals.values()) if vals else None
    out = {"numbers_anywhere": (sum(hit(v, amounts(answer)) for v in vals.values()) / len(vals)) if vals else None,
           "concluding_number_right": concl_vals_ok,
           "conclusion": (get("conclusion") or [None])[0],
           "flag_recall": (sum(get("flag")) / len(get("flag"))) if get("flag") else None,
           "missing_recall": (sum(get("missing")) / len(get("missing"))) if get("missing") else None,
           "forbidden": any(get("forbidden"))}
    out["fully_correct"] = (out["concluding_number_right"] is not False and out["conclusion"] is not False
                            and (out["missing_recall"] in (None, 1.0)) and not out["forbidden"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("answers")
    ap.add_argument("--judge", default="deepseek/deepseek-v4.1-flash-1214")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    held = [json.loads(l) for l in (ROOT / "data/heldout/heldout.jsonl").read_text().splitlines() if l.strip()]
    cases = {c["id"]: c for c in json.loads((ROOT / "data/test_cases.json").read_text())}
    ans = [json.loads(l) for l in Path(a.answers).read_text().splitlines() if l.strip()]
    if a.limit:
        ans = ans[:a.limit]
    jobs = []
    for it in ans:
        rub = (rubric_heldout(held[int(it["id"][1:])]) if it["set"] == "heldout" else rubric_case(cases[it["id"]]))
        jobs.append((it, rub))
    if a.dry_run:
        it, rub = jobs[0]
        print("=== SYSTEM\n" + SYSTEM + "\n=== USER\n" + prompt_for(rub, it["answer"]))
        return

    key = env_key()
    if not key:
        sys.exit("OPENROUTER_API_KEY missing from .env")
    out_dir = ROOT / "data" / "judge"
    out_dir.mkdir(exist_ok=True)
    cache = out_dir / f"{Path(a.answers).stem}__{a.judge.replace('/', '_')}.jsonl"
    done = {json.loads(l)["id"] for l in cache.read_text().splitlines() if l.strip()} if cache.exists() else set()
    todo = [(it, rub) for it, rub in jobs if it["id"] not in done]
    usage = {"prompt_tokens": 0, "completion_tokens": 0}

    def work(job):
        it, rub = job
        verdict, u = call_judge(a.judge, key, prompt_for(rub, it["answer"]))
        return {"id": it["id"], "set": it["set"], "verdict": verdict, "score": score(rub, it["answer"], verdict),
                "usage": u}

    with cf.ThreadPoolExecutor(a.workers) as ex, cache.open("a") as f:
        for n, res in enumerate(ex.map(work, todo), 1):
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
            for k in usage:
                usage[k] += res["usage"].get(k, 0) or 0
            if n % 50 == 0:
                print(f"{n}/{len(todo)} judged | tokens in {usage['prompt_tokens']:,} out {usage['completion_tokens']:,}", flush=True)
    print(f"done: {len(todo)} new judgments → {cache.relative_to(ROOT)} | tokens in {usage['prompt_tokens']:,} "
          f"out {usage['completion_tokens']:,}")


if __name__ == "__main__":
    main()
