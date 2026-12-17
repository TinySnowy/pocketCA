"""Per-row paraphrase pass with a cheap model (DeepSeek via OpenRouter, thinking off).

python scripts/paraphrase.py --train data/rows_v10_base.train.jsonl --run para1 --limit 20 --budget 0.50

Each call gets only the row's question and its (already correct) answer, never the working or a rules reference,
and does two things: rewrite the question in an assigned style keeping every fact, and reword the answer freely
without changing any fact, number, section or form. scripts/validate_rewrite.py then checks every row, plus a
paraphrase check that no new section, form or Act appears.

Cost guards (failed calls that generated tokens are billed, so failures must be rare and never paid twice):
  - thinking disabled and an output cap, so calls can't run long
  - retries only for errors that happen before generation (network, 429, 5xx); a finished but cut-off or
    malformed reply is logged, not retried
  - a live spend total from OpenRouter's per-call cost; stop at --budget, or when over 5% of the last 50 calls fail
  - moderate parallelism, and the account balance checked before starting
Raw outputs are cached in data/paraphrase/<run>/raw.jsonl, so reruns resume and the dataset is rebuildable.
"""
import argparse
import concurrent.futures as cf
import json
import random
import sys
import threading
import time
from collections import deque
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from judge import URL, env_key  # noqa: E402

MODEL = "deepseek/deepseek-v4.1-flash-1214"
SEP = "=====ANSWER====="
STYLES = ["whatsapp", "long_email", "hinglish", "document_paste", "messy", "extra_details"]
STYLE_TEXT = {
    "keep": "Return the question exactly as given.",
    "whatsapp": "Rewrite it as a short, casual WhatsApp message: lowercase, abbreviations (pf, tds, sal), maybe two lines.",
    "long_email": "Rewrite it as a polite email to HR or a CA with a little context, then the question.",
    "hinglish": "Rewrite it in Roman-script Hindi-English mix, the way Indian employees type.",
    "document_paste": "Rewrite it as pasted lines from a payslip, Form 130 or HR letter, then a one-line question.",
    "messy": "Rewrite it with the facts in a jumbled order, a run-on sentence and a typo or two, still readable.",
    "extra_details": "Rewrite it with some real-sounding context that doesn't change the maths (job role, why they ask), adding no numbers.",
}
SYSTEM = f"""You rewrite one training example for an Indian payroll/tax assistant. You change wording only, never facts.

QUESTION: {{style}}
Keep every amount exactly (you may write 9,50,000 as 9.5L, ₹9.5 lakh or 950000), every date or month, city or state, tax
regime, gender, contract type and work week that it states. Add no new numbers and no new facts. Keep what is being asked.
Change the wording itself, not just the order of the facts. Don't add amounts the question doesn't contain (no PT rates,
tax figures or answers) even when pasting it as a document. If the question leaves something out (e.g. the tax regime or
the old employer's TDS), your version must leave it out too.

ANSWER: write it afresh, the way a different expert would say the same things. Vary it like this:
- the headline: a different construction that states the same figure(s) and conclusion ("You'll owe about ₹X at filing" /
  "Expect a bill of roughly ₹X when you file" / "₹X is still payable for the year");
- the table: you may relabel rows in plain words, but every amount stays in its row;
- sentences: change structure and word choice; split long ones, merge short ones; don't copy any sentence word for word,
  and reordering alone is not enough;
- flags and next steps: change their order and phrasing; vary the voice (direct "you", or neutral).
Keep exactly the same meaning:
- every ₹ amount and number, every section, rule, form and Act name, and every claim;
- every hedge and condition with the same strength. "likely", "may", "usually", "unsettled", "contested", "if", "unless"
  must not become certain, and certain statements must not become hedged;
- if the answer says a fact is missing, it must still say so and must not assume it;
- form names as the original writes them: "Form 130 (earlier Form 16)", never "Form 16" on its own;
- the headings **Flags**, **Missing facts** and **What to do next** (where present), the bold headline first, and the
  italic scope line as the last line.
Add no new facts, rules, sections, numbers or advice, and don't drop any content.

Example of the kind of change wanted (illustrative amounts):
Original flag: "Payroll projects your salary for the full year (s.392 average method), so a job you leave mid-year tends
to over-deduct."
Rewritten: "Because the old employer assumed you'd work there all year, it spread the tax as if your full-year salary
were coming (the s.392 average method); leaving mid-year usually means it took too much."

Reply in exactly this format and nothing else:
QUESTION:
<the question>
{SEP}
<the answer>"""


def build_items(train: str, skip_ids: set, seed: int, limit: int):
    rows = [json.loads(l) for l in Path(train).read_text().splitlines() if l.strip()]
    rng = random.Random(seed)
    items = []
    for i, r in enumerate(rows):
        style = "keep" if rng.random() < 0.3 else rng.choice(STYLES)
        if f"v10-{i}" in skip_ids or f"v9-{i}" in skip_ids:
            continue
        answer = r["completion"].split("**Answer**", 1)[1].strip()
        items.append({"id": f"v10-{i}", "prompt": r["prompt"], "answer": answer, "style": style})
    rng.shuffle(items)
    return items[:limit] if limit else items


