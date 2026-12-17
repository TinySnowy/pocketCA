"""Shared helpers for template prompts: messy-but-parseable amount, date and month formats."""
from __future__ import annotations

import random

from .engine import FY_MONTHS, inr, r

MONTH_FULL = {"Apr": "April", "May": "May", "Jun": "June", "Jul": "July", "Aug": "August", "Sep": "September",
              "Oct": "October", "Nov": "November", "Dec": "December", "Jan": "January", "Feb": "February",
              "Mar": "March"}


def amount(x: float, rng: random.Random, styles=("inr", "plain", "lakh", "rupee_comma")) -> str:
    """One of several human formats for the same amount. Every format parses back exactly."""
    v = r(x)
    style = rng.choice(styles)
    if style == "lakh" and v % 1000 == 0 and v >= 100000:
        s = f"{v / 100000:.2f}".rstrip("0").rstrip(".")
        return rng.choice([f"{s}L", f"{s} lakh", f"{s} lakhs", f"₹{s}L"])
    if style == "k" and v % 500 == 0 and v < 1000000:
        s = f"{v / 1000:.1f}".rstrip("0").rstrip(".")
        return f"{s}k"
    if style == "plain":
        return str(v)
    if style == "rupee_comma":
        return inr(v)[1:]
    return inr(v)


CAL_MONTH = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}


def fy_month_year(month: str) -> str:
    """'Oct' → 'Oct 2026', 'Jan' → 'Jan 2027' (Tax Year 2026-27)."""
    return f"{month} {2026 if FY_MONTHS.index(month) < 9 else 2027}"


def switch_date(month: str, rng: random.Random) -> str:
    """A first-of-month date that reads correctly after 'on' ('switched on 1 Oct 2026')."""
    my = fy_month_year(month)
    m, y = my.split()
    return rng.choice([f"1 {m} {y}", f"1st {MONTH_FULL[m]}", f"1 {MONTH_FULL[m]} {y}", f"01-{CAL_MONTH[m]:02d}-{y}"])


def fmt_date(d, rng: random.Random) -> str:
    """One of several Indian date formats for a datetime.date."""
    mon = d.strftime("%b")
    return rng.choice([f"{d.day:02d}/{d.month:02d}/{d.year}", f"{d.day} {mon} {d.year}", f"{d.day:02d}-{d.month:02d}-{d.year}",
                       f"{d.day} {MONTH_FULL.get(mon, mon)} {d.year}", d.isoformat()])


# Fictional employers only (CLAUDE.md rule 11: synthetic identities).
COMPANIES = ["Nimbus Analytics", "Kestrel Fintech", "Saffron Retail Pvt Ltd", "Bluegill Software", "Tarang Logistics",
             "Orchid Health Services", "Peregrine Labs", "Vistara Foods Pvt Ltd", "Copperleaf Consulting",
             "Indigo Grid Systems", "Monsoon Media", "Quillstone Tech", "Banyan Capital Services", "Lotuspoint Pharma",
             "Riverstone Infra", "Halcyon Edtech", "Ashoka Textiles", "Sundial Mobility", "Kaveri Microsystems",
             "Northwind Payroll Solutions"]

CITIES = [("Bengaluru", "Karnataka"), ("Pune", "Maharashtra"), ("Mumbai", "Maharashtra"), ("Hyderabad", "Telangana"),
          ("Chennai", "Tamil Nadu"), ("Kolkata", "West Bengal"), ("Ahmedabad", "Gujarat"), ("Gurugram", "Haryana"),
          ("Noida", "Uttar Pradesh"), ("Delhi", "Delhi"), ("Jaipur", "Rajasthan"), ("Kochi", "Kerala")]
PT_STATES = {"Karnataka", "Maharashtra", "Telangana", "Tamil Nadu", "West Bengal", "Gujarat", "Kerala"}


def breakup(monthly: int, rng: random.Random) -> tuple[int, int, int]:
    """Split a monthly gross into basic / HRA / special that add up exactly."""
    basic = int(round(monthly * rng.uniform(0.35, 0.5) / 500) * 500)
    hra = int(round(basic * rng.choice([0.4, 0.5]) / 500) * 500)
    return basic, hra, monthly - basic - hra


def breakup_text(monthly: int, rng: random.Random) -> str:
    """Gross with its components, as people paste it: the gross is always stated."""
    b, h, sp = breakup(monthly, rng)
    k = lambda x: amount(x, rng, ("inr", "plain", "k", "rupee_comma"))
    return rng.choice([f"gross {k(monthly)}/month (basic {k(b)}, HRA {k(h)}, special {k(sp)})",
                       f"{k(monthly)} a month: Basic {k(b)} | HRA {k(h)} | Spl allowance {k(sp)}",
                       f"salary {k(monthly)} pm (basic {k(b)} + hra {k(h)} + other allowances {k(sp)})"])


def span(months: list[str]) -> str:
    return f"{months[0]}–{months[-1]}"


def compose(rng: random.Random, openers: list[str], clauses: list[str], questions: list[str],
            register: str = "plain") -> str:
    """Opener + shuffled fact clauses + question. register: plain | casual | email.
    Every clause carries its facts, so parse-back works whatever the order."""
    body = clauses[:]
    rng.shuffle(body)
    opener = rng.choice(openers)
    q = rng.choice(questions)
    if register == "email":
        greet = rng.choice(["Hi,", "Hello,", "Dear HR team,", "Hi team,", ""])
        sign = rng.choice(["Thanks.", "Regards.", "Thanks in advance!", ""])
        text = " ".join(x for x in [greet, opener, ". ".join(body) + ".", q, sign] if x)
    else:
        sep = rng.choice([". ", ", ", ". ", "\n"]) if register == "casual" else ". "
        text = " ".join(x for x in [opener, sep.join(body) + ("." if sep != "\n" else ""), q] if x)
        if register == "casual" and rng.random() < 0.5:
            text = text.lower()
    return text.strip()
