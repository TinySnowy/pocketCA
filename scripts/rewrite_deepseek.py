"""Full-context rewrite with DeepSeek (the same job the Sonnet agents did), with capped thinking.

python scripts/rewrite_deepseek.py --train data/rows_v10_base.train.jsonl --ids FILE --run ds_full_b000 --budget 0.50

Each call gets the rewrite instructions (docs/rewrite_instructions.md), only the rules-reference sections relevant to
the row's family, and the row: facts, engine values, dropped facts, review hints, working, current answer, prompt
style. Output is plain text: the question, a separator line, the answer.

Cost guards: thinking capped (reasoning max_tokens) inside an overall output cap; a reply cut off by length is
retried once with thinking off (cheap, can't ramble); other billed failures are logged, never retried; network /
429 / 5xx errors (nothing generated) are retried; a live spend total stops at --budget, and the run stops if over 5%
of the last 50 calls fail. Raw replies are cached in data/rewrite/<run>/raw.jsonl.
"""
import argparse
import concurrent.futures as cf
import json
import re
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


def reference_sections() -> dict:
    """Split docs/rules_reference.md into its ## / # sections."""
    text = (ROOT / "docs/rules_reference.md").read_text()
    parts = re.split(r"\n(?=#{1,2} )", text)
    return {p.split("\n", 1)[0].strip("# ").strip(): p for p in parts}


def sections_for(family: str, secs: dict) -> str:
    want = ["Corrections needed", "Appendix: house conventions", "Also verified"]
    if family.startswith(("switch_", "ask_switch", "ask_form122")):
        want += ["High priority: income tax", "Medium priority: other income tax"]
        if family in ("switch_pt_states", "switch_offer_compare", "switch_regime_at_filing"):
            want += ["Low priority: professional tax"]
        if family in ("switch_epf_ceiling", "switch_offer_compare", "switch_regime_at_filing"):
            want += ["High priority: EPF"]
    elif family.startswith("gratuity_") or family in ("ask_gratuity_contract_type", "fnf_statement"):
        want += ["High priority: gratuity", "Medium priority: exit and wages"]
    elif family == "ask_leave_policy" or family.startswith("exit_") or family == "deduction_cap":
        want += ["Medium priority: exit and wages", "Medium priority: other income tax"]
        if family == "exit_epf_withdrawal":
            want += ["High priority: EPF"]
        if family in ("exit_fnf_timelines", "exit_retrenchment"):
            want += ["High priority: gratuity"]          # s.56(3) 30-day deadline, eligibility
    out = [v for k, v in secs.items() if any(k.startswith(w) for w in want)]
    return "\n\n".join(out)


def system_prompt(family: str, secs: dict) -> str:
    instr = (ROOT / "docs/rewrite_instructions.md").read_text()
    instr = instr.split("## Output", 1)[0] + instr.split("## Rewriting the answer", 1)[1].join(["## Rewriting the answer", ""])
    return (instr + "\n\n## Output for this call\nReply in exactly this format and nothing else:\nQUESTION:\n<the rewritten "
            f"question>\n{SEP}\n<the rewritten answer>\n\nThink briefly: check each claim against the facts and the rules "
            "below, then write.\n\n# RULES REFERENCE (the sections relevant to this row)\n\n" + sections_for(family, secs))


def user_content(item: dict) -> str:
    keep = ["family", "facts", "values", "dropped", "review_issues", "prompt_style", "prompt", "working", "answer"]
    return json.dumps({k: item[k] for k in keep}, ensure_ascii=False, indent=1)