def call(key: str, item: dict, seed: int):
    body = {"model": MODEL, "temperature": 1.0, "max_tokens": 2000, "seed": seed,
            "reasoning": {"enabled": False}, "usage": {"include": True},
            "messages": [{"role": "system", "content": SYSTEM.replace("{style}", STYLE_TEXT[item["style"]])},
                         {"role": "user", "content": f"QUESTION:\n{item['prompt']}\n\nANSWER:\n{item['answer']}"}]}
    for attempt in range(3):
        try:
            r = requests.post(URL, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=180)
        except requests.RequestException as e:          # nothing generated: safe to retry
            time.sleep(3 * (attempt + 1)); err = f"network: {e}"; continue
        if r.status_code in (429, 500, 502, 503, 504):   # refused or failed before generation: safe to retry
            time.sleep(5 * (attempt + 1)); err = f"http {r.status_code}"; continue
        if r.status_code != 200:
            return {"id": item["id"], "error": f"http {r.status_code}: {r.text[:200]}", "cost": 0}
        j = r.json()
        ch = (j.get("choices") or [{}])[0]
        u = j.get("usage") or {}
        out = {"id": item["id"], "style": item["style"], "finish": ch.get("finish_reason"),
               "cost": u.get("cost") or 0, "tokens_in": u.get("prompt_tokens"), "tokens_out": u.get("completion_tokens"),
               "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens")}
        text = (ch.get("message") or {}).get("content") or ""
        if out["finish"] != "stop" or SEP not in text:
            out["error"] = f"bad reply (finish={out['finish']}, chars={len(text)})"   # billed: logged, not retried
            out["text"] = text[:600]
            return out
        q, a = text.split(SEP, 1)
        q = q.strip()
        for label in ("**QUESTION:**", "QUESTION:", "**Question:**", "Question:"):
            if q.startswith(label):
                q = q[len(label):].strip()
        out["prompt"] = q
        out["answer"] = a.strip()
        return out
    return {"id": item["id"], "error": err, "cost": 0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--budget", type=float, required=True, help="stop when spend reaches this many dollars")
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--skip", default="", help="file of ids already rewritten (one per line)")
    a = ap.parse_args()
    key = env_key()
    bal = requests.get("https://openrouter.ai/api/v1/credits", headers={"Authorization": f"Bearer {key}"}, timeout=30).json()["data"]
    left = bal["total_credits"] - bal["total_usage"]
    print(f"account balance ${left:.2f}; budget ${a.budget:.2f}", flush=True)
    if left < a.budget:
        sys.exit("balance is below the budget: top up or lower --budget")
    skip = set(Path(a.skip).read_text().split()) if a.skip else set()
    out_dir = ROOT / "data/paraphrase" / a.run
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = out_dir / "raw.jsonl"
    done = {}
    if raw.exists():
        for l in raw.read_text().splitlines():
            x = json.loads(l)
            if "error" not in x:
                done[x["id"]] = x
    items = [x for x in build_items(a.train, skip, a.seed, a.limit) if x["id"] not in done]
    print(f"{len(items)} rows to paraphrase ({len(done)} cached)", flush=True)
    spent, recent, n_ok, n_err = 0.0, deque(maxlen=50), 0, 0
    lock, stop = threading.Lock(), threading.Event()

    def work(item):
        if stop.is_set():
            return None
        return call(key, item, a.seed + int(item["id"].split("-")[1]))

    with cf.ThreadPoolExecutor(a.threads) as ex, raw.open("a") as f:
        futs = [ex.submit(work, it) for it in items]
        for fut in cf.as_completed(futs):
            res = fut.result()
            if res is None:
                continue
            with lock:
                spent += res.get("cost") or 0
                failed = "error" in res
                recent.append(failed); n_err += failed; n_ok += not failed
                f.write(json.dumps(res, ensure_ascii=False) + "\n"); f.flush()
                if (n_ok + n_err) % 50 == 0:
                    print(f"  {n_ok + n_err} done, {n_err} failed, spent ${spent:.3f}", flush=True)
                if spent >= a.budget:
                    print(f"STOP: budget ${a.budget} reached (spent ${spent:.3f})", flush=True); stop.set()
                if len(recent) >= 50 and sum(recent) / len(recent) > 0.05:
                    print(f"STOP: failure rate {sum(recent)}/{len(recent)} in recent calls", flush=True); stop.set()
    print(f"done: {n_ok} ok, {n_err} failed, spent ${spent:.3f} "
          f"(${spent / max(n_ok + n_err, 1):.5f} per call)", flush=True)


if __name__ == "__main__":
    main()
