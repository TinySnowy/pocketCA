"""General in-domain rows: payroll / tax / employment questions that are NOT one of our calculations.

python scripts/general_rows.py questions --n 600 --run gen1 --budget 0.20     # step 1: write the questions
python scripts/general_rows.py answers --run gen1 --budget 1.00 [--limit 30]   # step 2: answer them
python scripts/general_rows.py validate --run gen1 --out data/rows_general.jsonl
python scripts/general_rows.py review --run gen1 --budget 1.00                 # step 3: LLM review of accepted rows

Why: tuned models trained only on working-first calculation rows invent numbers to fill a calculation when asked a
concept or advice question (G7 domain losses: an invented ₹72 lakh salary, UK figures). These rows teach the other
half of the switch: answer directly in prose, with no Working section and no invented figures.

Labels: no engine number is involved. The answer may use only figures that appear in the question or in
docs/rules_reference.md, and may not compute new ones (validate enforces both). Questions are deduped against the
124 domain proxy prompts (data/domain/domain_prompts.jsonl, kept as the eval) and every held-out set.

Cost guards as in rewrite_deepseek.py: output capped; a reply cut off by length is retried once with thinking off;
other billed failures are logged, not retried; network / 429 / 5xx retried with backoff (free); live spend stops at
--budget; stops if over 5% of recent calls fail in a billed way; raw replies cached, so reruns resume.
"""
import argparse
import concurrent.futures as cf
import json
import random
import re
import sys
import threading
import time
from collections import deque
from pathlib import Path

import requests
from datasketch import MinHashLSH

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from judge import URL, env_key  # noqa: E402
from gate import DUP_THRESHOLD, NUM_PERM, minhash  # noqa: E402
from payroll_engine.parse import amounts  # noqa: E402
from validate_rewrite import OLD_RULES  # noqa: E402

MODEL = "deepseek/deepseek-v4.1-flash-1214"
SCOPE = "_Based on central rules for Tax Year 2026-27; your state rules and contract may differ._"

