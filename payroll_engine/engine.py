"""
Reference rules engine for an Indian salaried employee's pay, TDS and rights copilot.
Scope: Tax Year 2026-27 (1 Apr 2026 - 31 Mar 2027) under the Income-tax Act 2025,
EPF/EPS under the Code on Social Security 2020 (wage ceiling Rs 25,000 from 17 Sep 2026),
Labour Codes in force from 21 Nov 2025.

Every function returns (value, steps) where steps is a list of human-readable working lines,
so the same engine produces both the label and the explanation.
All rules carry a source tag; see RULE_SOURCES. Anything marked ASSUMPTION/CONVENTION
must surface as a flag in the model's answer, never silently applied.
"""
from __future__ import annotations
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from math import floor

RULE_SOURCES = {
    "rounding_516": "https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf",   # s.516: nearest ₹10, 5 and above rounds up; applied to the final amount payable or refund
    "notice_not_wage_deduction": "https://www.meglc.gov.in/labour_codes/THE%20CODE%20ON%20WAGES,%202019.pdf",   # Code on Wages s.18(1)-(2): closed list, no item for notice shortfall; remedy is a contract claim (Contract Act s.74)
    "new_slabs": "https://wm.incometaxindia.gov.in/w/tax-rates-and-computation",
    "old_slabs": "https://wm.incometaxindia.gov.in/w/tax-rates-and-computation",
    "std_deduction": "https://wm.incometaxindia.gov.in/w/section-19-206",
    "rebate_156": "https://www.taxmann.com/post/blog/rebate-under-section-87a-section-156",
    "surcharge": "https://wm.incometaxindia.gov.in/w/tax-rates-and-computation",
    "hra_cities": "https://www.taxmann.com/post/blog/income-tax-rules-2026-salary-hra-perquisites",
    "tds_392": "https://www.itact2025.org/tds-tcs/s392-salary-tds/",
    "epf_rates": "https://pmvbry.epfindia.gov.in/wp-content/themes/epfo-child/assets/pdfs/ContributionRate.pdf",
    "epf_ceiling_25k": "https://kexcon.in/images/2026/epf.pdf",
    "wages_50pct": "https://www.labour.gov.in/static/uploads/2026/11/da640b1558a315e81e22ce5ac12f463f.pdf",
    "gratuity": "https://www.incometaxindia.gov.in/income-from-salary",
    "gratuity_fte": "https://labour.tn.gov.in/pdf/codes/central_social_security.pdf",   # Social Security (Central) Rules 2026, G.S.R. 344(E), rule 33(1)(a): ≥1 year, then a part year of 6 months or more rounds up
    "bonus": "https://quicko.com/learn/statutory-bonus-who-gets-it-how-much",
    "deduction_cap": "https://www.taxmann.com/post/blog/deductions-from-wages-code-on-wages-50-percent-limit",
    "epf_tds": "https://www.incometaxindia.gov.in/documents/20117/42998/Tax-Deduction-at-Source-TDS_2026-03-19_04-48-24_a787f2_en.pdf/64a334e1-711d-d69e-dce8-d67b1756907f",
    "pt_mh": "https://www.mahagst.gov.in/public/uploads/Rate_Schedules_under_the_Maharashtra_Profession_Tax_Act_1975_Schedule_I_Latest.pdf",
    "pt_ka": "https://www.simpliance.in/India/LEI/professional_tax/state-wise-details/karnataka",
    "pt_wb": "https://mercans.com/resources/statutory-alerts/india-west-bengal-professional-tax-revised-rates-1-october-2026/",
    "pt_tn": "https://chennaicorporation.gov.in/gcc/pdf/PT_Press_Release.pdf",
    "pt_tg_ap": "https://calcguru.in/wp-content/uploads/2026/08/Telangana-Professional-Tax-Slab-FY-2026-27.pdf",
    "pt_gj": "https://commercialtax.gujarat.gov.in/vatwebsite/download/schedule/Rate_of_Profession_Tax.pdf",   # up to ₹12,000 nil, above ₹200 (from 1 Apr 2022)
    "pt_none": "https://www.zfour.in/blog/post/professional-tax-slab-state-wise-2026-27",
    "esop": "https://wmstatic-prd.incometaxindia.gov.in/documents/20117/42998/Taxation-of-Employee-Stock-Option-Plan-ESOP_2026-05-19_12-46-31_991211_en.pdf/96391c33-3a4d-f98f-cfc3-02ab71b58261?version=2.0&t=1780051139185&download=true",
    "clawback": "https://www.hirin.ai/blog/joining-bonus/",
    "retrench_exempt": "https://wm.incometaxindia.gov.in/w/section-19-206",
    "retrenchment": "https://www.indiacode.nic.in/indiacode/bitstream/123456789/22040/1/A2020-35.pdf",   # IR Code s.70 (1 month / 15 days per year, ≥1 year), s.77–79 (Chapter X: 300+ workers in factories, mines, plantations: 3 months + permission), s.83 (Re-Skilling Fund credited to the worker)
    "gratuity_forfeiture_53_6": "https://www.advocatekhoj.com/library/bareacts/codeonsocialsecurity/53.php",
    "gratuity_continuous_service_54": "https://www.advocatekhoj.com/library/bareacts/codeonsocialsecurity/54.php",
    "rebate_156_2": "https://www.incometaxindia.gov.in/w/section-156-88",
    "form122": "https://www.incometaxindia.gov.in/documents/d/guest/form-122-faqs",
    "wages_on_exit_2_days": "https://www.labour.gov.in/static/uploads/2026/11/da640b1558a315e81e22ce5ac12f463f.pdf",
    "gratuity_30_days": "https://www.labour.gov.in/static/uploads/2026/11/da640b1558a315e81e22ce5ac12f463f.pdf",
    "bonus_8_months": "https://quicko.com/learn/statutory-bonus-who-gets-it-how-much",
}

