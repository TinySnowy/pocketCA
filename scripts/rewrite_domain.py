"""Rewrite the answers of Adaption's domain-augmentation rows (personal finance, HR, legal) so they are complete,
accurate and helpful. Questions are kept exactly; labels the prompt explicitly asks for are kept and explained.

python scripts/rewrite_domain.py answer --inp data/augmented/w2_aug1500_added.json --run dom1 --limit 30 --budget 0.06
python scripts/rewrite_domain.py answer --inp data/augmented/w2_aug1500_added.json --run dom1 --budget 1.40
python scripts/rewrite_domain.py validate --inp data/augmented/w2_aug1500_added.json --run dom1

Same guards as general_rows.py: capped thinking, one thinking-off retry on a length cut, free retries on network/429,
stop at --budget or when over 5% of recent calls fail in a billed way; raw replies cached, so reruns resume.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from general_rows import call, run_pool, check_balance  # noqa: E402
from judge import env_key  # noqa: E402

FORMAT = re.compile(r"\b(only|one word|single word|respond with|answer with|output|classify|label|choose from|one of)\b",
                    re.I)

SYSTEM = """You write the best possible answer to a question about personal finance, consumer banking, workplace HR or
employment law, for a person who asked it. Reply with the answer only.

Rules:
- Answer the question exactly as asked. Use the country, currency and laws the question implies (a US question gets a
  US answer, a Kenyan one a Kenyan answer). If no country is clear, answer in general terms and say briefly where rules
  differ by country. Never assume India unless the question is about India.
- Be accurate. Don't invent specific figures, thresholds, deadlines or legal citations you aren't sure of; say how the
  person can check instead.
- Structure: the direct answer first (one or two sentences, key point in bold), then the explanation in short
  paragraphs or bullets, then concrete next steps where useful.
- Length: usually 150–400 words. If the question asks you to draft a document (a job posting, a letter, a policy), write
  the complete document as requested.
- If the question demands a specific output format (one label, one word, a list, JSON), follow it.
- No filler, no "As an AI", and never mention a draft, an existing answer, an original answer or a dataset: write
  as if answering from scratch, even where you correct something.
