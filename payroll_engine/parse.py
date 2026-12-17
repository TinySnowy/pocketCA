"""Regex extraction of rupee amounts from messy text (prompts and completions)."""
from __future__ import annotations

import re

# ₹1,50,800 | 150800 | 1.5L | 9 lakh(s) | 261k | Rs 20,000 — but not years, days or percentages
AMOUNT_RE = re.compile(
    r"(?<![\w.])(?:₹|rs\.?\s*|inr\s*)?"
    r"(\d{1,3}(?:,\d{2})*(?:,\d{3})|\d+(?:\.\d+)?)"
    r"\s*(lakhs?|lacs?|l\b|k\b|cr\b|crores?)?",
    re.I,
)
MULT = {"l": 100000, "lakh": 100000, "lakhs": 100000, "lac": 100000, "lacs": 100000, "k": 1000,
        "cr": 10000000, "crore": 10000000, "crores": 10000000}


def amounts(text: str, min_value: int = 100) -> list[int]:
    """All rupee-like amounts ≥ min_value (skips day counts, months and other small numbers)."""
    out = []
    for m in AMOUNT_RE.finditer(text):
        num, unit = m.group(1), (m.group(2) or "").lower()
        nxt = text[m.end():m.end() + 1]
        if nxt == "%":
            continue
        v = float(num.replace(",", "")) * MULT.get(unit, 1)
        if min_value <= v < 1e15:   # a runaway digit string in a degenerate answer isn't an amount
            out.append(int(round(v)))
    return out


RUPEE_RE = re.compile(r"₹(\d[\d,]*(?:\.\d+)?)(?:–(\d+(?:\.\d+)?))?(L\b|\s?lakhs?\b|\s?lacs?\b)?", re.I)


def rupee_amounts(text: str) -> list[int]:
    """Only explicitly marked ₹ amounts (used on completions, where every money figure carries ₹).
    Handles ₹1,50,800, ₹12L, ₹17.25L and slab ranges like ₹4–8L (both ends in lakh)."""
    out = []
    for m in RUPEE_RE.finditer(text):
        a, b, lakh = m.group(1), m.group(2), m.group(3)
        mult = 100000 if lakh else 1
        out.append(int(round(float(a.replace(",", "")) * mult)))
        if b:
            out.append(int(round(float(b) * mult)))
    return out