def r(x: float) -> int:
    """Round half up to the nearest rupee."""
    return int(floor(x + 0.5))

def inr(x: float) -> str:
    x = r(x)
    s = str(abs(x))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:]); head = head[:-2]
        if head: parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("-" if x < 0 else "") + "₹" + s

# ---------------------------------------------------------------- income tax
NEW_SLABS = [(400000, 0.0), (800000, 0.05), (1200000, 0.10), (1600000, 0.15),
             (2000000, 0.20), (2400000, 0.25), (float("inf"), 0.30)]
OLD_SLABS = [(250000, 0.0), (500000, 0.05), (1000000, 0.20), (float("inf"), 0.30)]  # age < 60

def slab_tax(income: float, slabs) -> tuple[float, list[str]]:
    tax, prev, steps = 0.0, 0.0, []
    for upper, rate in slabs:
        if income <= prev: break
        chunk = min(income, upper) - prev
        if chunk > 0 and rate > 0:
            tax += chunk * rate
            steps.append(f"{inr(prev)}–{inr(min(income, upper))} @ {int(rate*100)}% = {inr(chunk*rate)}")
        prev = upper
    return tax, steps

def slab_parts(income: float, regime: str = "new") -> list[tuple[float, float, float, float]]:
    """(lower, upper, rate, tax) for each taxed slab: the structured form of slab_tax's steps."""
    slabs = NEW_SLABS if regime == "new" else OLD_SLABS
    parts, prev = [], 0.0
    for upper, rate in slabs:
        if income <= prev: break
        hi = min(income, upper)
        if rate > 0:
            parts.append((prev, hi, rate, (hi - prev) * rate))
        prev = upper
    return parts

def surcharge(income: float, tax: float, regime: str, slabs) -> tuple[float, list[str]]:
    bands = [(5000000, 0.0), (10000000, 0.10), (20000000, 0.15), (50000000, 0.25), (float("inf"), 0.37)]
    if regime == "new":
        bands[-1] = (float("inf"), 0.25)
    rate, thr = 0.0, 0
    lower = 0
    for upper, rt in bands:
        if income > lower:
            rate, thr = rt, lower
        lower = upper
    if rate == 0: return 0.0, []
    sc = tax * rate
    # marginal relief: tax+sc may not exceed tax at threshold (+its surcharge) + income above threshold
    t_thr, _ = slab_tax(thr, slabs)
    prev_rate = {5000000: 0.0, 10000000: 0.10, 20000000: 0.15, 50000000: 0.25}.get(thr, 0.0)
    cap = t_thr * (1 + prev_rate) + (income - thr)
    steps = [f"Surcharge {int(rate*100)}% on {inr(tax)} = {inr(sc)}"]
    if tax + sc > cap:
        relief = tax + sc - cap
        sc -= relief
        steps.append(f"Marginal relief on surcharge {inr(relief)} → surcharge {inr(sc)}")
    return sc, steps

def income_tax(taxable: float, regime: str = "new") -> tuple[int, dict, list[str]]:
    """Tax on normal-rate income for a resident individual below 60."""
    slabs = NEW_SLABS if regime == "new" else OLD_SLABS
    tax, steps = slab_tax(taxable, slabs)
    steps = [f"Taxable income {inr(taxable)} ({regime} regime)"] + steps + [f"Slab tax = {inr(tax)}"]
    rebate = 0.0
    if regime == "new":
        if taxable <= 1200000:
            rebate = min(tax, 60000)
        else:
            rebate = max(0.0, tax - (taxable - 1200000))   # s.156 marginal relief
            if rebate: steps.append(f"Marginal relief u/s 156: tax {inr(tax)} capped at income above ₹12,00,000 ({inr(taxable-1200000)})")
    else:
        if taxable <= 500000:
            rebate = min(tax, 12500)
    if rebate:
        steps.append(f"Rebate u/s 156 = {inr(rebate)}")
    tax_after = tax - rebate
    sc, sc_steps = surcharge(taxable, tax_after, regime, slabs)
    steps += sc_steps
    cess = (tax_after + sc) * 0.04
    total = tax_after + sc + cess
    steps.append(f"Cess 4% = {inr(cess)}; total tax = {inr(total)}")
    return r(total), {"slab_tax": r(tax), "rebate": r(rebate), "surcharge": r(sc), "cess": r(cess)}, steps