- Write 150-450 words unless the question demands a longer document."""


def user_msg(r, mode):
    q, a = r["original_prompt"], r["original_completion"].strip()
    if mode == "label":
        return (f"QUESTION:\n{q}\n\nThe correct answer for this question is the label: \"{a}\".\n"
                f"Write the answer: the exact label \"{a}\" on the first line, then 2–4 sentences explaining which "
                "details in the question support it.")
    if mode == "complaint":
        return (f"QUESTION (a consumer describing a problem with a financial company):\n{q}\n\n"
                "Write genuinely helpful advice for this person: what their rights likely are, what to do next "
                "(escalation steps, documents to keep, where to complain), and what outcome to expect.")
    return (f"QUESTION:\n{q}\n\nAn existing answer, which may be incomplete, informal or wrong (use what is correct, fix "
            f"the rest):\n{a}\n\nWrite the best answer to the question.")


def mode_of(r):
    a = r["original_completion"].strip()
    if len(a.split()) <= 4:
        return "label" if FORMAT.search(r["original_prompt"][-400:]) else "complaint"
    return "answer"


def cmd_answer(a, key):
    rows = json.loads(Path(a.inp).read_text())
    raw = ROOT / "data/augmented" / a.run / "answers_raw.jsonl"
    raw.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(l)["i"] for l in raw.read_text().splitlines()
            if l.strip() and "error" not in json.loads(l)} if raw.exists() else set()
    only = set(json.loads(Path(a.only).read_text())) if a.only else None
    jobs = [i for i in range(len(rows)) if i not in done and (only is None or i in only)][: a.limit or None]
    print(f"{len(jobs)} rows to answer ({Counter(mode_of(rows[i]) for i in jobs)})", flush=True)

    def fn(i):
        r = rows[i]; m = mode_of(r)
        res = call(key, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user_msg(r, m)}],
                   a.think, 1400)
        return {"i": i, "mode": m, **res}
    run_pool(key, jobs, fn, raw, a.budget, a.threads)


def check(r, mode, text):
    if not text:
        return "empty"
    if re.search(r"\b(as an ai|existing answer|the draft|this dataset|original answer)\b", text, re.I):
        return "meta talk"
    nw = len(text.split())
    if mode == "label":
        lab = r["original_completion"].strip().strip('"').lower()
        first = text.strip().splitlines()[0].strip().strip('*"').strip().rstrip(".").lower()
        if first != lab.rstrip("."):
            return "label changed"
        return None if nw <= 160 else f"length {nw}"
    if nw < 60:
        return f"too short {nw}"
    doc = re.search(r"\b(draft|compose|generate|create|write)\b.{0,80}\b(posting|description|listing|requisition|"
                    r"document|letter|policy|response)\b", r["original_prompt"][:600], re.I | re.S)
    if nw > (1600 if doc else 900):     # a requested document (e.g. a job posting) is legitimately long
        return f"too long {nw}"
    return None


def cmd_validate(a, _key):
    rows = json.loads(Path(a.inp).read_text())
    raw = ROOT / "data/augmented" / a.run / "answers_raw.jsonl"
    why, out = Counter(), []
    for l in raw.read_text().splitlines():
        x = json.loads(l)
        if "error" in x:
            why["call error"] += 1; continue
        r = rows[x["i"]]
        w = check(r, x["mode"], x["text"])
        why[(w or "accepted").split(" ")[0] if w and w.startswith(("length", "too")) else (w or "accepted")] += 1
        if not w:
            out.append({"prompt": r["original_prompt"], "completion": x["text"],
                        "meta": {"family": f"domain_{r.get('domain', 'other')}", "mode": x["mode"],
                                 "source": "adaption_domain_augmentation+deepseek_rewrite"}})
    (ROOT / "data/augmented" / a.run / "rows.jsonl").write_text(
        "\n".join(json.dumps(o, ensure_ascii=False) for o in out) + "\n")
    print(dict(why.most_common()), f"→ {len(out)} rows", flush=True)


REVIEW = """You are a strict fact-checker. Check the ANSWER to the QUESTION for:
- factual errors (wrong rules, thresholds, deadlines, form or line numbers, product facts);
- wrong arithmetic or figures that contradict the answer's own working;
- invented specifics (figures, citations, quotations) presented as fact without support;
- answering as if a document or text was provided when it was not, or ignoring provided text;
- failing to answer what was asked.
Reply with JSON only: {"severity": "ok" | "minor" | "major", "issues": ["<short description>", ...]}.
Use "ok" with an empty list only if you find no problem."""


def cmd_review(a, key):
    rows = [json.loads(l) for l in (ROOT / "data/augmented" / a.run / "rows.jsonl").read_text().splitlines() if l.strip()]
    raw = ROOT / "data/augmented" / a.run / "review_raw.jsonl"
    done = {json.loads(l)["k"] for l in raw.read_text().splitlines()
            if l.strip() and "error" not in json.loads(l)} if raw.exists() else set()
    jobs = [k for k in range(len(rows)) if k not in done][: a.limit or None]
    print(f"{len(jobs)} rows to review", flush=True)

    def fn(k):
        r = rows[k]
        res = call(key, [{"role": "system", "content": REVIEW},
                         {"role": "user", "content": f"QUESTION:\n{r['prompt']}\n\nANSWER:\n{r['completion']}"}],
                   a.think, 600)
        return {"k": k, "prompt": r["prompt"][:200], **res}
    run_pool(key, jobs, fn, raw, a.budget, a.threads)


def cmd_keep(a, _key):
    rows = [json.loads(l) for l in (ROOT / "data/augmented" / a.run / "rows.jsonl").read_text().splitlines() if l.strip()]
    rev = {}
    for l in (ROOT / "data/augmented" / a.run / "review_raw.jsonl").read_text().splitlines():
        x = json.loads(l)
        if "error" in x:
            continue
        t = x.get("text", "")
        try:
            rev[x["k"]] = json.loads(t[t.find("{"):t.rfind("}") + 1])
        except Exception:
            rev[x["k"]] = {"severity": "unparsed", "issues": []}
    sev = Counter(rev.get(k, {}).get("severity", "not reviewed") for k in range(len(rows)))
    kept = [r for k, r in enumerate(rows) if rev.get(k, {}).get("severity") == "ok" and not rev[k].get("issues")]
    flags = [{"prompt": rows[k]["prompt"][:300], **v} for k, v in rev.items() if v.get("severity") != "ok" or v.get("issues")]
    (ROOT / "data/augmented" / a.run / "rows.reviewed.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in kept) + "\n")
    (ROOT / "data/augmented" / a.run / "review_flags.json").write_text(json.dumps(flags, ensure_ascii=False, indent=1))
    print("severity:", dict(sev), f"→ kept {len(kept)} zero-issue rows", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["answer", "validate", "review", "keep"])
    ap.add_argument("--inp", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", help="JSON list of row indexes to (re)do")
    ap.add_argument("--budget", type=float, default=0.1)
    ap.add_argument("--think", type=int, default=800)
    ap.add_argument("--threads", type=int, default=10)
    a = ap.parse_args()
    key = env_key()
    if a.step in ("answer", "review"):
        check_balance(key, a.budget)
    {"answer": cmd_answer, "validate": cmd_validate, "review": cmd_review, "keep": cmd_keep}[a.step](a, key)


if __name__ == "__main__":
    main()
