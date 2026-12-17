"""Replicate AutoScientist's judge as closely as we can: a neutral pairwise prompt (no rubric about our format, no
reference answer), a judge model entrants report AutoScientist uses, both answer orders.

python scripts/judge_neutral.py --tuned data/eval/as_run1_off.jsonl --base data/eval/base_v2_off.jsonl \
    --heldout data/heldout/heldout_v2r.jsonl --n 100 --budget 2.50 [--judge google/gemini-3.1-pro-preview]

Prompts are sampled evenly across families (seeded). Output: data/judge/neutral__<judge>__<tuned>_vs_<base>.jsonl
with the winner as T (tuned), B (base) or tie, the judge's reason, and cost. Cost guards as in rewrite_deepseek.py:
reasoning effort low and an output cap; billed failures are logged, never retried; network / 429 / 5xx retried
with backoff (free); spend stops at --budget; cached, so reruns never pay twice.
"""
import argparse
import concurrent.futures as cf
import json
import random
import re
import sys
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from judge import URL, env_key  # noqa: E402

SYSTEM = """You are evaluating two AI assistant responses to the same user message. Decide which response is better \
for the user. Reply with JSON only: {"better": "A" | "B" | "tie", "reason": "<one sentence>"}"""


def post(key, body):
    for attempt in range(6):
        try:
            r = requests.post(URL, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=300)
        except requests.RequestException:
            time.sleep(min(60, 5 * 2 ** attempt)); continue
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(min(60, 5 * 2 ** attempt)); continue
        return r
    return None


def judge_one(key, model, q, a, b):
    body = {"model": model, "temperature": 0, "max_tokens": 3000, "reasoning": {"effort": "low"},
            "usage": {"include": True},
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": f"USER MESSAGE:\n{q}\n\nRESPONSE A:\n{a}\n\nRESPONSE B:\n{b}"}]}
    r = post(key, body)
    if r is None:
        return {"error": "network/rate-limit", "cost": 0.0}
    if r.status_code != 200:
        return {"error": f"http {r.status_code}: {r.text[:150]}", "cost": 0.0}
    j = r.json(); ch = (j.get("choices") or [{}])[0]; u = j.get("usage") or {}
    out = {"cost": u.get("cost") or 0.0, "finish": ch.get("finish_reason"), "out_tokens": u.get("completion_tokens")}
    text = (ch.get("message") or {}).get("content") or ""
    try:
        v = json.loads(text[text.find("{"):text.rfind("}") + 1])
        if v.get("better") not in ("A", "B", "tie"):
            raise ValueError
        out.update(better=v["better"], reason=v.get("reason", ""))
    except Exception:
        out["error"] = f"unparsed (finish={out['finish']}): {text[:120]}"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tuned", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--heldout", required=True)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--budget", type=float, required=True)
    ap.add_argument("--judge", default="google/gemini-3.1-pro-preview")
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--one-order", action="store_true", help="judge each prompt once, tuned's position randomised (seeded)")
    ap.add_argument("--all", action="store_true", help="use every prompt in --heldout (no family round-robin, no --n cap)")
    a = ap.parse_args()
    key = env_key()
    held = [json.loads(l) for l in Path(a.heldout).read_text().splitlines() if l.strip()]
    load = lambda f: {x["id"]: x for x in map(json.loads, Path(f).read_text().splitlines()) if x.get("set") == "heldout"}
    tuned, base = load(a.tuned), load(a.base)
    by_fam = defaultdict(list)
    for i, r in enumerate(held):
        if not r["meta"].get("stale_prompt") and f"h{i}" in tuned and f"h{i}" in base:
            by_fam[r["meta"]["family"]].append(f"h{i}")
    rng = random.Random(a.seed)
    for v in by_fam.values():
        rng.shuffle(v)
    ids, k = [], 0
    while len(ids) < a.n and any(len(v) > k for v in by_fam.values()):   # round-robin across families
        ids += [v[k] for v in by_fam.values() if len(v) > k]; k += 1
    ids = ids[:a.n]
    if a.all:
        ids = [f"h{i}" for i, r in enumerate(held) if not r["meta"].get("stale_prompt") and f"h{i}" in tuned and f"h{i}" in base]
    tag = f"{a.judge.split('/')[-1]}__{Path(a.tuned).stem}_vs_{Path(a.base).stem}"
    out_f = ROOT / "data/judge" / f"neutral__{tag}.jsonl"
    done = set()
    if out_f.exists():
        for l in out_f.read_text().splitlines():
            x = json.loads(l)
            if "error" not in x:
                done.add((x["id"], x["order"]))
    if a.one_order:
        orng = random.Random(a.seed + 1)
        jobs = [(i, orng.choice(("TB", "BT"))) for i in ids]
        jobs = [j for j in jobs if j not in done]
    else:
        jobs = [(i, o) for i in ids for o in ("TB", "BT") if (i, o) not in done]
    print(f"{len(ids)} prompts, {len(jobs)} calls to make ({len(done)} cached); judge {a.judge}; budget ${a.budget}", flush=True)
    spent, n_err, lock, stop = 0.0, 0, threading.Lock(), threading.Event()

    def work(job):
        if stop.is_set():
            return None
        i, order = job
        q = held[int(i[1:])]["prompt"]
        t, b = tuned[i]["answer"], base[i]["answer"]
        res = judge_one(key, a.judge, q, *((t, b) if order == "TB" else (b, t)))
        if "better" in res:
            pos = res["better"]
            res["winner"] = "tie" if pos == "tie" else ("T" if (pos == "A") == (order == "TB") else "B")
        return {"id": i, "order": order, "family": held[int(i[1:])]["meta"]["family"], **res}

    with cf.ThreadPoolExecutor(a.threads) as ex, out_f.open("a") as f:
        for fut in cf.as_completed([ex.submit(work, j) for j in jobs]):
            r = fut.result()
            if r is None:
                continue
            with lock:
                spent += r["cost"]; n_err += "error" in r
                f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
                if spent >= a.budget:
                    print(f"STOP: budget reached (${spent:.3f})", flush=True); stop.set()
                if n_err >= 3 and n_err > 0.05 * len(jobs):
                    print(f"STOP: {n_err} failed calls", flush=True); stop.set()
    rows = [json.loads(l) for l in out_f.read_text().splitlines() if "error" not in json.loads(l)]
    c = Counter(r["winner"] for r in rows)
    n = sum(c.values())
    print(f"spent ${spent:.3f} this run; {n} judgements: tuned {c['T']}, base {c['B']}, tie {c['tie']} "
          f"-> win rate {c['T'] / max(n, 1):.1%} (ties as half: {(c['T'] + 0.5 * c['tie']) / max(n, 1):.1%})", flush=True)


if __name__ == "__main__":
    main()