TOPICS = [
    "HRA exemption and rent receipts (old vs new regime)", "standard deduction", "the s.156 rebate (earlier 87A) and the ₹12 lakh line",
    "old vs new regime: how to choose", "switching regime at filing vs at the employer", "Form 130 (earlier Form 16): what it is, Part A/B",
    "Form 122 (earlier 12B) when changing jobs", "Form 124 (earlier 12BB) and investment proofs", "AIS and Form 26AS mismatches",
    "why monthly TDS changes during the year", "advance tax for salaried people", "self-assessment tax and filing a return",
    "income-tax refunds after a job switch", "EPF vs EPS vs VPF", "EPF wage ceiling and the employer's share",
    "UAN, EPF transfer on a job change", "EPF withdrawal rules and tax", "CTC vs gross vs in-hand salary",
    "salary components: basic, DA, special allowance", "the Labour Code 50% wage rule", "professional tax by state",
    "perquisites: company car, rent-free accommodation, meal cards", "bonus and arrears taxation", "joining bonus clawback",
    "gratuity basics: who pays, eligibility, part of CTC", "gratuity for fixed-term employees", "leave encashment on exit and its tax",
    "notice period and notice buyout", "relieving letter or experience letter withheld", "full and final settlement timelines",
    "employment bonds and training-cost recovery", "non-compete clauses after leaving", "retrenchment and layoffs: what the law requires",
    "statutory bonus under the Code on Wages", "deductions an employer may make from wages", "payslip errors: what to check",
    "employer NPS contribution", "health insurance and the 80D-equivalent deduction", "s.123 (earlier 80C) investments",
    "salary arrears relief (s.157, Form 39)", "TDS when PAN is missing", "taxation of ESOPs and RSUs at a high level",
    "moonlighting / two jobs at once and tax", "late salary payment: employee rights",
]
# Round 2 (gen2): the domain-proxy categories G7 lost most (joining 0-20, payslip 3-21, filing 4-20, compliance 5-19,
# concept 7-41), split finer so questions vary.
TOPICS2 = [
    "offer letter: fixed vs variable pay, what is guaranteed", "offer letter: joining bonus and retention bonus terms",
    "relocation allowance and its tax", "probation period: notice, leave and confirmation", "appointment letter clauses to check before signing",
    "joining a new job mid-year: what to give payroll (Form 122, Form 124, PAN, UAN)", "background verification and relieving letter at joining",
    "comparing two offers: CTC vs in-hand at a high level", "notice period buyout by the new employer", "salary negotiation: which components matter",
    "reading a payslip: earnings vs deductions lines", "loss of pay (LOP) days on the payslip", "arrears shown on a payslip",
    "reimbursements (fuel, phone, internet) on the payslip", "the TDS line on the payslip changing month to month",
    "the professional tax line on the payslip", "employer vs employee PF lines on the payslip", "variable pay or incentive shown on the payslip",
    "gross vs net pay on the payslip", "a payslip error and how to raise it",
    "choosing the right ITR form as a salaried person", "filing a return with two Form 130s", "AIS or Form 26AS not matching Form 130",
    "claiming a refund when filing", "revised or belated return basics", "claiming HRA or other exemptions at filing that payroll missed",
    "choosing the regime while filing", "what happens if TDS was short and I file", "e-verifying a return and refund status",
    "employer's duty to issue Form 130 and deposit TDS", "Form 124 (earlier 12BB) declarations and proofs timeline",
    "PAN and Aadhaar linking for salary and EPF", "UAN activation and KYC", "employer's PF and ESI registration duties at a high level",
    "what payroll records an employee can ask for", "employer duties under the Labour Codes at a high level",
    "what 'wages' means under the Labour Codes", "how the new Labour Codes changed salary structures", "cost to company vs take-home in plain words",
    "taxable vs exempt parts of salary", "perquisites in plain words", "standard deduction vs exemptions vs deductions",
    "what TDS on salary is and how it is spread", "gratuity vs leave encashment vs bonus: differences", "full and final settlement in plain words",
]
# Round 3 (gen3): new ground, so the model learns plain-prose answers across what employees actually ask.
TOPICS3 = [
    "salary credited late or in parts", "appraisal, increment letter and salary revision arrears", "variable pay or performance bonus payout timing",
    "maternity benefit and leave", "paternity and other family leave", "leave types: casual, sick, earned, and what lapses",
    "leave carry-forward and encashment while in service", "working on a holiday or weekly off: pay or comp-off", "overtime pay rules",
    "shift, night-shift and on-call allowances", "work-from-home allowance and home internet reimbursement", "leave travel allowance (old regime)",
    "meal cards, food coupons and gifts from the employer", "group health insurance from the employer", "PF and gratuity nominations",
    "EPF interest and when it becomes taxable", "EPS pension: eligibility, scheme certificate, age 58", "PF advance or partial withdrawal while employed",
    "ESI eligibility, contributions and benefits", "Form 11 and PF declarations at joining", "NPS for employees: tier 1 vs tier 2, employer contribution",
    "interns, stipends and tax", "apprentices and trainees: pay and benefits", "contract staff vs company payroll: whose rules apply",
    "gig and platform workers under the Social Security Code", "minimum wages and the floor wage", "equal pay for equal work",
    "resignation: acceptance, withdrawal and last working day", "absconding or not serving notice: what the employer can do",
    "termination for misconduct: notice and dues", "suspension and subsistence allowance", "transfer to another city or office",
    "salary advance or employer loan (interest-free loan perquisite)", "home loan interest and house rent with salary income",
    "moving abroad mid-year: residency and salary tax at a high level", "working for a foreign employer from India",
    "ESOP and RSU basics: grant, vesting, exercise", "employer-provided car or driver for personal use",
    "income tax notice or demand for a salaried person: first steps", "rectifying a mistake in Form 130 issued by the employer",
    "TDS deducted but not deposited by the employer", "salary of a deceased employee: dues, nominee and family",
    "PF account issues: wrong name, date of birth, multiple UANs", "health insurance premium for parents and preventive check-up",
    "donations and other deductions under the old regime", "senior citizen parents as dependants: what can be claimed",
]
KINDS = {
    "concept": "a plain 'what is / how does it work' question with no numbers",
    "advice": "a 'should I / what do I do' question about their own situation, with at most one or two numbers that "
              "don't need a calculation to answer",
    "underspecified": "a question that sounds like it needs a calculation, but leaves out the facts needed for an "
                      "exact figure (e.g. CTC with no breakup, 'how much tax' with no regime or income split)",
    "employment_law": "a question about their rights or an employer's demand, where the honest answer depends on "
                      "facts or is legally unsettled",
    "process_timing": "a 'when / how long / by when / what happens next' question about a payroll, tax or exit process "
                      "(e.g. when Form 130 is issued, how long a PF transfer takes, when a refund or F&F should arrive)",
}
REGISTERS = ["casual English", "WhatsApp-style lowercase with abbreviations", "a polite email to HR or a CA",
             "Roman-script Hinglish", "a short worried message", "a pasted line from a payslip or HR letter plus a question",
             "one short line, no punctuation", "a long rambling message with some background first",
             "a question forwarded on behalf of a colleague or family member", "a fresher asking for the first time"]