STD_DED = {"new": 75000, "old": 50000}

# ---------------------------------------------------------------- HRA (old regime only)
HRA_50_CITIES = {"mumbai", "kolkata", "delhi", "chennai", "hyderabad", "pune", "ahmedabad", "bengaluru", "bangalore", "new delhi"}

def hra_exemption(basic_da_annual: float, hra_annual: float, rent_annual: float, rent_city: str):
    pct = 0.5 if rent_city.lower() in HRA_50_CITIES else 0.4
    a = hra_annual
    b = max(0.0, rent_annual - 0.10 * basic_da_annual)
    c = pct * basic_da_annual
    ex = min(a, b, c)
    steps = [f"HRA received {inr(a)}",
             f"Rent − 10% of salary = {inr(rent_annual)} − {inr(0.1*basic_da_annual)} = {inr(b)}",
             f"{int(pct*100)}% of salary ({rent_city}) = {inr(c)}",
             f"Exempt HRA = least = {inr(ex)}"]
    return r(ex), steps

# ---------------------------------------------------------------- professional tax
NO_PT_STATES = {"delhi", "haryana", "uttar pradesh", "rajasthan", "odisha", "uttarakhand", "himachal pradesh",
                "jammu and kashmir", "arunachal pradesh"}
FY_MONTHS = ["Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar"]

STATE_ALIASES = {
    "mh": "maharashtra", "ka": "karnataka", "tg": "telangana", "ts": "telangana", "ap": "andhra pradesh",
    "tn": "tamil nadu", "wb": "west bengal", "gj": "gujarat", "dl": "delhi", "hr": "haryana",
    "up": "uttar pradesh", "rj": "rajasthan", "od": "odisha", "uk": "uttarakhand", "hp": "himachal pradesh",
    "jk": "jammu and kashmir", "j&k": "jammu and kashmir", "ar": "arunachal pradesh",
    "new delhi": "delhi", "nct of delhi": "delhi", "orissa": "odisha",
}

def normalize_state(state: str) -> str:
    s = state.strip().lower()
    return STATE_ALIASES.get(s, s)

def pt_month(state: str, monthly_gross: float, month: str, gender: str = "male") -> int:
    s = normalize_state(state)
    if s in NO_PT_STATES: return 0
    if s == "tamil nadu":
        raise ValueError("Tamil Nadu PT is half-yearly: use pt_annual")
    if s == "maharashtra":
        if gender == "female":
            return 0 if monthly_gross <= 25000 else (300 if month == "Feb" else 200)
        if monthly_gross <= 7500: return 0
        if monthly_gross <= 10000: return 175
        return 300 if month == "Feb" else 200
    if s == "karnataka":
        return 0 if monthly_gross < 25000 else (300 if month == "Feb" else 200)
    if s in ("telangana", "andhra pradesh"):
        return 0 if monthly_gross <= 15000 else (150 if monthly_gross <= 20000 else 200)
    if s == "gujarat":   # from 1 Apr 2022: up to ₹12,000 nil, above ₹200
        return 0 if monthly_gross <= 12000 else 200
    if s == "west bengal":
        new = month in ("Oct", "Nov", "Dec", "Jan", "Feb", "Mar")  # revised slabs w.e.f. 1 Oct 2026
        g = monthly_gross
        if new:
            return 0 if g <= 20000 else 100 if g <= 30000 else 140 if g <= 50000 else 170 if g <= 100000 else 208
        return 0 if g <= 10000 else 110 if g <= 15000 else 130 if g <= 25000 else 150 if g <= 40000 else 200
    raise ValueError(f"PT table for {state} not modelled: flag MISSING_PT_TABLE")

def pt_tamil_nadu_halfyear(halfyear_gross: float) -> int:
    g = halfyear_gross
    for upper, amt in [(21000, 0), (30000, 180), (45000, 425), (60000, 930), (75000, 1025)]:
        if g <= upper: return amt
    return 1250

def pt_annual(state: str, monthly_gross: float, gender="male", months=FY_MONTHS):
    if normalize_state(state) == "tamil nadu":
        h1 = [m for m in months if m in FY_MONTHS[:6]]
        h2 = [m for m in months if m in FY_MONTHS[6:]]
        halves = [(name, hm) for name, hm in (("Apr–Sep", h1), ("Oct–Mar", h2)) if hm]
        parts = [(name, monthly_gross * len(hm), pt_tamil_nadu_halfyear(monthly_gross * len(hm))) for name, hm in halves]
        tot = sum(p[2] for p in parts)
        return tot, ["Tamil Nadu (Chennai) half-yearly PT: " + "; ".join(f"{n} gross {inr(g)} → {inr(a)}" for n, g, a in parts)
                     + f" → {inr(tot)} for the year"]
    vals = [pt_month(state, monthly_gross, m, gender) for m in months]
    return sum(vals), [f"{state} PT: " + ", ".join(f"{m} {v}" for m, v in zip(months, vals)) + f" → {inr(sum(vals))}"]

