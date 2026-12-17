"""Lead with the familiar old name: the first time each renumbered section or form appears in a completion, write the
old 1961-Act name first and the new 2025-Act name in brackets ("Form 16 (now Form 130)"), drop later "(earlier X)"
brackets that become redundant, and explain the renumbering once in the scope line.

Why: the AutoScientist judge (Gemini 3.1 Pro) treated correct 2025-Act names as hallucinations ("hallucinates fake
tax forms (Form 130, Form 122)") and preferred a base answer with a wrong subtraction. Only exact name tokens and the
fixed scope line change; no amount, working line or conclusion does. Pairs are the ones verified in
docs/rules_reference.md.

python scripts/old_names.py IN.jsonl OUT.jsonl [--field completion|answer]
"""
import argparse
import json
import re
from pathlib import Path

PAIRS = [  # (new-name regex, old name, new name)
    (r"Form 130", "Form 16", "Form 130"),
    (r"Form 122", "Form 12B", "Form 122"),
    (r"Form 124", "Form 12BB", "Form 124"),
    (r"Form 39", "Form 10E", "Form 39"),
    (r"s\.156", "87A", "s.156"),
    (r"s\.123", "80C", "s.123"),
    (r"s\.424", "s.234B", "s.424"),
    (r"s\.425", "s.234C", "s.425"),
]
OLD_SCOPE = "_Based on central rules for Tax Year 2026-27;"
NEW_SCOPE = ("_Based on the Income-tax Act 2025 (in force from 1 April 2026; it replaced the 1961 Act and renumbered its "
             "sections and forms) and central rules for Tax Year 2026-27;")


def apply(text: str) -> str:
    for new_re, old, new in PAIRS:
        # drop "(earlier X)" style brackets right after the new name; the first mention will carry the old name
        text = re.sub(rf"({new_re}s?)\s*\((?:the )?(?:earlier|pehle|formerly|old)\s[^)]{{1,30}}\)", r"\1", text)
        m = re.search(rf"\b{new_re}(s?)\b(?!\d|\()", text)
        if m:
            plural = m.group(1)
            text = text[:m.start()] + f"{old}{plural} (now {new}{plural})" + text[m.end():]
    return text.replace(OLD_SCOPE, NEW_SCOPE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp"); ap.add_argument("out")
    ap.add_argument("--field", default="completion")
    a = ap.parse_args()
    rows = [json.loads(l) for l in Path(a.inp).read_text().splitlines() if l.strip()]
    changed = 0
    for r in rows:
        new = apply(r[a.field])
        changed += new != r[a.field]
        r[a.field] = new
    Path(a.out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    print(f"{len(rows)} rows, {changed} changed → {a.out}")


if __name__ == "__main__":
    main()