Q_SYSTEM = """You write realistic questions that Indian salaried employees ask about payroll, tax and employment
(Tax Year 2026-27). Reply with a JSON list of strings only, no other text."""

A_SYSTEM = """You answer Indian salaried employees' questions about payroll, tax and employment for Tax Year 2026-27.
The RULES REFERENCE below is your only authority on rules, sections, form names, thresholds and amounts. Where it
conflicts with what you remember (87A, Form 16, the ₹7 lakh rebate, 80C, 10(10AA), 192A, the Payment of Gratuity
Act), the reference wins.

How to answer:
- First line: the direct answer to what was asked, in one or two sentences (bold the key point).
- Then a short explanation in plain words: a few sentences or 3–6 bullets. Explain jargon once.
- Do NOT write a calculation or a "Working" section, and do NOT compute any figure. Use only amounts that appear in
  the question or in the reference. Never make up a salary, balance, rate or date.
- If the exact answer needs facts the user hasn't given, say what you need and how each fact changes the answer,
  under a **Missing facts** heading. Explain the method in words instead of inventing numbers.
- Where the reference marks something unsettled, or the law depends on facts or a contract, say so; never give a
  legal verdict on a clause.
- Give new and old names together on first use, as the reference does: "Form 130 (earlier Form 16)", "s.156
  (earlier 87A)", "s.123 (earlier 80C)", "s.157 (earlier s.89) relief, claimed in Form 39 (earlier Form 10E)".
- EPF/EPS: never say the EPS wage ceiling is still ₹15,000; follow the reference on the 17 Sep 2026 change.
- Cite only the rules this question needs; don't add a standard paragraph about deductions or set-off when the
  question isn't about them.
- Known traps (from review of earlier answers):
  - Contract Act s.74: reasonable compensation not exceeding the amount named, "whether or not actual loss is proved".
  - Professional tax is still deducted by the employer under the new regime; only its income-tax deduction is denied.
  - PF wage is the lower of basic (+DA) and the ceiling; below the ceiling, PF is 12% of basic, not of the ceiling.
  - The reference gives no salary TDS rate for a missing PAN; don't state one.
  - The ₹18,000 supervisor exclusion is in the IR and OSH Code "worker" definitions; don't attach it to Code on Wages s.18.
  - Gratuity short of 5 years for permanent staff is not payable by default; near 4 years 7–11 months it is arguable
    only on the 240/190-day reading, never "likely yes".
  - Say "labour authority" (not "controlling authority"); the OSH Code is the OSH Code 2020.
  - Don't name a section or form number the reference doesn't give.
  - Filing: a return is compulsory when income exceeds ₹4,00,000 (new regime) even if the rebate makes the tax nil;
    the due date for salaried people is 31 July after the tax year (31 July 2027 for TY 2026-27), not 31 August.
  - The two-working-day rule is for final wages only; never apply it to PF, gratuity or refunds.
  - The investment deduction s.123 (earlier 80C) is ₹1,50,000 and old regime only; HRA exemption is old regime only.
- If the question is outside what the reference covers, give the general position briefly and say what to check;
  don't invent specifics.
- For an advice, process/timing or employment-rights question, include one short ready-to-use template the user can
  send (an email or message to HR, payroll, the employer or the CA, or a script for a conversation), 3–8 lines, in a
  quoted block (each line starting with "> "), with [brackets] for details the user fills in. Skip it for pure concept
  questions.
- End with **What to do next** (1–3 concrete actions), then this exact last line:
{scope}
- Length follows the question: a simple concept question can be 150–250 words; advice, process and rights questions
  usually need 300–450 words. Never more than 520. Indian English and Indian number format. Answer a Hinglish question in simple English (a little
  Hinglish is fine). Never mention "the reference" in your answer.

# RULES REFERENCE

{reference}"""


