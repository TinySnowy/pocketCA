"""Correct the domain rows the review flagged, using the reviewer's own notes, then re-review the corrections.

python scripts/fix_domain.py fix --run dom1 --round 1 --limit 30 --budget 0.05   # pilot
python scripts/fix_domain.py fix --run dom1 --round 1 --budget 0.60
python scripts/fix_domain.py review --run dom1 --round 1 --budget 0.40
python scripts/fix_domain.py merge --run dom1 --round 1      # → rows.final.jsonl (+ ids still failing for round 2)

A row is kept if its original answer passed review with zero issues, or its corrected answer does. Same call guards as
rewrite_domain.py (budget stop, billed-failure stop, cache/resume).
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from rewrite_domain import ROOT, SYSTEM, REVIEW, call, run_pool, check_balance, check, env_key  # noqa: F401


def parse(t):
    try:
        return json.loads(t[t.find("{"):t.rfind("}") + 1])
    except Exception:
        return {"severity": "unparsed", "issues": []}


def load_reviews(path):
    rev = {}
    if path.exists():
        for l in path.read_text().splitlines():
            x = json.loads(l)
            if "error" not in x:
                rev[x["k"]] = parse(x.get("text", ""))
    return rev


def clean(v):
    return v.get("severity") == "ok" and not v.get("issues")


def paths(a):
    d = ROOT / "data/augmented" / a.run
    return d, d / "rows.jsonl", d / f"fix{a.round}_raw.jsonl", d / f"fix{a.round}_review_raw.jsonl"


def current(a):
    """The rows and their latest answer + review after earlier rounds."""
    d, rows_p, _, _ = paths(a)
    rows = [json.loads(l) for l in rows_p.read_text().splitlines() if l.strip()]
    ans = {k: r["completion"] for k, r in enumerate(rows)}
    rev = load_reviews(d / "review_raw.jsonl")
    for r in range(1, a.round):
        for l in (d / f"fix{r}_raw.jsonl").read_text().splitlines():
            x = json.loads(l)
            if "text" in x:
                ans[x["k"]] = x["text"]
        rev.update(load_reviews(d / f"fix{r}_review_raw.jsonl"))
    return rows, ans, rev


def cmd_fix(a, key):
    _, _, raw, _ = paths(a)
    rows, ans, rev = current(a)
    done = {json.loads(l)["k"] for l in raw.read_text().splitlines()
            if l.strip() and "error" not in json.loads(l)} if raw.exists() else set()
    todo = [k for k in range(len(rows)) if k in rev and not clean(rev[k]) and k not in done][: a.limit or None]
    print(f"{len(todo)} flagged rows to correct (round {a.round})", flush=True)

    def fn(k):
        issues = "\n".join(f"- {i}" for i in rev[k].get("issues", [])) or "- (unspecified)"
        user = (f"QUESTION:\n{rows[k]['prompt']}\n\nA reviewer found these problems in an earlier answer:\n{issues}\n\n"
                f"Earlier answer (for reference only):\n{ans[k]}\n\n"
                "Write a corrected, complete answer to the question from scratch that fixes every problem. Recompute any "
                "figures step by step and make the final figure match the working. If the question refers to text or "
                "data that is not included, say what is missing and answer only what can be answered. Do not mention "
                "the earlier answer, the reviewer or these instructions.")
        res = call(key, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}], a.think, 1800)
        if "text" in res:
            w = check({"original_prompt": rows[k]["prompt"], "original_completion": ans[k]}, "answer", res["text"])
            if w:
                res["invalid"] = w
        return {"k": k, **res}
    run_pool(key, todo, fn, raw, a.budget, a.threads)


def cmd_review(a, key):
    _, _, fix_raw, raw = paths(a)
    rows, _, _ = current(a)
    fixed = {}
    for l in fix_raw.read_text().splitlines():
        x = json.loads(l)
        if "text" in x and "invalid" not in x:
            fixed[x["k"]] = x["text"]
    done = {json.loads(l)["k"] for l in raw.read_text().splitlines()
            if l.strip() and "error" not in json.loads(l)} if raw.exists() else set()
    todo = [k for k in fixed if k not in done][: a.limit or None]
    print(f"{len(todo)} corrected rows to re-review", flush=True)

    def fn(k):
        res = call(key, [{"role": "system", "content": REVIEW},
                         {"role": "user", "content": f"QUESTION:\n{rows[k]['prompt']}\n\nANSWER:\n{fixed[k]}"}], a.think, 600)
        return {"k": k, **res}
    run_pool(key, todo, fn, raw, a.budget, a.threads)


def cmd_merge(a, _key):
    d, _, fix_raw, rev_raw = paths(a)
    rows, ans, rev = current(a)
    for l in fix_raw.read_text().splitlines():
        x = json.loads(l)
        if "text" in x and "invalid" not in x:
            ans[x["k"]] = x["text"]
    rev.update(load_reviews(rev_raw))
    keep, fail = [], []
    first = load_reviews(d / "review_raw.jsonl")
    for k, r in enumerate(rows):
        corrected = ans[k] != r["completion"]
        ok = (k in rev and clean(rev[k])) if not corrected else \
            (rev.get(k, {}).get("severity") in ("ok", "minor"))      # corrected: keep unless the re-review finds a major
        if ok and not corrected and not clean(first.get(k, {})):
            ok = False
        if ok:
            keep.append({**r, "completion": ans[k], "meta": {**r["meta"], "reviewed": True, "corrected": corrected}})
        else:
            fail.append(k)
    (d / "rows.final.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in keep) + "\n")
    (d / f"still_failing_round{a.round}.json").write_text(json.dumps(fail))
    print(f"kept {len(keep)} of {len(rows)} rows (corrected and passing: "
          f"{sum(r['meta']['corrected'] for r in keep)}); still failing: {len(fail)}",
          Counter(rev.get(k, {}).get("severity", "not reviewed") for k in fail), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["fix", "review", "merge"])
    ap.add_argument("--run", required=True)
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--budget", type=float, default=0.1)
    ap.add_argument("--think", type=int, default=800)
    ap.add_argument("--threads", type=int, default=12)
    a = ap.parse_args()
    key = env_key()
    if a.step in ("fix", "review"):
        check_balance(key, a.budget)
    {"fix": cmd_fix, "review": cmd_review, "merge": cmd_merge}[a.step](a, key)


if __name__ == "__main__":
    main()