def call(key: str, item: dict, secs: dict, think_budget: int):
    def post(reasoning):
        body = {"model": MODEL, "temperature": 0.7, "max_tokens": think_budget + 2500, "reasoning": reasoning,
                "usage": {"include": True},
                "messages": [{"role": "system", "content": system_prompt(item["family"], secs)},
                             {"role": "user", "content": user_content(item)}]}
        for attempt in range(6):                       # nothing generated yet, so retries are free
            try:
                r = requests.post(URL, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=300)
            except requests.RequestException as e:
                time.sleep(min(60, 5 * 2 ** attempt)); continue
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(min(60, 5 * 2 ** attempt)); continue
            return r
        return None

    out = {"id": item["id"], "cost": 0.0, "attempts": []}
    for reasoning in ({"max_tokens": think_budget}, {"enabled": False}):
        r = post(reasoning)
        if r is None:
            out["error"] = "network/rate-limit"; return out
        if r.status_code != 200:
            out["error"] = f"http {r.status_code}: {r.text[:150]}"; return out
        j = r.json(); ch = (j.get("choices") or [{}])[0]; u = j.get("usage") or {}
        out["cost"] += u.get("cost") or 0
        out["attempts"].append({"finish": ch.get("finish_reason"), "in": u.get("prompt_tokens"),
                                "out": u.get("completion_tokens"),
                                "think": (u.get("completion_tokens_details") or {}).get("reasoning_tokens")})
        text = (ch.get("message") or {}).get("content") or ""
        if ch.get("finish_reason") == "length":
            continue                                   # cut off: one retry with thinking off
        if SEP not in text:
            out["error"] = f"bad reply (finish={ch.get('finish_reason')})"; out["text"] = text[:400]; return out
        q, a = text.split(SEP, 1)
        q = q.strip()
        for label in ("**QUESTION:**", "QUESTION:", "**Question:**", "Question:"):
            if q.startswith(label):
                q = q[len(label):].strip()
        out["prompt"], out["answer"] = q, a.strip()
        return out
    out["error"] = "cut off twice"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--ids", required=True, help="JSONL of input items (as built by rewrite_batches.py)")
    ap.add_argument("--run", required=True)
    ap.add_argument("--budget", type=float, required=True)
    ap.add_argument("--think", type=int, default=2500)
    ap.add_argument("--threads", type=int, default=10)
    a = ap.parse_args()
    key = env_key()
    for attempt in range(5):
        try:
            bal = requests.get("https://openrouter.ai/api/v1/credits", headers={"Authorization": f"Bearer {key}"},
                               timeout=30).json()["data"]; break
        except requests.RequestException:
            time.sleep(5 * (attempt + 1))
    else:
        sys.exit("can't reach OpenRouter to check the balance")
    left = bal["total_credits"] - bal["total_usage"]
    print(f"account balance ${left:.2f}; budget ${a.budget:.2f}", flush=True)
    if left < a.budget:
        sys.exit("balance below budget")
    rows = [json.loads(l) for l in Path(a.train).read_text().splitlines() if l.strip()]
    items = []
    for l in Path(a.ids).read_text().splitlines():
        if not l.strip():
            continue
        x = json.loads(l)
        i = int(x["id"].split("-")[1])
        r = rows[i]
        working, answer = r["completion"].split("**Answer**", 1)
        items.append({**x, "id": f"v10-{i}", "prompt": r["prompt"], "working": working.rstrip(), "answer": answer.strip(),
                      "facts": r["meta"]["facts"], "values": r["meta"]["values"], "dropped": r["meta"]["dropped"]})
    out_dir = ROOT / "data/rewrite" / a.run
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = out_dir / "raw.jsonl"
    if raw.exists():                                   # resume: never pay twice for a finished row
        done = {json.loads(l)["id"] for l in raw.read_text().splitlines() if l.strip() and "error" not in json.loads(l)}
        items = [it for it in items if it["id"] not in done]
        print(f"{len(done)} cached, {len(items)} to do", flush=True)
    secs = reference_sections()
    spent, recent, n_ok, n_err = 0.0, deque(maxlen=50), 0, 0
    lock, stop = threading.Lock(), threading.Event()

    def work(it):
        return None if stop.is_set() else call(key, it, secs, a.think)

    with cf.ThreadPoolExecutor(a.threads) as ex, raw.open("a") as f:
        for fut in cf.as_completed([ex.submit(work, it) for it in items]):
            res = fut.result()
            if res is None:
                continue
            with lock:
                spent += res["cost"]; bad = "error" in res; n_err += bad; n_ok += not bad
                recent.append(bad and not res["error"].startswith("network"))   # only billed failures trip the stop
                f.write(json.dumps(res, ensure_ascii=False) + "\n"); f.flush()
                if spent >= a.budget:
                    print(f"STOP: budget reached (${spent:.3f})", flush=True); stop.set()
                if len(recent) >= 20 and sum(recent) / len(recent) > 0.05:
                    print(f"STOP: failure rate {sum(recent)}/{len(recent)}", flush=True); stop.set()
    think = [t["think"] or 0 for l in raw.read_text().splitlines() for t in json.loads(l).get("attempts", [])[:1]]
    print(f"done: {n_ok} ok, {n_err} failed, spent ${spent:.3f} (${spent / max(n_ok + n_err, 1):.5f}/row); "
          f"thinking tokens median {sorted(think)[len(think) // 2] if think else 0}, max {max(think) if think else 0}", flush=True)


if __name__ == "__main__":
    main()
