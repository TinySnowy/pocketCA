"""Render engine output into the house answer style (CLAUDE.md section 6).

The renderer only formats numbers it is handed; it never computes a label. Every figure it prints
is registered in `Answer.numbers`, which the gate later checks against the engine.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .engine import inr, r, slab_parts

# near the ₹12L line, explain why marginal relief does or doesn't bite; far above it, just say no rebate
MARGINAL_RELIEF_EXPLAIN_UPTO = 1300000

SCOPE_LINE ="_Based on central rules for Tax Year 2026-27; your state rules and contract may differ._"


def lakh(x: float) -> str:
    """₹17.25L style for slab ranges; exact to the rupee or falls back to inr()."""
    v = r(x)
    if v % 1000:
        return inr(v)
    s = f"{v / 100000:.2f}".rstrip("0").rstrip(".")
    return f"₹{s}L"


def lakh_range(lo: float, hi: float) -> str:
    """'₹4–8L' when both ends are round, else '₹12L–₹12,30,500'."""
    a, b = lakh(lo), lakh(hi)
    if a.endswith("L") and b.endswith("L"):
        return f"{a[:-1]}–{b[1:]}"
    return f"{a}–{b}"


@dataclass
class Answer:
    headline: str
    table: list[tuple[str, ...]] = field(default_factory=list)
    table_head: tuple[str, ...] = ("Item", "Amount")
    steps: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    next_steps: list[str] = field(default_factory=list)
    numbers: set[int] = field(default_factory=set)

    def money(self, x: float, sign: str = "") -> str:
        """Format and register an engine amount."""
        v = r(x)
        self.numbers.add(abs(v))
        if sign and v:
            return sign + inr(abs(v))
        return "−" + inr(-v) if v < 0 else inr(v)

    def render(self) -> str:
        out = [self.headline, ""]
        if self.table:
            out += ["| " + " | ".join(self.table_head) + " |", "|" + "---|" * len(self.table_head)]
            out += ["| " + " | ".join(row) + " |" for row in self.table] + [""]
        if self.steps:
            out += [f"{i}. {s}" for i, s in enumerate(self.steps, 1)] + [""]
        for title, items in (("Flags", self.flags), ("Missing facts", self.missing), ("What to do next", self.next_steps)):
            if items:
                out += [f"**{title}**"] + [f"- {x}" for x in items] + [""]
        out.append(SCOPE_LINE)
        return "\n".join(out)


def slab_line(a: Answer, taxable: float, regime: str) -> str:
    """'₹4–8L @5% = ₹20,000; …' from engine slab parts."""
    parts = slab_parts(taxable, regime)
    if not parts:
        return "Slab tax: nil (income within the nil slab)."
    total = sum(p[3] for p in parts)
    for lo, hi, _, t in parts:
        a.numbers.update({r(lo), r(hi), r(t)})
    txt = "; ".join(f"{lakh_range(lo, hi)} @{int(rate * 100)}% = {inr(t)}" for lo, hi, rate, t in parts)
    return f"Slab tax ({regime} regime): {txt}. Total {a.money(total)}."


def rebate_line(a: Answer, taxable: float, parts: dict, regime: str) -> str:
    """Explain the s.156 rebate / marginal relief outcome from engine parts."""
    reb = parts["rebate"]
    if regime == "new":
        if taxable <= 1200000:
            return f"s.156 rebate (was 87A): taxable income is within ₹12,00,000, so the rebate of {a.money(reb)} wipes out the tax."
        if reb:
            return (f"s.156 marginal relief: tax can't exceed the income above ₹12,00,000 "
                    f"({a.money(taxable - 1200000)}), so relief of {a.money(reb)} applies.")
        if taxable <= MARGINAL_RELIEF_EXPLAIN_UPTO:
            return (f"No s.156 rebate: income is above ₹12,00,000 and the slab tax is below the income over "
                    f"₹12,00,000 ({a.money(taxable - 1200000)}), so marginal relief doesn't apply.")
        return "No s.156 rebate: income is above ₹12,00,000."
    if reb:
        return f"s.156 rebate (old regime): income within ₹5,00,000, rebate {a.money(reb)}."
    return "No s.156 rebate in the old regime above ₹5,00,000."