# ---------------------------------------------------------------- EPF / EPS
CEILING_OLD, CEILING_NEW = 15000, 25000   # new ceiling from 17 Sep 2026 (S.O. 5109(E))

def epf_month(pf_wage: float, month: str, basis: str = "ceiling"):
    """basis='ceiling' → contributions on min(wage, ceiling); 'full' → on full wage (employer EPS still capped)."""
    ceiling = CEILING_NEW if month in ("Oct", "Nov", "Dec", "Jan", "Feb", "Mar") else CEILING_OLD
    if month == "Sep":
        # proration for September 2026: 16 days old ceiling, 14 days new ceiling
        w1, w2 = pf_wage * 16 / 30, pf_wage * 14 / 30
        c1, c2 = CEILING_OLD * 16 / 30, CEILING_NEW * 14 / 30
        eps_w = min(w1, c1) + min(w2, c2)
        base = pf_wage if basis == "full" else eps_w
    else:
        eps_w = min(pf_wage, ceiling)
        base = pf_wage if basis == "full" else eps_w
    ee = 0.12 * base
    eps_r = r(0.0833 * eps_w)
    return {"employee_pf": r(ee), "employer_eps": eps_r, "employer_epf": r(0.12 * base) - eps_r,
            "employer_total": r(0.12 * base), "edli": r(0.005 * eps_w),
            "admin": r(0.005 * base), "ceiling": ceiling}

# ---------------------------------------------------------------- Labour Code wages (50% rule)
def code_wages(basic_da: float, retaining: float, excluded_allowances: float):
    """Statutory wages under s.2(y) Code on Wages: if exclusions > 50% of total remuneration, add back excess."""
    d = code_wages_detail(basic_da, retaining, excluded_allowances)
    steps = [f"Total remuneration {inr(d['total'])}; exclusions {inr(excluded_allowances)}; 50% limit {inr(d['limit'])}",
             f"Add-back {inr(d['add_back'])} → statutory wages {inr(d['wages'])}"]
    return d["wages"], steps

def code_wages_detail(basic_da: float, retaining: float, excluded_allowances: float) -> dict:
    total = basic_da + retaining + excluded_allowances
    limit = 0.5 * total
    add = max(0.0, excluded_allowances - limit)
    return {"total": r(total), "exclusions": r(excluded_allowances), "limit": r(limit), "add_back": r(add),
            "wages": r(basic_da + retaining + add)}