def post(key, body):
    for attempt in range(6):                    # nothing generated yet, so retries are free
        try:
            r = requests.post(URL, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=300)
        except requests.RequestException:
            time.sleep(min(60, 5 * 2 ** attempt)); continue
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(min(60, 5 * 2 ** attempt)); continue
        return r
    return None


def call(key, messages, think, max_out):
    """One guarded call: capped thinking; one thinking-off retry if cut off by length."""
    out = {"cost": 0.0, "attempts": []}
    for reasoning in (({"max_tokens": think}, {"enabled": False}) if think else ({"enabled": False},)):
        body = {"model": MODEL, "temperature": 0.8, "max_tokens": (think or 0) + max_out, "reasoning": reasoning,
                "usage": {"include": True}, "messages": messages}
        r = post(key, body)
        if r is None:
            out["error"] = "network/rate-limit"; return out
        if r.status_code != 200:
            out["error"] = f"http {r.status_code}: {r.text[:150]}"; return out
        j = r.json(); ch = (j.get("choices") or [{}])[0]; u = j.get("usage") or {}
        out["cost"] += u.get("cost") or 0
        out["attempts"].append({"finish": ch.get("finish_reason"), "out": u.get("completion_tokens")})
        if ch.get("finish_reason") == "length":
            continue
        out["text"] = ((ch.get("message") or {}).get("content") or "").strip()
        return out
    out["error"] = "cut off"
    return out


def run_pool(key, jobs, fn, raw: Path, budget: float, threads: int):
    spent, recent, n = 0.0, deque(maxlen=50), 0
    lock, stop = threading.Lock(), threading.Event()
    with cf.ThreadPoolExecutor(threads) as ex, raw.open("a") as f:
        for fut in cf.as_completed([ex.submit(lambda j: None if stop.is_set() else fn(j), j) for j in jobs]):
            res = fut.result()
            if res is None:
                continue
            with lock:
                n += 1; spent += res["cost"]
                recent.append("error" in res and not res["error"].startswith("network"))
                f.write(json.dumps(res, ensure_ascii=False) + "\n"); f.flush()
                if spent >= budget:
                    print(f"STOP: budget reached (${spent:.3f})", flush=True); stop.set()
                if len(recent) >= 20 and sum(recent) / len(recent) > 0.05:
                    print(f"STOP: billed failure rate {sum(recent)}/{len(recent)}", flush=True); stop.set()
    print(f"done: {n} calls, spent ${spent:.3f}", flush=True)


def check_balance(key, budget):
    for attempt in range(5):
        try:
            d = requests.get("https://openrouter.ai/api/v1/credits", headers={"Authorization": f"Bearer {key}"},
                             timeout=30).json()["data"]; break
        except requests.RequestException:
            time.sleep(5 * (attempt + 1))
    else:
        sys.exit("can't reach OpenRouter")
    left = d["total_credits"] - d["total_usage"]
    print(f"account balance ${left:.2f}; budget ${budget:.2f}", flush=True)
    if left < budget:
        sys.exit("balance below budget")


