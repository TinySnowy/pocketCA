"""Granular arithmetic traces: one small operation per line, so a small model can follow them.

Used two ways (scripts/generate.py --format): as the visible numbered steps ("steps"), or as the
reasoning block before the unchanged answer ("think"). Every chain asserts it reproduces the
engine's own result, so a trace can never disagree with the label; every number is registered
with the Answer so the gate can check it.
"""
from __future__ import annotations

from datetime import date, timedelta

from .engine import (FY_MONTHS, NO_PT_STATES, STD_DED, epf_month, income_tax, normalize_state, pt_annual, pt_month,
                     pt_tamil_nadu_halfyear, r, round10, service_between, service_years, slab_parts)
from .render import Answer


class Trace:
    def __init__(self, a: Answer):
        self.a, self.lines = a, []

    def m(self, x: float) -> str:
        """Money: whole rupees, or paise when the exact value isn't whole (registered rounded)."""
        if abs(x - round(x)) < 1e-9:
            return self.a.money(x)
        self.a.numbers.add(abs(r(x)))
        whole = self.a.money(int(x)) if x >= 0 else self.a.money(-int(-x))
        return f"{whole}.{int(round(abs(x) * 100)) % 100:02d}"

    def add(self, line: str):
        self.lines.append(line)

    def sum_(self, label: str, xs: list[float]) -> float:
        total = sum(xs)
        self.add(f"{label}: " + " + ".join(self.m(x) for x in xs) + f" = {self.m(total)}")
        return total

    def tax(self, taxable: float, regime: str = "new", label: str = "") -> int:
        """Slab by slab, rebate or marginal relief, cess; asserts the engine's total."""
        total, parts, _ = income_tax(taxable, regime)
        assert parts["surcharge"] == 0, "trace covers incomes below the surcharge threshold"
        pre = f"{label} " if label else ""
        slabs = slab_parts(taxable, regime)
        if not slabs:
            self.add(f"{pre}Taxable {self.m(taxable)} is within the nil slab: tax ₹0.")
            assert total == 0
            return 0
        for n_, (lo, hi, rate, t) in enumerate(slabs):
            src = "New-regime slabs (Finance Act 2025, unchanged for 2026-27): " if regime == "new" and n_ == 0 else ""
            self.add(f"{pre}{src}Slab {self.m(lo)}–{self.m(hi)}: {self.m(hi)} − {self.m(lo)} = {self.m(hi - lo)}; "
                     f"× {int(rate * 100)}% = {self.m(t)}")
        slab_total = sum(p[3] for p in slabs)
        if len(slabs) > 1:
            self.add(f"{pre}Slab tax: " + " + ".join(self.m(p[3]) for p in slabs) + f" = {self.m(slab_total)}")
        if regime == "new" and taxable <= 1200000:
            self.add(f"{pre}Taxable {self.m(taxable)} ≤ ₹12,00,000, so the s.156 rebate (₹12 lakh limit since the Finance Act 2025) cancels the {self.m(slab_total)}: tax ₹0.")
            base = 0.0
        elif regime == "new" and parts["rebate"]:
            excess = taxable - 1200000
            self.add(f"{pre}Above ₹12L: {self.m(taxable)} − ₹12,00,000 = {self.m(excess)}. Slab tax {self.m(slab_total)} "
                     f"is more than that, so marginal relief (Finance Act 2025) caps the tax at {self.m(excess)}.")
            base = excess
        elif regime == "old" and parts["rebate"]:
            base = slab_total - parts["rebate"]
            self.add(f"{pre}Taxable ≤ ₹5,00,000: rebate {self.m(parts['rebate'])}; {self.m(slab_total)} − "
                     f"{self.m(parts['rebate'])} = {self.m(base)}")
        else:
            base = slab_total
        if base:
            cess = base * 0.04
            self.add(f"{pre}Cess: {self.m(base)} × 4% = {self.m(cess)}; total {self.m(base)} + {self.m(cess)} = "
                     f"{self.m(base + cess)}")
        assert r(base * 1.04) == total, (taxable, regime, base, total)
        return total

    def times(self, label: str, x: float, k: float, kfmt: str | None = None) -> float:
        y = x * k
        self.add(f"{label}: {self.m(x)} × {kfmt or k} = {self.m(y)}")
        return y

    def div(self, label: str, x: float, k: float) -> float:
        y = x / k
        self.add(f"{label}: {self.m(x)} ÷ {k:g} = {self.m(y)}")
        return y

    def minus(self, label: str, x: float, y: float) -> float:
        z = x - y
        self.add(f"{label}: {self.m(x)} − {self.m(y)} = {self.m(z)}")
        return z

    def rounded(self, x: float, expect: int) -> int:
        assert r(x) == expect, (x, expect)
        if abs(x - expect) > 1e-9:
            self.add(f"Rounded to the rupee: {self.m(expect)}")
        return expect

    def gratuity(self, wages: float, years: int, expect: int, label: str = "Gratuity") -> int:
        """wages × 15 ÷ 26 × years, one operation per line, then the ₹20L cap."""
        x15 = wages * 15
        self.add(f"{label}: {self.m(wages)} × 15 = {self.m(x15)}")
        per_year = x15 / 26
        self.add(f"{label}: {self.m(x15)} ÷ 26 = {self.m(per_year)} per counted year")
        raw = per_year * years
        self.add(f"{label}: {self.m(per_year)} × {years} = {self.m(raw)}")
        amt = r(min(raw, 2000000))
        if raw > 2000000:     # the comparison is written out both ways: a model shown only "capped" misapplies the cap
            self.add(f"{label}: {self.m(raw)} > ₹20,00,000, so capped at ₹20,00,000")
        else:
            self.add(f"{label}: {self.m(raw)} ≤ ₹20,00,000, so the cap doesn't apply")
        assert amt == expect, (wages, years, amt, expect)
        return amt

    def service(self, y: int, m: int, d: int = 0, doj: date | None = None, lwd: date | None = None,
                min_years: int | None = None, rule: str = "", fixed_term: bool = False) -> int:
        """Service written out: the date walk (when dates are given), the eligibility comparison and the
        'part thereof in excess of six months' round-up. Returns the counted years; asserts the engine's own."""
        svc = _ymd(y, m, d)
        if doj and lwd:
            assert service_between(doj, lwd) == (y, m, d), (doj, lwd, y, m, d)
            end = lwd + timedelta(days=1)
            try:
                a1 = date(doj.year + y, doj.month, doj.day)
                k = a1.month - 1 + m
                a2 = date(a1.year + k // 12, k % 12 + 1, doj.day)
                walk = (end - a2).days == d
            except ValueError:
                walk = False
            self.add(f"Service runs from {_d(doj)} to the end of {_d(lwd)} (the last day counts), i.e. up to {_d(end)}")
            if walk:
                self.add(f"{_d(doj)} + {_ymd(y, 0)} = {_d(a1)}")
                if m:
                    self.add(f"{_d(a1)} + {_ymd(0, m)} = {_d(a2)}")
                self.add(f"{_d(a2)} to {_d(end)} = {d} day{'s' if d != 1 else ''}")
            self.add(f"Service: {svc}")
        if min_years is not None:
            ok = y >= min_years
            self.add(f"Eligibility{(' (' + rule + ')') if rule else ''}: {svc} "
                     + (f"≥ {min_years} year{'s' if min_years != 1 else ''}, so eligible" if ok
                        else f"< {min_years} year{'s' if min_years != 1 else ''}, so not eligible on a plain reading"))
            if not ok:
                return 0
        n = service_years(y, m, d, fixed_term)
        part = _ymd(0, m, d)
        if m or d:
            over = n > y
            if fixed_term:
                self.add(f"Part year (fixed-term, Rule 33): {part} is {'6 months or more' if over else 'under 6 months'}, so "
                         + (f"round up: {y} + 1 = {n} counted years" if over else f"drop it: {n} counted years"))
            else:
                self.add(f"Part year: {part} is {'more than' if over else 'not more than'} 6 months, so "
                         + (f"round up: {y} + 1 = {n} counted years" if over else f"drop it: {n} counted years"))
        else:
            self.add(f"Counted years: {n} (no part year)")
        return n

    def payable(self, x: float, expect: int, label: str = "") -> int:
        """s.516: the final amount payable or refunded, rounded to the nearest ₹10 (5 and above rounds up)."""
        y = round10(x)
        if y != r(x):
            self.add(f"{label}Rounded to the nearest ten rupees (s.516): {self.m(x)} → {self.m(y)}")
        assert y == expect, (x, y, expect)
        return y

    # --- dates: a small model can't know a weekday or count across months in one jump, so each step is written out.
    def weekday(self, d: date) -> int:
        """Weekday from the first of the month (a fact to learn: 12 per year) plus days mod 7."""
        first = d.replace(day=1)
        wd1 = first.weekday()
        if d.day == 1:
            self.add(f"{_dd(d)} is a {_WD[wd1]}")
            return wd1
        k = d.day - 1
        w, rem = divmod(k, 7)
        res = (wd1 + rem) % 7
        assert res == d.weekday()
        later = f"{_dd(first)} is a {_WD[wd1]}; {_dd(d)} is {k} day{'s' if k != 1 else ''} later"
        plus = f"{_WD[wd1]} + {rem} day{'s' if rem != 1 else ''} = {_WD[res]}"
        if not w:                                   # under a week: add the days directly
            self.add(f"{later}: {plus}")
        elif not rem:                               # whole weeks: same weekday
            self.add(f"{later}; {k} = {w} week{'s' if w != 1 else ''}, so also a {_WD[wd1]}")
        else:
            self.add(f"{later}; {k} = {w} week{'s' if w != 1 else ''} + {rem} day{'s' if rem != 1 else ''}; {plus}")
        return res

    def working_days_after(self, d: date, n: int, expect: date) -> date:
        """Count n working days (Mon–Fri) after d, naming each day, skipping weekends."""
        self.weekday(d)
        x, k, parts = d, 0, []
        while k < n:
            x += timedelta(days=1)
            if x.weekday() < 5:
                k += 1
                parts.append(f"{_WD[x.weekday()][:3]} {_dm(x)} = day {k}")
            else:
                parts.append(f"{_WD[x.weekday()][:3]} {_dm(x)} skipped")
        assert x == expect, (d, n, x, expect)
        self.add(f"{n} working days (Mon–Fri) after {_WD[d.weekday()][:3]} {_dm(d)}: " + ", ".join(parts)
                 + f", so due by {_dd(x)}")
        return x

    def add_days(self, d: date, n: int, expect: date) -> date:
        """d + n days: to the end of d's month, then into the following month(s)."""
        to_end = _days_in_month(d) - d.day
        if n <= to_end:
            x = d + timedelta(days=n)
            self.add(f"{_dd(d)} + {n} days: {d.day} + {n} = {x.day}, still in {_mon(d)} → {_dd(x)}")
        else:
            parts, left = [f"{_mon(d)} has {_days_in_month(d)} days: {_days_in_month(d)} − {d.day} = {to_end} days left "
                           f"in {_mon(d)}"], n - to_end     # the subtraction is shown: models guessed it off by one
            x = d.replace(day=_days_in_month(d))
            while True:
                nxt = x + timedelta(days=1)
                dimn = _days_in_month(nxt)
                if left <= dimn:
                    x = nxt.replace(day=left)
                    parts.append(f"{left} days into {_mon(nxt)} → {_dd(x)}")
                    break
                parts.append(f"all {dimn} days of {_mon(nxt)}")
                left -= dimn
                x = nxt.replace(day=dimn)
            self.add(f"{_dd(d)} + {n} days: " + "; ".join(parts))
        assert x == expect and (x - d).days == n, (d, n, x, expect)
        return x

    def days_between(self, a: date, b: date, label: str) -> int:
        """b − a in days, month by month."""
        n = (b - a).days
        assert n > 0
        if a.year == b.year and a.month == b.month:
            self.add(f"{label}: {_dd(a)} to {_dd(b)} = {b.day} − {a.day} = {n} days")
            return n
        parts = [f"{_days_in_month(a) - a.day} days left in {_mon(a)} ({_days_in_month(a)} − {a.day})"]
        terms = [_days_in_month(a) - a.day]
        x = (a.replace(day=_days_in_month(a)) + timedelta(days=1))
        while (x.year, x.month) != (b.year, b.month):
            parts.append(f"{_days_in_month(x)} in {_mon(x)}")
            terms.append(_days_in_month(x))
            x = x.replace(day=_days_in_month(x)) + timedelta(days=1)
        parts.append(f"{b.day} in {_mon(b)}")
        terms.append(b.day)
        assert sum(terms) == n, (a, b, terms, n)
        self.add(f"{label}: {_dd(a)} to {_dd(b)}: " + " + ".join(parts) + f" = {' + '.join(map(str, terms))} = {n} days")
        return n

    def months(self, label: str, ms: list) -> int:
        """Count months from a switch date by listing them: a small model miscounts spans like Apr–Sep."""
        self.add(f"{label}: {_span(ms)} = {_n_months(len(ms))} ({', '.join(ms)})")
        return len(ms)

    def pt(self, state: str, gross_m: float, gender: str, months: list, label: str = "") -> int:
        """Professional tax: the slab the monthly gross falls in, months grouped by rate, total. Asserts the engine."""
        pre = f"{label} " if label else ""
        s = normalize_state(state)
        expect = pt_annual(state, gross_m, gender, months)[0]
        if s in NO_PT_STATES:
            self.add(f"{pre}{state} has no professional tax: ₹0 for {_span(months)}")
            return 0
        if s == "tamil nadu":
            parts = []
            for name, hm in (("Apr–Sep", [m for m in months if m in FY_MONTHS[:6]]),
                             ("Oct–Mar", [m for m in months if m in FY_MONTHS[6:]])):
                if not hm:
                    continue
                worked = name if len(hm) == 6 else f"{name} half-year, worked {_span(hm)}"   # label = months counted
                g = self.times(f"{pre}Tamil Nadu {worked} gross", gross_m, len(hm), _n_months(len(hm)))
                amt = pt_tamil_nadu_halfyear(g)
                self.add(f"{pre}Tamil Nadu half-yearly PT on {self.m(g)} ({_tn_band(g)}): {self.m(amt)}")
                parts.append(amt)
            tot = self.sum_(f"{pre}Tamil Nadu PT", parts) if len(parts) > 1 else parts[0]
        else:
            self.add(f"{pre}{state} PT on {self.m(gross_m)} a month: {_pt_rule(s, gross_m, gender, months)}")
            groups = []
            for m in months:
                v = pt_month(state, gross_m, m, gender)
                if groups and groups[-1][2] == v and FY_MONTHS.index(m) == FY_MONTHS.index(groups[-1][1]) + 1:
                    groups[-1][1], groups[-1][3] = m, groups[-1][3] + 1
                else:
                    groups.append([m, m, v, 1])
            amts = []
            for first, last, v, k in groups:
                lab = f"{pre}{state} PT {first}" + (f"–{last}" if k > 1 else "")
                amts.append(self.times(lab, v, k, _n_months(k)) if v else 0)
                if not v:
                    self.add(f"{lab}: ₹0")
            tot = self.sum_(f"{pre}{state} PT for {_span(months)}", amts) if len(amts) > 1 else amts[0]
        assert r(tot) == expect, (state, gross_m, tot, expect)
        return expect

    def epf(self, basic: float, months: list, label: str = "") -> int:
        """Employee PF for the months worked: PF wage = lower of basic and the ceiling (₹15,000, ₹25,000 from
        17 Sep 2026, September split 16/30 + 14/30), × 12%. Asserts the engine."""
        pre = f"{label} " if label else ""
        expect = sum(epf_month(basic, m)["employee_pf"] for m in months)
        if basic >= 25000:   # above both ceilings: PF is the fixed ceiling amount every month
            self.add(f"{pre}Basic {self.m(basic)} is above both ceilings, so PF is 12% of the ceiling: ₹1,800 a month "
                     "to Aug (₹15,000), ₹2,360 for Sep (prorated), ₹3,000 a month from Oct (₹25,000, from 17 Sep 2026 "
                     "under S.O. 5109(E))")
            parts = []
            for ms, pm in (([m for m in months if FY_MONTHS.index(m) < 5], 1800), ([m for m in months if m == "Sep"], 2360),
                           ([m for m in months if FY_MONTHS.index(m) > 5], 3000)):
                if ms:
                    parts.append(self.times(f"{pre}PF {_span(ms)}", pm, len(ms), _n_months(len(ms))) if len(ms) > 1 else pm)
            tot = self.sum_(f"{pre}PF for the year", parts) if len(parts) > 1 else parts[0]
            assert r(tot) == expect, (basic, months, tot, expect)
            return expect
        blocks = [("old", [m for m in months if FY_MONTHS.index(m) < 5]), ("sep", [m for m in months if m == "Sep"]),
                  ("new", [m for m in months if FY_MONTHS.index(m) > 5])]
        parts = []
        for kind, ms in blocks:
            if not ms:
                continue
            if kind == "sep":
                parts.append(self.epf_sep(basic, pre))
                continue
            cap = 15000 if kind == "old" else 25000
            wage = min(basic, cap)
            src = " (from 17 Sep 2026, S.O. 5109(E))" if cap == 25000 else ""
            self.add(f"{pre}PF wage {_span(ms)}: lower of basic {self.m(basic)} and the {self.m(cap)} ceiling{src} = {self.m(wage)}")
            pm = self.rounded(self.times(f"{pre}PF a month {_span(ms)}", wage, 0.12, "12%"), r(0.12 * wage))
            parts.append(self.times(f"{pre}PF {_span(ms)}", pm, len(ms), _n_months(len(ms))) if len(ms) > 1 else pm)
        tot = self.sum_(f"{pre}PF for the year", parts) if len(parts) > 1 else parts[0]
        assert r(tot) == expect, (basic, months, tot, expect)
        return expect

    def epf_sep(self, basic: float, pre: str = "") -> int:
        """September 2026: 16 days at the ₹15,000 ceiling (share ₹8,000), 14 days at ₹25,000 (share ₹11,666.67)."""
        lows = []
        for days, cap, share, span in ((16, 15000, 8000, "1–16"), (14, 25000, 25000 * 14 / 30, "17–30")):
            w = basic * days / 30
            self.add(f"{pre}Sep {span} share of basic: {self.m(basic)} × {days} ÷ 30 = {self.m(w)}")
            lo = min(w, share)
            self.add(f"{pre}Sep {span} PF wage: lower of {self.m(w)} and the ceiling share {self.m(share)} "
                     f"({self.m(cap)} for {days} of 30 days) = {self.m(lo)}")
            lows.append(lo)
        wage = self.sum_(f"{pre}Sep PF wage", lows)
        return self.rounded(self.times(f"{pre}Sep PF", wage, 0.12, "12%"), epf_month(basic, "Sep")["employee_pf"])

def _ymd(y: int, m: int, d: int = 0) -> str:
    parts = ([f"{y} year{'s' if y != 1 else ''}"] if y else []) + ([f"{m} month{'s' if m != 1 else ''}"] if m else [])
    if d:
        parts.append(f"{d} day{'s' if d != 1 else ''}")
    return " ".join(parts) or "0 months"


_WD = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _dd(x: date) -> str:
    return x.strftime("%d %b %Y")


def _dm(x: date) -> str:
    return x.strftime("%d %b")


def _mon(x: date) -> str:
    return x.strftime("%b")


def _days_in_month(x: date) -> int:
    return ((x.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)).day


def _d(x: date) -> str:
    return f"{x.day} {x.strftime('%b %Y')}"


def std_line(t: Trace, gross: float, regime: str = "new") -> float:
    src = ", ₹75,000 since the Finance Act 2024" if regime == "new" else ""
    return t.minus(f"Less standard deduction ({regime} regime{src})", gross, STD_DED[regime])


def _span(ms: list) -> str:
    return ms[0] if len(ms) == 1 else f"{ms[0]}–{ms[-1]}"


def _n_months(k: int) -> str:
    return f"{k} month{'s' if k != 1 else ''}"


def _tn_band(g: float) -> str:
    lo = 0
    for upper, _ in [(21000, 0), (30000, 180), (45000, 425), (60000, 930), (75000, 1025)]:
        if g <= upper:
            return f"half-yearly gross up to ₹{upper:,}" if lo == 0 else f"half-yearly gross over ₹{lo:,} up to ₹{upper:,}"
        lo = upper
    return "half-yearly gross above ₹75,000"


def _pt_rule(s: str, g: float, gender: str, months: list) -> str:
    """The slab rule that applies, in words (amounts come from pt_month, which the caller asserts)."""
    if s == "maharashtra":
        if gender == "female":
            return "women up to ₹25,000 a month are exempt" if g <= 25000 else "above ₹25,000 (women): ₹200 a month, ₹300 in Feb"
        return ("up to ₹7,500: nil" if g <= 7500 else "over ₹7,500 up to ₹10,000: ₹175 a month" if g <= 10000
                else "above ₹10,000: ₹200 a month, ₹300 in Feb")
    if s == "karnataka":
        return "below ₹25,000: nil" if g < 25000 else "₹25,000 and above: ₹200 a month, ₹300 in Feb"
    if s in ("telangana", "andhra pradesh"):
        return "up to ₹15,000: nil" if g <= 15000 else "over ₹15,000 up to ₹20,000: ₹150 a month" if g <= 20000 else "above ₹20,000: ₹200 a month"
    if s == "gujarat":
        return "up to ₹12,000: nil" if g <= 12000 else "above ₹12,000: ₹200 a month"
    if s == "west bengal":
        old = ("up to ₹10,000: nil" if g <= 10000 else "over ₹10,000 up to ₹15,000: ₹110" if g <= 15000 else "over ₹15,000 up to ₹25,000: ₹130"
               if g <= 25000 else "over ₹25,000 up to ₹40,000: ₹150" if g <= 40000 else "above ₹40,000: ₹200")
        new = ("up to ₹20,000: nil" if g <= 20000 else "over ₹20,000 up to ₹30,000: ₹100" if g <= 30000 else "over ₹30,000 up to ₹50,000: ₹140"
               if g <= 50000 else "over ₹50,000 up to ₹1,00,000: ₹170" if g <= 100000 else "above ₹1,00,000: ₹208")
        has_old = any(FY_MONTHS.index(m) < 6 for m in months)
        has_new = any(FY_MONTHS.index(m) >= 6 for m in months)
        return "; ".join(([f"Apr–Sep slabs, {old}"] if has_old else []) + ([f"revised slabs from 1 Oct 2026, {new}"] if has_new else []))
    return ""