def round10(x: float) -> int:
    """s.516 Income-tax Act 2025: nearest ₹10, a last digit of 5 or more rounds up (applied to the final amount
    payable or refunded)."""
    sign = -1 if x < 0 else 1
    return sign * int(abs(r(x)) // 10 * 10 + (10 if abs(r(x)) % 10 >= 5 else 0))

# ---------------------------------------------------------------- gratuity
def service_years(completed_years: int, extra_months: int, extra_days: int = 0, fixed_term: bool = False) -> int:
    """Permanent staff, s.53(2): 'part thereof in excess of six months': 6 months and 1 day counts, exactly 6 months
    doesn't. Fixed-term, rule 33(1)(a) of the 2026 Central Rules: after at least 1 year, a later period of 'six months
    and more' rounds up to a year."""
    if fixed_term:
        return completed_years + (1 if completed_years >= 1 and extra_months >= 6 else 0)
    return completed_years + (1 if extra_months > 6 or (extra_months == 6 and extra_days > 0) else 0)

def service_between(doj: date, lwd: date) -> tuple[int, int, int]:
    """Completed (years, months, days) of service, counting the last working day."""
    end = lwd + timedelta(days=1)
    y, m, d = end.year - doj.year, end.month - doj.month, end.day - doj.day
    if d < 0:
        m -= 1
        prev_month_end = date(end.year, end.month, 1) - timedelta(days=1)
        d += prev_month_end.day
    if m < 0:
        y -= 1
        m += 12
    return y, m, d

GRATUITY_CAP = 2000000

def gratuity_detail(last_wages: float, years: int, months: int, fixed_term=False, days: int = 0) -> dict:
    total_months = years * 12 + months
    eligible = total_months >= (12 if fixed_term else 60)
    n = service_years(years, months, days, fixed_term)
    raw = last_wages * 15 / 26 * n if eligible else 0.0
    return {"eligible": eligible, "counted_years": n, "raw": r(raw), "amount": r(min(raw, GRATUITY_CAP)),
            "capped": raw > GRATUITY_CAP}

def gratuity(last_wages: float, years: int, months: int, fixed_term=False):
    d = gratuity_detail(last_wages, years, months, fixed_term)
    n = d["counted_years"]
    steps = [f"Service {years}y {months}m → counted {n} years" + ("" if months <= 6 else " (part > 6 months rounded up)"),
             f"Eligible: {'yes' if d['eligible'] else 'no'} ({'fixed-term: 1 year' if fixed_term else '5 years continuous service'})"]
    if d["eligible"]:
        steps.append(f"{inr(last_wages)} × 15/26 × {n} = {inr(d['raw'])}" + (" → capped at ₹20,00,000" if d["capped"] else ""))
    return d["amount"], steps

def gratuity_flags(years: int, months: int, fixed_term=False, week_days: int | None = None) -> list[str]:
    """Flag codes for the 5-year boundary (docs/legal-check.md Q3). The value stays 0 below 5 years:
    'not eligible by default'. s.54 deems a year continuous at 240 days worked (190 in a <6-day week);
    High Courts have applied it at 4y 9m+, nothing tested below that, no ruling yet under the Code."""
    if fixed_term or years != 4 or months <= 6:
        return []
    if months >= 9:
        return ["GRATUITY_240_DAY_LIKELY"]
    if week_days is None:
        return ["GRATUITY_190_DAY_ASK_WEEK"]          # ask-don't-guess: 5- or 6-day week?
    if week_days <= 5 or months == 8:                   # 5-day: ~4y 6.5m; 6-day: ~4y 8m, counting paid weekly offs
        return ["GRATUITY_190_DAY_ARGUABLE"]
    return []

def gratuity_ctc_component(basic_annual: float):
    return r(basic_annual * 15 / 26 / 12)   # = 4.8077% of basic

# ---------------------------------------------------------------- bonus
def statutory_bonus(monthly_wage: float, months_worked: int, rate=0.0833, min_wage_monthly=0.0):
    if monthly_wage > 21000: return 0, ["Not eligible: wages above ₹21,000/month"]
    if months_worked * 30 < 30: return 0, ["Not eligible: worked under 30 days"]
    calc = min(monthly_wage, max(7000, min_wage_monthly))
    amt = calc * months_worked * rate
    return r(max(amt, 100)), [f"Bonus wage {inr(calc)}/month × {months_worked} × {rate*100:.2f}% = {inr(amt)}"]

# ---------------------------------------------------------------- misc
def clawback(bonus_paid: float, period_months: int, months_served: int):
    remaining = max(0, period_months - months_served)
    amt = bonus_paid * remaining / period_months
    return r(amt), [f"{inr(bonus_paid)} × {remaining}/{period_months} = {inr(amt)}"]

def deduction_cap_detail(wages_earned: float, statutory_deductions: float, proposed_recovery: float) -> dict:
    """Code on Wages s.18(3): total deductions ≤ 50% of wages per wage period."""
    # round the cap to the rupee first so every displayed figure adds up exactly
    cap = r(0.5 * wages_earned)
    room = max(0, cap - r(statutory_deductions))
    allowed = min(r(proposed_recovery), room)
    return {"cap": cap, "room": room, "allowed": allowed, "carry": r(proposed_recovery) - allowed,
            "net_pay": r(wages_earned) - r(statutory_deductions) - allowed}

def deduction_cap(wages_earned: float, statutory_deductions: float, proposed_recovery: float):
    d = deduction_cap_detail(wages_earned, statutory_deductions, proposed_recovery)
    return d["allowed"], d["carry"], [
        f"50% cap = {inr(d['cap'])}; already deducted {inr(statutory_deductions)}; room {inr(d['room'])}",
        f"Recovery allowed this month {inr(d['allowed'])}; carry forward {inr(d['carry'])}"]

def epf_withdrawal_tds(amount: float, years_service: float, pan=True):
    if years_service >= 5 or amount < 50000:
        return 0, ["No TDS: 5+ years continuous service or amount below ₹50,000"]
    rate = 0.10 if pan else 0.20
    return r(amount * rate), [f"TDS {int(rate*100)}% × {inr(amount)} = {inr(amount*rate)}"]

def esop_perquisite(fmv: float, price: float, n: int):
    return r((fmv - price) * n), [f"({inr(fmv)} − {inr(price)}) × {n} = {inr((fmv-price)*n)}"]

# ---------------------------------------------------------------- salary-level calculators
@dataclass
class Salary:
    basic_m: float
    hra_m: float = 0
    special_m: float = 0
    other_taxable_m: float = 0
    state: str = "Karnataka"
    gender: str = "male"
    pf_basis: str = "ceiling"     # ceiling | full | none
    employer_nps_m: float = 0
    regime: str = "new"
    # old-regime inputs
    rent_m: float = 0
    rent_city: str = "Bengaluru"
    sec80c: float = 0
    sec80d: float = 0
    annual_bonus: float = 0
    months: list = field(default_factory=lambda: list(FY_MONTHS))

# Upper bound on the 80D-equivalent for an under-60 taxpayer: ₹25,000 self/family + ₹50,000 senior parents.
# Input guard only (the engine does not split self vs parents); primary source under the 2025 Act is an open item.
SEC80D_MAX_UNDER_60 = 75000

def annual_tax_from_salary(s: Salary, regime: str | None = None, verbose=True):
    regime = regime or s.regime
    if s.sec80d > SEC80D_MAX_UNDER_60:
        raise ValueError(f"sec80d {s.sec80d} exceeds the under-60 maximum of {SEC80D_MAX_UNDER_60}")
    m = len(s.months)
    gross_m = s.basic_m + s.hra_m + s.special_m + s.other_taxable_m
    gross = gross_m * m + s.annual_bonus
    steps = [f"Gross salary {inr(gross_m)}/month × {m} + bonus {inr(s.annual_bonus)} = {inr(gross)}"]
    pt, pt_steps = pt_annual(s.state, gross_m, s.gender, s.months)
    taxable = gross
    if regime == "old":
        ex, hsteps = hra_exemption(s.basic_m * m, s.hra_m * m, s.rent_m * m, s.rent_city) if s.rent_m else (0, ["No rent paid → no HRA exemption"])
        steps += hsteps
        taxable -= ex
        taxable -= STD_DED["old"]; steps.append("Standard deduction ₹50,000")
        taxable -= pt; steps += pt_steps + [f"PT deduction {inr(pt)}"]
        epf_ee = sum(epf_month(s.basic_m, mm, s.pf_basis)["employee_pf"] for mm in s.months) if s.pf_basis != "none" else 0
        c80 = min(150000, s.sec80c + epf_ee)
        steps.append(f"80C-equivalent (s.123): EPF {inr(epf_ee)} + other {inr(s.sec80c)} → capped {inr(c80)}")
        taxable -= c80
        taxable -= s.sec80d
        if s.sec80d: steps.append(f"80D-equivalent {inr(s.sec80d)}")
        nps_pct = 0.10
    else:
        taxable -= STD_DED["new"]; steps.append("Standard deduction ₹75,000 (no HRA, no PT, no 80C in new regime)")
        nps_pct = 0.14   # CONVENTION: 14%/10% caps carried from prior-year law, unverified (flag NPS_CAP_UNVERIFIED)
    if s.employer_nps_m:
        nps_cap = nps_pct * s.basic_m * m
        gross_nps = s.employer_nps_m * m
        nps = min(gross_nps, nps_cap)
        # gross above excludes employer NPS, so only the excess over the cap becomes taxable
        taxable += gross_nps - nps
        steps.append(f"Employer NPS {inr(gross_nps)} added to salary and deducted up to {int(nps_pct*100)}% of basic ({inr(nps)})")
    taxable = max(0, taxable)
    tax, parts, tsteps = income_tax(taxable, regime)
    return tax, r(taxable), steps + tsteps, pt

def ctc_to_inhand(s: Salary, gratuity_in_ctc=True, insurance_annual=0):
    """Returns monthly in-hand (average) after employee PF, PT and TDS spread evenly."""
    m = len(s.months)
    epf = [epf_month(s.basic_m, mm, s.pf_basis) if s.pf_basis != "none" else {"employee_pf": 0, "employer_total": 0} for mm in s.months]
    ee = sum(e["employee_pf"] for e in epf)
    er = sum(e["employer_total"] for e in epf)
    grat = gratuity_ctc_component(s.basic_m * 12) if gratuity_in_ctc else 0
    gross_m = s.basic_m + s.hra_m + s.special_m + s.other_taxable_m
    ctc = gross_m * m + s.annual_bonus + er + grat + insurance_annual + s.employer_nps_m * m
    tax, taxable, steps, pt = annual_tax_from_salary(s)
    inhand_year = gross_m * m + s.annual_bonus - ee - pt - tax
    # the monthly average excludes the bonus, so it must also exclude the tax the bonus causes
    tax_excl_bonus = annual_tax_from_salary(replace(s, annual_bonus=0))[0] if s.annual_bonus else tax
    return {"ctc": r(ctc), "gross": r(gross_m*m + s.annual_bonus), "employee_pf": ee, "employer_pf": er, "gratuity": grat,
            "pt": pt, "tax": tax, "taxable": taxable, "inhand_year": r(inhand_year),
            "inhand_month_avg_excl_bonus": r((gross_m*m - ee - pt - tax_excl_bonus)/m)}, steps

def monthly_tds(projected_annual_tax: float, tds_so_far: float, months_remaining: int):
    """s.392: employer spreads remaining liability over remaining months (common payroll practice)."""
    if months_remaining < 1:
        raise ValueError("no salary months remain: any shortfall is paid as self-assessment tax")
    amt = max(0.0, projected_annual_tax - tds_so_far) / months_remaining
    return r(amt), [f"({inr(projected_annual_tax)} − TDS so far {inr(tds_so_far)}) ÷ {months_remaining} = {inr(amt)}"]

# ---------------------------------------------------------------- two employers in one tax year
ADVANCE_TAX_THRESHOLD = 10000

SEC80C_CAP = 150000

def two_employer_tax(salaries: list[float], tds: list[float], regime: str = "new", other_income: float = 0.0,
                     sec80c: float = 0.0):
    """True combined tax for salary from several employers vs what each employer saw on its own.
    Salary-only: the standard deduction applies once a year, not once per employer. Old regime may
    take an 80C-equivalent (s.123) amount, capped at ₹1,50,000; the new regime ignores it."""
    total = sum(salaries)
    ded_80c = min(SEC80C_CAP, sec80c) if regime == "old" else 0.0
    taxable = max(0.0, total - STD_DED[regime] - ded_80c + other_income)
    tax, parts, tsteps = income_tax(taxable, regime)
    own = [income_tax(max(0.0, s - STD_DED[regime]), regime)[0] for s in salaries]
    tds_total = sum(tds)
    balance_exact = tax - tds_total
    balance = round10(balance_exact)   # s.516: the amount payable or refunded
    steps = [f"Salaries: " + " + ".join(inr(s) for s in salaries) + f" = {inr(total)}",
             f"Standard deduction {inr(STD_DED[regime])} applied once"
             + (f"; other income {inr(other_income)}" if other_income else "") + f" → taxable {inr(taxable)}"]
    steps += tsteps
    steps.append("Each employer alone: " + ", ".join(f"{inr(s)} salary → {inr(t)} tax" for s, t in zip(salaries, own)))
    steps.append(f"TDS credited {inr(tds_total)}; " + (f"balance due {inr(balance)}" if balance >= 0 else f"refund {inr(-balance)}"))
    if ded_80c:
        steps.insert(2, f"80C-equivalent (s.123) {inr(sec80c)} → allowed {inr(ded_80c)} (cap ₹1,50,000)")
    return {"combined_salary": r(total), "taxable": r(taxable), "tax": tax, "parts": parts, "ded_80c": r(ded_80c),
            "each_employer_own_tax": own, "tds_credited": r(tds_total), "balance": balance,
            "balance_exact": r(balance_exact),
            "advance_tax_flag": balance >= ADVANCE_TAX_THRESHOLD}, steps

def form122_monthly_tds(prev_salary: float, prev_tds: float, new_monthly: float, months_remaining: int, regime: str = "new"):
    """New employer's monthly TDS with and without a Form 122 (earlier 12B) declaration of previous salary."""
    new_salary = new_monthly * months_remaining
    projected = prev_salary + new_salary
    taxable = max(0.0, projected - STD_DED[regime])
    tax, _, tsteps = income_tax(taxable, regime)
    declared, dsteps = monthly_tds(tax, prev_tds, months_remaining)
    tax_alone = income_tax(max(0.0, new_salary - STD_DED[regime]), regime)[0]
    undeclared = r(tax_alone / months_remaining)
    steps = [f"Projected salary {inr(prev_salary)} (previous) + {inr(new_monthly)} × {months_remaining} = {inr(projected)}",
             f"Less standard deduction {inr(STD_DED[regime])} once → taxable {inr(taxable)}"] + tsteps + dsteps
    steps.append(f"Without Form 122 the new employer sees only {inr(new_salary)} → {inr(undeclared)}/month")
    undeclared_total = undeclared * months_remaining
    shortfall = max(0, round10(tax - r(prev_tds) - undeclared_total))   # s.516: payable at filing
    return {"projected_total_salary": r(projected), "taxable": r(taxable), "annual_tax": tax,
            "previous_tds": r(prev_tds), "monthly_tds_declared": declared,
            "monthly_tds_undeclared": undeclared, "undeclared_total": undeclared_total,
            "shortfall_if_undeclared": shortfall}, steps

# ---------------------------------------------------------------- exit: leave, notice, retrenchment, F&F
def leave_encashment(base_monthly: float, days: float, divisor: int = 30):
    """rate × days. Base and divisor come from company policy (inputs, never assumed)."""
    amt = base_monthly / divisor * days
    return r(amt), [f"Leave encashment {inr(base_monthly)} ÷ {divisor} × {days:g} days = {inr(amt)}"]

def notice_recovery(base_monthly: float, shortfall_days: float, divisor: int = 30):
    """Notice shortfall recovery per contract: base × days ÷ divisor."""
    amt = base_monthly * shortfall_days / divisor
    return r(amt), [f"Notice shortfall {shortfall_days:g} days × {inr(base_monthly)} ÷ {divisor} = {inr(amt)}"]

RETRENCH_EXEMPT_CAP = 500000
RETRENCH_PERMISSION_WORKERS = 300

CHAPTER_X_ESTABLISHMENTS = {"factory", "mine", "plantation"}

def retrenchment(avg_pay_monthly: float, years: int, months: int, workers: int, establishment: str | None = None):
    """IR Code s.70 (a worker with at least 1 year's continuous service): one month's notice or wages in lieu, and
    15 days' average pay per completed year or part over 6 months, quoted on both divisor conventions. Chapter X
    (s.77-79) applies only to factories, mines and plantations with 300+ workers: 3 months' notice and prior
    government permission. s.83: 15 days' last-drawn wages credited to the worker via the Re-Skilling Fund within
    45 days, on top of compensation. `establishment` None means the user didn't say."""
    n = service_years(years, months)
    c26 = avg_pay_monthly * 15 / 26 * n
    c30 = avg_pay_monthly * 15 / 30 * n
    reskill26 = avg_pay_monthly * 15 / 26
    reskill30 = avg_pay_monthly * 15 / 30
    big = workers >= RETRENCH_PERMISSION_WORKERS
    chapter_x = big and establishment in CHAPTER_X_ESTABLISHMENTS
    unknown = big and establishment is None
    notice_months = 3 if chapter_x else 1
    steps = [f"Service {years}y {months}m → counted {n} years",
             f"Compensation (÷26): {inr(avg_pay_monthly)} × 15/26 × {n} = {inr(c26)}",
             f"Compensation (÷30): {inr(avg_pay_monthly)} × 15/30 × {n} = {inr(c30)}",
             f"Notice: {notice_months} month(s) or pay in lieu = {inr(avg_pay_monthly * notice_months)}",
             f"Re-Skilling Fund: 15 days' wages credited to the worker = {inr(reskill26)} (÷26) or {inr(reskill30)} (÷30)",
             f"Tax-exempt up to the statutory amount, capped at {inr(RETRENCH_EXEMPT_CAP)}"]
    return {"counted_years": n, "compensation_15_26": r(c26), "compensation_15_30": r(c30),
            "notice_months": notice_months, "notice_pay": r(avg_pay_monthly * notice_months),
            "notice_pay_chapter_x": r(avg_pay_monthly * 3),
            "reskilling_15_26": r(reskill26), "reskilling_15_30": r(reskill30),
            "exempt_15_26": r(min(c26, RETRENCH_EXEMPT_CAP)),
            "chapter_x": chapter_x, "chapter_x_unknown": unknown,
            "permission_needed": chapter_x}, steps

def fnf_statement(gratuity_amt: float, leave_amt: float, notice_recovery_amt: float):
    """Gratuity is shown separately: s.53(6) allows forfeiture only for damage or misconduct, so
    netting notice recovery against it is contestable (docs/legal-check.md Q2)."""
    net_all = gratuity_amt + leave_amt - notice_recovery_amt
    net_ex = leave_amt - notice_recovery_amt
    steps = [f"Gratuity {inr(gratuity_amt)}: due separately within 30 days",
             f"Leave encashment {inr(leave_amt)} − notice recovery {inr(notice_recovery_amt)} = {inr(net_ex)}"
             + (" (HR's notice claim is larger; notice pay can't be deducted from wages, so the excess is a "
                "separate contract claim)" if net_ex < 0 else ""),
             f"If the employer nets everything: {inr(net_all)}"]
    return {"gratuity_payable_separately": r(gratuity_amt), "net_excluding_gratuity": r(net_ex),
            "net_of_three": r(net_all)}, steps

# ---------------------------------------------------------------- TDS patterns and common mistakes
def projected_tds_paid(monthly_salary: float, months_worked: int, regime: str = "new"):
    """TDS an employer actually deducts when it projects a full year at this salary (s.392 average
    method) and the employee then leaves after `months_worked` months. Over-deducts relative to the
    part-year salary, which is how switch-year refunds arise. CONVENTION: flag TDS_AVERAGE_METHOD."""
    annual = monthly_salary * 12
    tax = income_tax(max(0.0, annual - STD_DED[regime]), regime)[0]
    per_month = tax / 12
    paid = per_month * months_worked
    return r(paid), [f"Projected annual salary {inr(annual)} → tax {inr(tax)} → {inr(per_month)}/month × {months_worked} = {inr(paid)}"]

def bonus_tax_impact(annual_salary: float, bonus: float, regime: str = "new") -> dict:
    """Tax with and without a one-off bonus in the same year."""
    sd = STD_DED[regime]
    t0, p0, _ = income_tax(max(0.0, annual_salary - sd), regime)
    t1, p1, _ = income_tax(max(0.0, annual_salary + bonus - sd), regime)
    return {"taxable_without": r(max(0.0, annual_salary - sd)), "taxable_with": r(max(0.0, annual_salary + bonus - sd)),
            "tax_without": t0, "tax_with": t1, "extra_tax": t1 - t0, "parts_with": p1}

def mistake_std_ded_twice(salaries: list[float], tds: list[float], regime: str = "new") -> int:
    """Common wrong answer: standard deduction claimed once per employer. Returns the wrong balance."""
    taxable = max(0.0, sum(salaries) - STD_DED[regime] * len(salaries))
    return r(income_tax(taxable, regime)[0] - sum(tds))


# ---------------------------------------------------------------- F&F timelines
def fnf_due_dates(lwd: date) -> dict:
    """Code on Wages s.17(2): wages within 2 working days of exit (CONVENTION: Mon–Fri week, no holidays,
    flag WORKING_DAYS); gratuity within 30 days of becoming payable (on exit); statutory bonus within 8 months
    of the accounting year's end (30 Nov for an April–March year)."""
    d, n = lwd, 0
    while n < 2:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    fy_end_year = lwd.year if lwd.month <= 3 else lwd.year + 1
    return {"wages_due": d, "gratuity_due": lwd + timedelta(days=30), "bonus_due": date(fy_end_year, 11, 30),
            "bonus_due_previous_year": date(fy_end_year - 1, 11, 30)}