def cmd_questions(a, key):
    rng = random.Random(a.seed)
    per = 6
    jobs = []
    kinds = list(KINDS)
    topics = {1: TOPICS, 2: TOPICS2, 3: TOPICS3}[a.topics]
    for t_i, topic in enumerate(topics):
        for b in range(-(-a.n // (len(topics) * per))):      # ceil: a few spare questions; answers --limit trims
            kind = kinds[(t_i + b) % len(kinds)]
            regs = rng.sample(REGISTERS, 3)
            jobs.append({"id": f"q{t_i}-{b}", "topic": topic, "kind": kind, "registers": regs})
    raw = ROOT / "data/general" / a.run / "questions_raw.jsonl"
    raw.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(l)["id"] for l in raw.read_text().splitlines() if l.strip()} if raw.exists() else set()
    jobs = [j for j in jobs if j["id"] not in done]
    print(f"{len(jobs)} question batches to write ({per} questions each)", flush=True)

    def fn(j):
        user = (f"Write {per} different questions on this topic: {j['topic']}.\nEach is {KINDS[j['kind']]}.\n"
                f"Vary the wording and the asker's situation; spread them across these styles: {', '.join(j['registers'])}.\n"
                "Indian context, Tax Year 2026-27. Use only realistic, varied amounts if any. Don't number them.")
        res = call(key, [{"role": "system", "content": Q_SYSTEM}, {"role": "user", "content": user}], 0, 1500)
        return {**j, **res}
    run_pool(key, jobs, fn, raw, a.budget, a.threads)


def load_questions(run):
    """Parse the question batches, dedupe among themselves and against the domain proxy and held-out prompts."""
    lsh = MinHashLSH(threshold=DUP_THRESHOLD, num_perm=NUM_PERM)
    k = 0
    banned = [ROOT / "data/domain/domain_prompts.jsonl"] + [f for f in (ROOT / "data/heldout").glob("*.jsonl")
                                                             if not f.stem.endswith("_raw")]
    for f in banned:
        for l in f.read_text().splitlines():
            if l.strip():
                lsh.insert(f"b{k}", minhash(json.loads(l)["prompt"])); k += 1
    for other in (ROOT / "data/general").glob("*/rows.jsonl"):          # earlier rounds' kept questions
        if other.parent.name != run:
            for l in other.read_text().splitlines():
                if l.strip():
                    lsh.insert(f"b{k}", minhash(json.loads(l)["prompt"])); k += 1
    qs, dropped = [], 0
    for l in (ROOT / "data/general" / run / "questions_raw.jsonl").read_text().splitlines():
        x = json.loads(l)
        if "error" in x:
            continue
        try:
            items = json.loads(re.sub(r"^```(json)?|```$", "", x["text"].strip()).strip())
        except Exception:
            continue
        for n, q in enumerate(items if isinstance(items, list) else []):
            if not isinstance(q, str) or len(q) < 15:
                continue
            m = minhash(q)
            if lsh.query(m):
                dropped += 1; continue
            lsh.insert(f"q{x['id']}-{n}", m)
            qs.append({"id": f"{x['id']}-{n}", "topic": x["topic"], "kind": x["kind"], "prompt": q.strip()})
    return qs, dropped


def cmd_answers(a, key):
    qs, dropped = load_questions(a.run)
    raw = ROOT / "data/general" / a.run / "answers_raw.jsonl"
    done = {json.loads(l)["id"] for l in raw.read_text().splitlines()
            if l.strip() and "error" not in json.loads(l)} if raw.exists() else set()
    todo = [q for q in qs if q["id"] not in done]
    if a.limit:
        todo = random.Random(a.seed).sample(todo, min(a.limit, len(todo)))
    print(f"{len(qs)} questions ({dropped} dropped as near-duplicates of eval/held-out or each other); "
          f"{len(todo)} to answer", flush=True)
    system = A_SYSTEM.format(scope=SCOPE, reference=(ROOT / "docs/rules_reference.md").read_text())

    def fn(q):
        res = call(key, [{"role": "system", "content": system}, {"role": "user", "content": q["prompt"]}],
                   a.think, 1500)
        return {**q, **res}
    run_pool(key, todo, fn, raw, a.budget, a.threads)


def validate(q: str, ans: str, ref_amounts: set) -> str | None:
    if not ans.startswith("**"):
        return "no bold first line"
    if ans.splitlines()[-1].strip() != SCOPE:
        return "scope line not last"
    if "**Working**" in ans or re.search(r"\d[\d,]*\s*[×x*÷/]\s*\d[\d,]*\s*=", ans):
        return "calculation"
    if re.search(r"\b(the|my|this|our) (rules )?reference\b", ans, re.I):
        return "mentions the reference"
    if re.search(r"8\.33%[^.\n]{0,70}₹?15,000|EPS[^.\n]{0,40}(capped|limited|only up to|ceiling of|limit of)[^.\n]{0,25}₹?15,000", ans):
        return "EPS ceiling stated as ₹15,000"
    if re.search(r"controlling authority|OSH Code,? 2019|actual loss (has to|must) be (shown|proved)", ans, re.I):
        return "known wrong phrasing"
    if re.search(r"157[^.\n]{0,25}earlier (s\.)?10E", ans):
        return "s.157 mislabelled as earlier 10E"
    norm = re.sub(r"earlier s\.(87A|80C|80D|89)", r"earlier \1", ans)
    for pat, name in OLD_RULES:
        hits = [l for l in norm.splitlines() if re.search(pat, l)]
        if name.startswith("Payment of Gratuity"):
            hits = [l for l in hits if not re.search(r"Sebastian|ruling|decided|held", l)]
        if hits:
            return f"old rule: {name}"
    if not re.search(r"\*\*What to do next:?\*\*", ans):
        return "no next steps"
    nw = len(ans.split())
    if not 60 <= nw <= 560:
        return f"length {nw}"
    nosec = lambda t: re.sub(r"\b(s|section|sec|rule|para|table sl\. no)\.?\s?\d+[A-Z]*(\(\w+\))*([–-]\d+)?|"
                             r"\b(earlier|pehle) (s\.|section |form )?\d+[A-Z]*|\bform \d+\w*|\b(234|80|10)[A-Z]{1,3}\b",
                             " ", t, flags=re.I)        # section and form numbers aren't amounts
    qa = set(amounts(nosec(q), min_value=100))
    year = lambda x: 2000 <= x <= 2035
    bad = [x for x in amounts(nosec(ans), min_value=100) if not year(x) and x not in qa and x not in ref_amounts]
    if bad:
        return f"figure not in question or reference {bad[:3]}"
    return None


def cmd_validate(a, _key):
    ref_amounts = set(amounts((ROOT / "docs/rules_reference.md").read_text(), min_value=100))
    from collections import Counter
    reasons, rows = Counter(), []
    for l in (ROOT / "data/general" / a.run / "answers_raw.jsonl").read_text().splitlines():
        x = json.loads(l)
        if "error" in x:
            reasons["call error"] += 1; continue
        why = validate(x["prompt"], x["text"], ref_amounts)
        reasons[(why or "accepted").split(" [")[0]] += 1
        if not why:
            rows.append({"prompt": x["prompt"], "completion": x["text"],
                         "meta": {"family": f"general_{x['kind']}", "topic": x["topic"], "id": x["id"],
                                  "thinking_off": len(x["attempts"]) > 1, "source": f"deepseek:{a.run}"}})
    print(dict(reasons.most_common()))
    (ROOT / "data/general" / a.run / "rows.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    if a.out:
        Path(a.out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
        print(f"wrote {a.out}: {len(rows)} rows")


R_SYSTEM = """You review one answer from an Indian payroll / tax / employment assistant (Tax Year 2026-27) against the
RULES REFERENCE below, which is the only authority. Check every claim in the answer: sections, form names, thresholds,
dates, eligibility conditions, and whether something the reference marks unsettled is stated as settled. Also flag
claims the reference doesn't support that are likely wrong, advice that contradicts the facts in the question, and
statements irrelevant to the question. Don't flag style, length or missing extra detail.

Reply with JSON only: {{"severity": "ok" | "minor" | "major", "issues": ["<claim> -> <why wrong>", ...]}}
major = a wrong rule, section, form, threshold or verdict a user could act on; minor = imprecise or irrelevant.

# RULES REFERENCE

{reference}"""


def cmd_review(a, key):
    rows = [json.loads(l) for l in (ROOT / "data/general" / a.run / "rows.jsonl").read_text().splitlines() if l.strip()]
    raw = ROOT / "data/general" / a.run / "review_raw.jsonl"
    done = {json.loads(l)["id"] for l in raw.read_text().splitlines()
            if l.strip() and "error" not in json.loads(l)} if raw.exists() else set()
    todo = [r for r in rows if r["meta"]["id"] not in done]
    print(f"{len(todo)} rows to review", flush=True)
    system = R_SYSTEM.format(reference=(ROOT / "docs/rules_reference.md").read_text())

    def fn(r):
        res = call(key, [{"role": "system", "content": system},
                         {"role": "user", "content": f"QUESTION:\n{r['prompt']}\n\nANSWER:\n{r['completion']}"}],
                   a.think, 800)
        return {"id": r["meta"]["id"], **res}
    run_pool(key, todo, fn, raw, a.budget, a.threads)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["questions", "answers", "validate", "review"])
    ap.add_argument("--run", required=True)
    ap.add_argument("--n", type=int, default=600)
    ap.add_argument("--topics", type=int, default=1, help="1: round-1 topics, 2: round-2 targeted topics, 3: round-3 new ground")
    ap.add_argument("--budget", type=float, default=0.5)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--think", type=int, default=2000)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out")
    a = ap.parse_args()
    key = None if a.step == "validate" else env_key()
    if key:
        check_balance(key, a.budget)
    {"questions": cmd_questions, "answers": cmd_answers, "validate": cmd_validate, "review": cmd_review}[a.step](a, key)


if __name__ == "__main__":
    main()
