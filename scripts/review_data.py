"""LLM review of training rows: the words, not the numbers (those are proven by gate.py, audit_chain.py and
check_numbers.py). Samples rows evenly across families and asks DeepSeek to find problems a reader would notice.

python scripts/review_data.py data/rows_v7_working.train.jsonl --per-family 11

Writes data/judge/review__<file stem>.jsonl and prints issue counts by type and family, plus every "major" issue
so a person can read and confirm it (an LLM reviewer's flags are leads, not verdicts).
"""
import argparse
import concurrent.futures as cf
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from judge import env_key  # noqa: E402

SYSTEM = """You review one training example for a model that answers Indian salaried employees' payroll and tax \
questions (Tax Year 2026-27, Income-tax Act 2025, the Labour Codes). Every number and calculation in the answer has \
already been verified by a rules engine: do NOT recompute or question arithmetic, slab rates or statutory figures. \
Review only what a careful human reader would notice:
- off_question: the answer doesn't address what the question actually asks, or answers a different question
- irrelevant_flag: a flag or next step that doesn't fit this scenario
- contradiction: two parts of the answer (or the answer and the question) disagree in words
- unclear: wording a non-expert would misread, or jargon left unexplained where it matters
- legal_verdict: states a legal outcome on a contested point (bonds, clawbacks, set-off, unsettled tax) as certain
- bad_prompt: the question is unrealistic, garbled, or self-contradictory
- wrong_rule: a rule, threshold, form name or section stated in words contradicts the RULES REFERENCE below
- unsourced: a rule or legal claim that the RULES REFERENCE doesn't cover and isn't framed as a condition or flag
- other
Judge every rule statement against the RULES REFERENCE, not your own memory: it reflects the 2026 law, which \
differs from older rules you may know (87A, Form 16 alone, the ₹7 lakh rebate). Return only JSON: \
{"severity": "none" | "minor" | "major", "issues": [{"type": "<one of the types>", "quote": "<exact short text>", \
"why": "<one sentence>"}]}. Report nothing for matters of taste. "major" means a real user would be misled or \
confused.

RULES REFERENCE:
""" + (ROOT / "docs/rules_reference.md").read_text()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--per-family", type=int, default=11)
    ap.add_argument("--judge", default="deepseek/deepseek-v4.1-flash-1214")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--all", action="store_true", help="review every row, not a per-family sample")
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--tag", default="_ref", help="results file tag (the reviewer prompt version)")
    a = ap.parse_args()
    rows = [json.loads(l) for l in Path(a.file).read_text().splitlines() if l.strip()]
    by = defaultdict(list)
    for i, r in enumerate(rows):
        by[r["meta"]["family"]].append(i)
    rng = random.Random(a.seed)
    pick = (list(range(len(rows))) if a.all
            else [i for f in sorted(by) for i in rng.sample(by[f], min(a.per_family, len(by[f])))])
    out_f = ROOT / "data/judge" / f"review{a.tag}__{Path(a.file).stem}.jsonl"
    done = {}
    if out_f.exists():
        for l in out_f.read_text().splitlines():
            x = json.loads(l)
            if x["verdict"].get("severity") != "error":   # failed calls are retried on the next run
                done[x["idx"]] = x
    key = env_key()

    def work(i):
        r = rows[i]
        v, u = ask_review(a.judge, key, f"QUESTION:\n{r['prompt']}\n\nANSWER:\n{r['completion']}")
        return {"idx": i, "family": r["meta"]["family"], "verdict": v, "usage": u}

    todo = [i for i in pick if i not in done]
    print(f"{len(todo)} rows to review ({len(done)} cached)", flush=True)
    with cf.ThreadPoolExecutor(a.threads) as ex, out_f.open("a") as out:
        for k, res in enumerate(ex.map(work, todo), 1):
            done[res["idx"]] = res
            out.write(json.dumps(res, ensure_ascii=False) + "\n"); out.flush()
            if k % 200 == 0:
                print(f"  {k}/{len(todo)}", flush=True)
    res = [done[i] for i in pick]
    sev = Counter(x["verdict"].get("severity", "error") for x in res)
    types, fam_major = Counter(), Counter()
    for x in res:
        for it in x["verdict"].get("issues", []):
            types[it.get("type", "?")] += 1
        if x["verdict"].get("severity") == "major":
            fam_major[x["family"]] += 1
    cost = sum((x.get("usage") or {}).get("cost", 0) or 0 for x in res)
    print(f"== review of {len(res)} rows ({Path(a.file).name}) | severity {dict(sev)} | cost ${cost:.3f}")
    print("   issues by type:", dict(types.most_common()))
    print("   major by family:", dict(fam_major.most_common()))
    for x in res:
        if x["verdict"].get("severity") == "major":
            for it in x["verdict"].get("issues", []):
                print(f"   [{x['idx']} {x['family']}] {it.get('type')}: \"{it.get('quote', '')[:120]}\" — {it.get('why', '')}")


def ask_review(model, key, user):
    """judge_pairwise.ask validates a head-to-head verdict; reviews have their own shape."""
    import time
    import requests
    from judge import URL
    body = {"model": model, "temperature": 0, "max_tokens": 8000, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]}
    for attempt in range(4):
        try:
            r = requests.post(URL, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=240)
            r.raise_for_status()
            j = r.json()
            c = j["choices"][0]["message"].get("content") or ""
            v = json.loads(c[c.find("{"):c.rfind("}") + 1])
            if v.get("severity") in ("none", "minor", "major"):
                return v, j.get("usage", {})
        except Exception:
            pass
        time.sleep(2 * (attempt + 1))
    return {"severity": "error", "issues": []}, {}


if __name__ == "__main__":
    main()
