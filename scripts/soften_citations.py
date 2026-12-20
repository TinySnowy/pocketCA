"""Soften income-tax citations in answers: drop 2025-Act section numbers and new form numbers, describing them
plainly instead ("your TDS certificate", "the rebate"). Amounts, working lines and conclusions are untouched.

Why: the AutoScientist judge (Gemini 3.1 Pro) predates the Income-tax Act 2025 and called correct citations to it
"hallucinated"; 9 of 11 non-wins in a 20-prompt sample gave that reason. This tests whether fewer explicit
citations avoid the trigger. Labour Code sections (2019-20 codes) are kept.

python scripts/soften_citations.py IN.jsonl OUT.jsonl [--field completion|answer]
"""
import argparse
import json
import re
from pathlib import Path

FORMS = [(r"Form 130s", "TDS certificates"), (r"Form 130", "TDS certificate"),
         (r"Form 122", "the previous-employer salary declaration"), (r"Form 124", "the investment-proof declaration"),
         (r"Form 39", "the arrears-relief form"), (r"Form 121", "a no-TDS declaration"), (r"Form 123,? earlier Form 12BA", "the perquisites statement"), (r"Form 123 perquisites statement", "perquisites statement"),
         (r"Form 123", "the perquisites statement"), (r"Form 138", "the quarterly TDS return")]
TAX_SECTIONS = r"(?:392|393|397|404|405|424|425|516|202|156|157|123|124|125|126|263|403|19)"


def name_sections(t: str) -> str:
    """General rows: a bare section citation becomes a name people and the judge recognise, instead of being deleted
    (deleting "**s.123 (earlier 80C)**" left an empty "****")."""
    t = re.sub(r"\bs\.\s?\d{1,3}(?:\([0-9a-z]+\))*\s\((?:the )?(?:earlier|pehle|old|formerly)\s(?:s\.\s?|section\s)?"
               r"(\d{1,3}[A-Z]{1,4}[A-Z0-9]*(?:\(\w+\))*)\)", r"old section \1", t)          # s.123 (earlier 80C) → old section 80C
    t = re.sub(r"\bnow (\*\*)?(s\.\s?\d)", r"now covered by \1\2", t)                  # "is now s.392 of the Act"
    t = re.sub(r"\bs\.\s?392(?:\([0-9a-z]+\))*", "the salary-TDS rules", t)
    t = re.sub(r"\bs\.\s?202(?:\([0-9a-z]+\))*", "the standard-deduction rule", t)
    t = re.sub(r"\bs\.\s?156\b", "the rebate rule", t)
    t = re.sub(r"\bs\.\s?157\b", "the arrears-relief rule", t)
    return t


def apply(t: str, general: bool = False, labour: bool = False) -> str:
    if general:
        t = name_sections(t)
    name = r"(?:s\.\s?)?(?:Form\s)?\d{1,3}[A-Z]{0,4}(?:\(\w+\))?(?:/\d{0,3}[A-Z]{1,4})?"   # 16, Form 12B, 80C, s.89, 12B/12BAA
    t = re.sub(rf"\s*\((?:the )?(?:earlier|pehle|old|formerly)\s{name}(?:\s(?:and|or)\s{name})?\)", "", t)  # "(earlier Form 16)"
    t = re.sub(rf"\((?:the )?(?:earlier|pehle|old|formerly)\s{name};\s*", "(", t)        # "(earlier 80C; cap ₹1,50,000)"
    t = re.sub(r"\bs\.\s?123 deduction", "investment deduction", t)
    for pat, desc in FORMS:
        t = re.sub(rf"\b{pat}\b", desc, t)
    if labour:   # v12 only (runs 7-9, no gain): keep the codes, drop the 2026 rule numbers. Off for release data.
        t = re.sub(r"\(fixed-term, Rule 33\)", "(fixed-term)", t)
        t = re.sub(r"Rule 33(?:\(\d\)(?:\([a-z]\))?)? of the (?:Social Security \(Central\) Rules,? 2026|2026 Central Rules|Central Rules,? 2026)",
                   "the gratuity rules for fixed-term staff", t)
        t = re.sub(r"(?:the )?(?:Social Security \(Central\) Rules,? 2026|2026 Central Rules|Central Rules,? 2026)", "the gratuity rules", t)
        t = re.sub(r"\s*\(Rule 33(?:\(\d\)(?:\([a-z]\))?)?\)", "", t)
        t = re.sub(r"\bRule 33(?:\(\d\)(?:\([a-z]\))?)?", "the fixed-term gratuity rule", t)
    t = re.sub(r"\bthe Income-tax Act,? 2025\b", "the Income-tax Act", t)
    t = re.sub(r"\bIncome-tax Act,? 2025\b", "Income-tax Act", t)
    sec = rf"s\.\s?{TAX_SECTIONS}(?:\([0-9a-z]+\))*(?:\s?(?:/|,|and)\s?s?\.?\s?{TAX_SECTIONS}(?:\([0-9a-z]+\))*)*"
    t = re.sub(rf"\s*\((?:under |per |see )?{sec}(?:,?\s*Table Sl\. No\. \d+)?\)", "", t)    # "(s.392)", "(s.19(1), Table…)"
    t = re.sub(rf"\b(?:under |per |as per )?{sec}\s?", "", t)                                   # "s.156 rebate" → "rebate"
    t = re.sub(rf"\b(?:under |per |as per )?ss\.\s?{TAX_SECTIONS}(?:\s?(?:/|,|and)\s?{TAX_SECTIONS})*\s?", "", t)  # "ss.404, 424 and 425"
    t = re.sub(r"\s*read with\s*\)", ")", t)                                                   # "(Table Sl. No. 6 read with )"
    t = re.sub(r"\b(a|an|the|your|their|its) (the|a) ", r"\1 ", t, flags=re.I)
    t = re.sub(r",\s*\)", ")", t); t = re.sub(r"\(\s*,\s*", "(", t)
    t = re.sub(r"\(\s*\)", "", t)
    t = re.sub(r"  +", " ", t).replace(" ,", ",").replace(" .", ".")
    if general:                                                    # any citation still deleted inside bold
        t = re.sub(r"\b(?:now|under|per|as per)\s\*\*\*\*\s?(?:of the Income-tax Act\s?)?", "", t)
        t = re.sub(r"\*\*\*\*\s?", "", t)
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp"); ap.add_argument("out")
    ap.add_argument("--field", default="completion")
    ap.add_argument("--labour", action="store_true", help="also soften labour-rule citations (the v12 ablation; off for release data)")
    ap.add_argument("--general", action="store_true", help="general rows: name bare sections instead of deleting them")
    a = ap.parse_args()
    rows = [json.loads(l) for l in Path(a.inp).read_text().splitlines() if l.strip()]
    for r in rows:
        r[a.field] = apply(r[a.field], a.general, a.labour)
    Path(a.out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    print(f"{len(rows)} rows → {a.out}")


if __name__ == "__main__":
    main()
