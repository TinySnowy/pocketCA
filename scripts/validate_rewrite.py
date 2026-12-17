"""Validate rewritten rows and merge them into a new training file.

python scripts/validate_rewrite.py --train data/rows_v9_base.train.jsonl --run pilot --out data/rows_v10.train.jsonl

A rewritten row is accepted only if every check passes; otherwise the original row is kept and the reason logged.
  1. Working frozen: the merged completion is the original working + the new answer.
  2. Gate: every ₹ figure in the answer is an engine number, a rule constant or a numeric fact; every numeric fact
     still parses back from the prompt; ask rows keep a Missing facts section (scripts/gate.py check_row).
  3. No new numbers in the prompt: every amount in the new prompt was in the original prompt.
  4. Non-numeric facts survive (switch month, places, regime, gender, contract type, work week), and deliberately
     dropped facts stay missing.
  5. The headline states the engine's headline figure(s) (score_eval.headline_ok).
  6. No old-rule phrasing in the answer (87A without s.156, Form 16 without Form 130, the ₹7 lakh rebate, 10(10AA), 192A,
     the Payment of Gratuity Act as current law).
  7. Structure: bold headline first, exact section headings, scope line last, sane length.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from payroll_engine.parse import amounts  # noqa: E402
from payroll_engine.prompts import CITIES  # noqa: E402
from payroll_engine.families.more import STATE_CITY  # noqa: E402
from gate import check_row  # noqa: E402
from score_eval import headline_ok  # noqa: E402

MONTHS = ["Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar"]
MNUM = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6, "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11,
        "Dec": 12}
PLACES = sorted({c[0] if isinstance(c, (list, tuple)) else c for c in CITIES} | set(STATE_CITY.values())
                | set(STATE_CITY.keys()), key=len, reverse=True)
OLD_RULES = [(r"\b87A\b(?![^.\n]{0,60}156)(?<!earlier 87A)", "87A without s.156"),
             (r"Form[- ]?16\b(?![^.\n]{0,40}130)(?<!earlier Form 16)", "Form 16 without Form 130"),
             (r"(₹|Rs\.?\s?)7,00,000[^.\n]{0,30}rebate|₹7 ?L(akh)? rebate|rebate[^.\n]{0,30}(₹|Rs\.?\s?)7,00,000", "₹7 lakh rebate"),
             (r"10\(10AA\)", "10(10AA)"), (r"\b192A\b", "192A"),
             (r"Payment of Gratuity Act(?![^.\n]{0,60}(repealed|replaced))", "Payment of Gratuity Act as current")]
SECTIONS = ["**Flags**", "**Missing facts**", "**What to do next**"]


def month_present(m: str, text: str) -> bool:
    full = {"Jan": "January", "Feb": "February", "Mar": "March", "Apr": "April", "Jun": "June", "Jul": "July",
            "Aug": "August", "Sep": "September", "Oct": "October", "Nov": "November", "Dec": "December", "May": "May"}
    if re.search(rf"\b({m}|{full[m]}|{m}t)\w*", text, re.I):
        return True
    n = MNUM[m]
    return bool(re.search(rf"\b\d{{1,2}}[-/.]0?{n}[-/.](20)?2[67]\b|\b(20)?2[67]-0?{n}-\d{{1,2}}\b", text))


def facts_ok(orig: str, new: str, facts: dict, dropped: list) -> str | None:
    lo, ln = orig.lower(), new.lower()
    if facts.get("switch_month") and not month_present(facts["switch_month"], new):
        return f"switch month {facts['switch_month']} lost"
    for p in PLACES:
        if re.search(rf"\b{re.escape(p.lower())}\b", lo) and not re.search(rf"\b{re.escape(p.lower())}\b", ln):
            return f"place {p} lost"
    for kw, pat in [("regime", r"\b(old|new)\b[^.\n]{0,20}regime|regime[^.\n]{0,10}\b(old|new)\b"),
                    ("contract", r"fixed[- ]term|permanent"), ("gender", r"\b(woman|female|man|male|ladki|mahila)\b"),
                    ("week", r"\b[56][- ]day")]:
        if re.search(pat, lo):
            if not re.search(pat, ln):
                return f"{kw} lost"
            old_re = r"\bold\b[^.\n,]{0,8}regime|regime\W{0,3}\bold\b"     # "old regime", "Regime: Old"; not "old salary, new regime"
            if kw == "regime" and re.search(old_re, lo, re.I) and not re.search(old_re, ln, re.I):
                return "old regime changed"
        elif re.search(pat, ln) and kw in ("regime", "contract", "week"):
            return f"{kw} added"
    for d in dropped:
        if d == "leave_basis" and re.search(r"encash\w*[^.\n]{0,20}\b(on|at)\s+(basic|gross)", ln):
            return "dropped leave basis added"
    return None


def validate(row: dict, out: dict) -> tuple[str | None, dict | None]:
    working, old_answer = row["completion"].split("**Answer**", 1)
    ans = re.sub(r"nearest ₹ ?10\b(?!,\d|\d)", "nearest ten rupees", out.get("answer", "").strip())   # house wording
    prompt = out.get("prompt", "").strip() or row["prompt"]
    if not ans:
        return "empty answer", None
    if not ans.startswith("**"):
        return "headline not bold", None
    if not ans.splitlines()[-1].strip().startswith("_Based on"):
        return "scope line not last", None
    if "**Working**" in ans:
        return "working repeated", None
    for sec in ("**Flags**", "**What to do next**"):
        if sec in old_answer and sec not in ans:
            return f"lost {sec}", None
    if row["meta"]["dropped"] and "**Missing facts**" not in ans:
        return "ask row lost Missing facts", None
    ow, nw = len(old_answer.split()), len(ans.split())
    if not 0.5 * ow <= nw <= 2.5 * ow:
        return f"length {nw} vs {ow}", None
    if re.search(r"\b(the|my|this|our) (rules )?reference\b", ans, re.I):
        return "mentions the reference", None
    date = re.compile(r"\b\d{1,2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w* 20\d\d\b")
    for m in date.finditer(old_answer):              # a due date in the original answer must survive
        d, mon, y = m.group(0).split()
        if not re.search(rf"\b0?{int(d)} {mon[:3]}\w* {y}\b", ans):
            return f"date dropped {m.group(0)}", None
    for pat, name in OLD_RULES:            # our answers only: users may well write "Form 16" or "87A"
        hits = [l for l in ans.splitlines() if re.search(pat, l)]
        if name.startswith("Payment of Gratuity"):    # citing the old Act for the Kerala HC ruling is history, not current law
            hits = [l for l in hits if not re.search(r"Sebastian|ruling|decided|held|cross-refer", l)]
        if name.startswith("Form 16"):                # "Form 130 (pehle Form 16)", "…replaces Form 16" name both
            hits = [l for l in hits if "130" not in l]
        if hits:
            return f"old rule: {name}", None
    year = lambda x: 2025 <= x <= 2028          # "Nov 2026" is a date, not an amount
    noform = lambda t: re.sub(r"\b(Form\s?\d+\w*|12B|12BB|10E|(now|earlier|pehle|ab) (Form )?(122|124|130|39|16))\b",
                              "Form", t, flags=re.I)   # "Form 130", "12B, now 122" are names, not amounts
    orig_amts = set(amounts(noform(row["prompt"]), min_value=1))
    new_amts = [x for x in amounts(noform(prompt), min_value=100) if not year(x)]
    extra = [x for x in new_amts if not any(abs(x - o) <= 1 for o in orig_amts)]
    if extra:
        return f"new number in prompt {extra[:3]}", None
    lost = [x for x in amounts(noform(row["prompt"]), min_value=100)
            if not year(x) and not any(abs(x - y) <= 1 for y in new_amts)]
    if lost:
        return f"number dropped from prompt {lost[:3]}", None
    situation = re.compile(r"\bresign\w*|notice (period|is|of)\b|(serv\w*|put(ting)? in|gave|giving|give) (my |the )?notice|"
                           r"\bmy notice\b|put(ting)? in (my )?papers|(contract|term) (ends|ending|expir\w*)|"
                           r"full and final|final settlement|\bf&f\b|laid off|retrench\w*", re.I)
    added = [m.group(0) for m in situation.finditer(prompt) if not situation.search(row["prompt"])]
    if re.search(r"exit|last (working )?day|leaving", row["prompt"], re.I):   # already exiting: naming the F&F adds nothing
        added = [w for w in added if not re.fullmatch(r"full and final|final settlement|f&f", w, re.I)]
    if added:
        return f"situation added to prompt: {added[0]}", None
    why = facts_ok(row["prompt"], prompt, row["meta"]["facts"], row["meta"]["dropped"])
    if why:
        return why, None
    merged = {**row, "prompt": prompt, "completion": working.rstrip() + "\n\n**Answer**\n" + ans}
    g = check_row(merged)
    if g:
        return f"gate {g}", None
    if headline_ok(merged, merged["completion"]) is False:
        return "headline figure wrong", None
    return None, merged


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    rows = [json.loads(l) for l in Path(a.train).read_text().splitlines() if l.strip()]
    outs = {}
    for f in sorted((ROOT / "data/rewrite" / a.run / "out").glob("*.jsonl")):
        for l in f.read_text().splitlines():
            if l.strip():
                try:
                    x = json.loads(l); outs[x["id"]] = x
                except Exception:
                    pass
    expected = set()
    for f in sorted((ROOT / "data/rewrite" / a.run / "in").glob("*.jsonl")):
        expected |= {json.loads(l)["id"] for l in f.read_text().splitlines() if l.strip()}
    reasons, merged_rows, log = Counter(), list(rows), []
    for rid in sorted(expected, key=lambda s: int(s.split("-")[1])):
        i = int(rid.split("-")[1])
        if rid not in outs:
            reasons["missing output"] += 1; log.append({"id": rid, "reason": "missing output"}); continue
        why, m = validate(rows[i], outs[rid])
        if why:
            reasons[why.split(" [")[0].split(" (")[0] if why.startswith(("gate", "new number", "length")) else why] += 1
            log.append({"id": rid, "reason": why})
        else:
            m["meta"] = {**m["meta"], "rewritten": True}
            merged_rows[i] = m
            reasons["accepted"] += 1
    (ROOT / "data/rewrite" / a.run / "validation_log.jsonl").write_text("\n".join(json.dumps(x) for x in log) + "\n")
    print(f"expected {len(expected)} | outputs {len(set(outs) & expected)} | {dict(reasons.most_common())}")
    if a.out:
        Path(a.out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in merged_rows) + "\n")
        print(f"wrote {a.out}: {reasons['accepted']} rewritten rows, {len(rows) - reasons['accepted']} unchanged")


if __name__ == "__main__":
    main()
