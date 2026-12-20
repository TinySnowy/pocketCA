"""Ask-don't-guess families (CLAUDE.md scope 3): a fact that changes the number is missing.

The answer names the missing fact, shows how each possibility changes the number, and gives only
clearly conditional figures (every figure from the engine). Never an unconditional headline number.
"""
from __future__ import annotations

import random

from ..engine import (STD_DED, form122_monthly_tds, gratuity_detail, leave_encashment, projected_tds_paid,
                      two_employer_tax)
from ..prompts import MONTH_FULL, amount, compose, span, switch_date
from ..render import Answer
from ..trace import Trace, std_line
from . import Row
from .exit import _ymd
from .switch import _round_to, _sample_switch


def _position(a: Answer, bal: int) -> str:
    if bal > 0:
        return f"{a.money(bal)} to pay"
    if bal < 0:
        return f"a refund of {a.money(-bal)}"
    return "nothing to pay"


def switch_missing_regime(rng: random.Random) -> Row:
    """Two employers, TDS stated, regime not stated: give the new- and old-regime positions."""
    old_m, new_m, om, nm = _sample_switch(rng)
    old_sal, new_sal = om * len(old_m), nm * len(new_m)
    tds = [projected_tds_paid(om, len(old_m))[0], two_employer_tax([new_sal], [0])[0]["tax"]]
    dn, _ = two_employer_tax([old_sal, new_sal], tds, "new")
    do, _ = two_employer_tax([old_sal, new_sal], tds, "old")

    a = Answer(headline="")
    a.headline = rng.choice([
        f"**It depends on your tax regime, which you haven't said:** {_position(a, dn['balance'])} under the new regime "
        f"(the default), or {_position(a, do['balance'])} under the old regime if you claim no deductions beyond the "
        "standard deduction.",
        f"**Two possible answers, because the regime isn't stated: {_position(a, dn['balance'])} on the new regime, or "
        f"{_position(a, do['balance'])} on the old regime** (with only the standard deduction)."])
    a.table_head = ("Item", "New regime", "Old regime (no other deductions)")
    a.table = [("Combined salary", a.money(dn["combined_salary"]), a.money(do["combined_salary"])),
               ("Standard deduction (once)", a.money(STD_DED["new"], "−"), a.money(STD_DED["old"], "−")),
               ("Taxable income", a.money(dn["taxable"]), a.money(do["taxable"])),
               ("Tax incl. 4% cess", a.money(dn["tax"]), a.money(do["tax"])),
               ("TDS credited", a.money(dn["tds_credited"], "−"), a.money(do["tds_credited"], "−")),
               ("Balance", a.money(dn["balance"]), a.money(do["balance"]))]
    a.steps = [f"Combine both salaries: {a.money(old_sal)} + {a.money(new_sal)} = {a.money(dn['combined_salary'])}.",
               f"New regime: subtract the ₹75,000 standard deduction once → {a.money(dn['taxable'])}; slab tax with the "
               f"s.156 rebate test and 4% cess → {a.money(dn['tax'])}.",
               f"Old regime: subtract ₹50,000 once → {a.money(do['taxable'])}; old slabs with 4% cess → {a.money(do['tax'])}.",
               f"Both Form 130s together credit {a.money(dn['tds_credited'])} of TDS."]
    a.flags = ["The standard deduction applies once a year, however many employers you had.",
               "A salaried person can choose the regime in the return (s.202(4)(b)), whatever the employers used for TDS."]
    if max(dn["balance"], do["balance"]) >= 10000:
        a.flags.append("If more than ₹10,000 is left to pay, the advance-tax rules apply (s.404), so interest under "
                       "s.424/s.425 is likely; pay it as self-assessment tax soon.")
    a.missing = ["Your tax regime: the new regime applies unless you choose the old one when filing.",
                 "If you'd pick the old regime: your HRA rent, s.123 investments (earlier 80C; EPF counts) and health insurance. "
                 "Each lowers the old-regime figure, so it can end up below the new-regime one."]
    a.next_steps = [rng.choice(["Tell me the regime (and old-regime deductions, if any) and I'll give one final figure.",
                                "Share which regime you'll file under, plus any HRA, 80C or health-insurance amounts if "
                                "it's the old one."]),
                    "Check Part B of each Form 130 (earlier Form 16) to confirm the salary and TDS."]
    facts = {"switch_month": new_m[0], "old_salary": old_sal, "new_salary": new_sal, "tds_old": tds[0], "tds_new": tds[1]}
    tpl = rng.choice(["casual", "email", "hinglish"])
    o, n, to, tn = (amount(old_sal, rng), amount(new_sal, rng), amount(tds[0], rng), amount(tds[1], rng))
    if tpl == "hinglish":
        clauses = [f"{MONTH_FULL[new_m[0]]} mein job badli", f"pehli company: {o} salary, {to} TDS",
                   f"nayi company: {n} salary, {tn} TDS"]
        prompt = compose(rng, ["ITR ka sawaal.", ""], clauses, ["Kitna tax bachega dena?", "refund milega ya bharna padega?"], "casual")
    else:
        clauses = [f"moved jobs on {switch_date(new_m[0], rng)}", f"first employer paid {o} and cut {to} TDS",
                   f"second employer paid {n} and cut {tn} TDS"]
        prompt = compose(rng, ["Filing my return soon.", ""], clauses,
                         ["Will I owe tax or get a refund?", "What's my final tax position?", "do i need to pay anything more?"],
                         "email" if tpl == "email" else "casual")
    t = Trace(a)
    comb = t.sum_("Combined salary", [old_sal, new_sal])
    paid = t.sum_("TDS credited", tds)
    tn_ = t.tax(t.minus("New regime: less ₹75,000", comb, 75000), "new", "New regime:")
    t.payable(t.minus("New regime balance (negative means refund)", tn_, paid), dn["balance"], "New regime: ")
    to_ = t.tax(t.minus("Old regime: less ₹50,000", comb, 50000), "old", "Old regime:")
    t.payable(t.minus("Old regime balance (negative means refund)", to_, paid), do["balance"], "Old regime: ")
    return Row(calc=t.lines, family="ask_switch_regime", scope="ask", prompt=prompt, answer=a, facts=facts,
               values={"balance_new": dn["balance"], "balance_old": do["balance"]}, flags=["ASK_REGIME"],
               dropped=["regime"], template=tpl)


def switch_missing_prev_tds(rng: random.Random) -> Row:
    """Previous employer's TDS unknown: give the range between nil and its normal (projected) TDS."""
    old_m, new_m, om, nm = _sample_switch(rng)
    old_sal, new_sal = om * len(old_m), nm * len(new_m)
    tds_new = two_employer_tax([new_sal], [0])[0]["tax"]
    proj = projected_tds_paid(om, len(old_m))[0]
    if proj == 0:   # nothing to be unsure about; resample a higher earner
        return switch_missing_prev_tds(rng)
    d_nil, _ = two_employer_tax([old_sal, new_sal], [0, tds_new])
    d_proj, _ = two_employer_tax([old_sal, new_sal], [proj, tds_new])

    a = Answer(headline="")
    a.headline = rng.choice([
        f"**Your total tax for the year is {a.money(d_nil['tax'])}. What's left depends on the TDS your old employer "
        f"deducted, which you haven't given:** {_position(a, d_proj['balance'])} if it deducted its normal {a.money(proj)}, "
        f"or {_position(a, d_nil['balance'])} if it deducted nothing.",
        f"**I can't give one balance without your old employer's TDS.** Your tax for the year is "
        f"{a.money(d_nil['tax'])}: that leaves {_position(a, d_proj['balance'])} if it deducted the usual "
        f"{a.money(proj)}, or {_position(a, d_nil['balance'])} if it deducted nothing."])
    a.table_head = ("Item", "Old employer TDS normal", "Old employer TDS nil")
    a.table = [("Tax for the year", a.money(d_proj["tax"]), a.money(d_nil["tax"])),
               ("TDS, old employer", a.money(proj, "−"), a.money(0)),
               ("TDS, new employer", a.money(tds_new, "−"), a.money(tds_new, "−")),
               ("Balance", a.money(d_proj["balance"]), a.money(d_nil["balance"]))]
    a.steps = [f"Combine salaries: {a.money(old_sal)} + {a.money(new_sal)} = {a.money(d_nil['combined_salary'])}; "
               f"less ₹75,000 once → {a.money(d_nil['taxable'])}.",
               f"Tax (new regime, s.156 rebate test, 4% cess): {a.money(d_nil['tax'])}.",
               f"\"Normal\" old-employer TDS: payroll projects {a.money(om)} × 12 for the year and deducts monthly on that, "
               f"so {len(old_m)} months gives about {a.money(proj)} (s.392 average method).",
               rng.choice(["Subtract both employers' TDS to get the balance; the old employer's figure is the unknown.",
                           "Balance = tax − both employers' TDS. Only the old employer's TDS is missing."])]
    a.flags = [rng.choice(["Payroll projects your salary as if you'd stay all year, so the old employer may have deducted "
                           "more than its share. That can turn a balance into a refund.",
                           "Because payroll assumes a full year at your old salary, its TDS can exceed its share of the "
                           "tax, which shrinks the balance or even makes it a refund."]),
               rng.choice(["The standard deduction applies once across both jobs.",
                           "Only one ₹75,000 standard deduction is allowed for the year, not one per employer."])]
    if d_nil["balance"] >= 10000:
        a.flags.append("If more than ₹10,000 is left to pay, the advance-tax rules apply (s.404), so interest under "
                       "s.424/s.425 is likely.")
    a.missing = ["The TDS your old employer deducted: it's in Part A of its Form 130 (earlier Form 16), your last payslip, "
                 "or Form 26AS/AIS. Every rupee of it reduces what you pay."]
    a.next_steps = [rng.choice(["Download Form 26AS or AIS from the income-tax portal to see both employers' TDS.",
                                "Log in to the income-tax portal and open AIS: every employer's TDS against your PAN is "
                                "listed there."]),
                    rng.choice(["Pay any balance as self-assessment tax before filing.",
                                "Once you have the figure, pay the balance as self-assessment tax before you file."])]
    facts = {"switch_month": new_m[0], "old_monthly": om, "new_salary": new_sal, "tds_new": tds_new}
    tpl = rng.choice(["casual", "email"])
    clauses = [f"switched on {switch_date(new_m[0], rng)}", f"old job was {amount(om, rng)} a month",
               f"new job pays {amount(new_sal, rng)} till March with {amount(tds_new, rng)} TDS",
               rng.choice(["no idea how much TDS the old company deducted", "lost my old payslips so don't know the TDS there",
                           "old company hasn't sent Form 16 yet"])]
    prompt = compose(rng, ["", "Tax question."], clauses, ["How much will I owe at filing?", "what's my balance tax?"],
                     "email" if tpl == "email" else "casual")
    t = Trace(a)
    t.months(f"Old job, before the switch in {new_m[0]}", old_m)
    os_ = t.times("Old job salary", om, len(old_m), f"{len(old_m)} months")
    tax = t.tax(std_line(t, t.sum_("Combined salary", [os_, new_sal])))
    ptax = t.tax(std_line(t, t.times("Old employer's projection", om, 12, "12")), label="Projection:")
    t.rounded(t.times("Normal old-employer TDS", t.div("Per month", ptax, 12), len(old_m), f"{len(old_m)} months"), proj)
    nil = t.minus("Tax − new employer's TDS", tax, tds_new)
    t.payable(nil, d_nil["balance"], "If the old employer deducted nothing: ")
    t.payable(t.minus("Balance if it deducted the normal TDS", nil, proj), d_proj["balance"], "With normal TDS: ")
    return Row(calc=t.lines, family="ask_switch_prev_tds", scope="ask", prompt=prompt, answer=a, facts=facts,
               values={"balance_if_normal": d_proj["balance"], "balance_if_nil": d_nil["balance"], "tax": d_nil["tax"]},
               flags=["ASK_PREV_TDS"], dropped=["tds_old"], template=tpl)


def form122_missing_prev(rng: random.Random) -> Row:
    """New joiner asks for monthly TDS but gives no previous salary."""
    old_m, new_m, _, nm = _sample_switch(rng)
    d, _ = form122_monthly_tds(0, 0, nm, len(new_m))
    a = Answer(headline="")
    base = d["monthly_tds_declared"]
    a.headline = ((f"**If this is your only salary this year, about {a.money(base)} a month.** " if base else
                   "**If this is your only salary this year, no TDS is due on it.** ")
                  + "You've said you worked earlier this year, though, and that salary raises the figure, so I can't "
                  "give the final number without it.")
    a.table = [(f"Salary here ({a.money(nm)} × {len(new_m)})", a.money(nm * len(new_m))),
               ("Standard deduction", a.money(STD_DED["new"], "−")), ("Taxable (this job only)", a.money(d["taxable"])),
               ("Tax on this job only", a.money(d["annual_tax"])), ("Monthly TDS (this job only)", a.money(base))]
    a.steps = [f"This job alone: {a.money(nm)} × {len(new_m)} = {a.money(nm * len(new_m))}; less ₹75,000 → {a.money(d['taxable'])}.",
               f"Tax on that (new regime, s.156 rebate test, cess): {a.money(d['annual_tax'])}, spread over {len(new_m)} months "
               f"= {a.money(base)}.",
               "Your earlier salary is added to this before the slabs and rebate apply, and its TDS is subtracted after."]
    a.flags = ["If you don't declare the earlier salary in Form 122 (earlier Form 12B), the employer deducts only on its own "
               "salary and the gap becomes a tax bill at filing."]
    a.missing = ["Your earlier salary this year and the TDS on it (from that employer's payslips or Form 130): both go in "
                 "Form 122 and change the monthly figure."]
    a.next_steps = ["Send me the earlier salary and TDS for the exact figure.", "Submit Form 122 to payroll in your first month."]
    facts = {"switch_month": new_m[0], "new_monthly": nm}
    tpl = rng.choice(["casual", "hinglish"])
    if tpl == "hinglish":
        prompt = compose(rng, [""], [f"{MONTH_FULL[new_m[0]]} se nayi job, {amount(nm, rng)} mahina",
                                     "pehle bhi kahin kaam kiya tha is saal", "new regime"],
                         ["Har mahine kitna TDS katega?", "TDS kitna hoga monthly?"], "casual")
    else:
        prompt = compose(rng, ["", "New joiner here."], [f"joined on {switch_date(new_m[0], rng)} at {amount(nm, rng)}/month",
                                                         "had another job earlier this year", "new regime"],
                         ["What monthly TDS should I expect?", "how much TDS will they cut each month?"], "casual")
    t = Trace(a)
    t.months(f"This job, from {new_m[0]}", new_m)
    tax = t.tax(std_line(t, t.times("This job's salary", nm, len(new_m), f"{len(new_m)} months")))
    if tax:
        t.rounded(t.div(f"Per month over {len(new_m)} months", tax, len(new_m)), base)
    return Row(calc=t.lines, family="ask_form122_prev_salary", scope="ask", prompt=prompt, answer=a, facts=facts,
               values={"monthly_tds_this_job_only": base}, flags=["ASK_PREV_SALARY"],
               dropped=["prev_salary", "prev_tds"], template=tpl)


def gratuity_missing_type(rng: random.Random) -> Row:
    """1–4.5 years of service, permanent vs fixed-term not stated."""
    y, m = rng.randint(1, 4), rng.randint(0, 11)
    if (y, m) > (4, 6):
        y, m = 4, rng.randint(0, 6)
    wages = _round_to(rng.uniform(20000, 150000), 500)
    ft = gratuity_detail(wages, y, m, fixed_term=True)
    a = Answer(headline="")
    a.headline = rng.choice([
        f"**It depends on your contract type, which you haven't said: about {a.money(ft['amount'])} if you were on a "
        "fixed-term contract, ₹0 if you're permanent** (permanent staff need 5 years).",
        f"**If your contract was fixed-term, about {a.money(ft['amount'])}; if you're permanent, nothing yet.** Which "
        "one you are decides it."])
    a.table_head = ("Item", "Fixed-term", "Permanent")
    a.table = [("Eligibility", "1 year (met)", "5 years (not met)"),
               ("Counted years", str(ft["counted_years"]), "—"),
               ("Gratuity", a.money(ft["amount"]), a.money(0))]
    a.steps = [f"Service: {_ymd(y, m)}.",
               f"Fixed-term (s.53(1) proviso, 2026 Central Rules): eligible after 1 year; a part year over 6 months counts. "
               f"{a.money(wages)} × 15/26 × {ft['counted_years']} = {a.money(ft['amount'])}.",
               "Permanent: 5 years of continuous service needed (s.53(1)), so nothing is due yet."]
    a.flags = ["Gratuity wages include any Labour Code add-back: if allowances are over half your pay, the excess counts as wages."]
    a.missing = ["Whether your appointment letter says fixed-term (with an end date) or permanent: this decides between the two figures."]
    a.next_steps = ["Check your appointment letter for a contract end date.", "If fixed-term, ask HR for gratuity within 30 days of the end date."]
    facts = {"wages": wages, "years": y, "months": m}
    svc = _ymd(y, m)
    prompt = compose(rng, ["", "Leaving my job."], [f"worked here {svc}", f"last basic {amount(wages, rng)}/month"],
                     ["Do I get gratuity? How much?", "gratuity milegi kya?", "HR says no gratuity before 5 years. True?"], "casual")
    t = Trace(a)
    t.add("Case 1, fixed-term:")
    assert t.service(y, m, min_years=1, rule="fixed-term, Rule 33 of the 2026 Central Rules", fixed_term=True) == ft["counted_years"]
    t.gratuity(wages, ft["counted_years"], ft["amount"], "Fixed-term gratuity")
    t.add("Case 2, permanent:")
    assert t.service(y, m, min_years=5, rule="permanent, s.53(1)") == 0
    t.add("So permanent gratuity is ₹0.")
    return Row(calc=t.lines, family="ask_gratuity_contract_type", scope="ask", prompt=prompt, answer=a, facts=facts,
               values={"gratuity_fixed_term": ft["amount"], "gratuity_permanent": 0}, flags=["ASK_CONTRACT_TYPE"],
               dropped=["fixed_term"], template="casual")


def leave_missing_policy(rng: random.Random) -> Row:
    """Leave encashment where the policy's pay basis isn't stated: basic vs gross, each ÷ 30."""
    basic = _round_to(rng.uniform(25000, 150000), 1000)
    gross = _round_to(basic / rng.uniform(0.35, 0.6), 1000)
    days = rng.randint(8, 45)
    on_basic, _ = leave_encashment(basic, days)
    on_gross, _ = leave_encashment(gross, days)
    a = Answer(headline="")
    a.headline = rng.choice([
        f"**It depends on your leave policy, which you haven't shared: about {a.money(on_basic)} if leave is encashed on "
        f"basic, or {a.money(on_gross)} if on gross pay** (both at ÷ 30).",
        f"**Between {a.money(on_basic)} (on basic) and {a.money(on_gross)} (on gross), on a 30-day month**, depending on "
        "how your company's policy values a leave day."])
    a.table_head = ("Item", "On basic", "On gross")
    a.table = [("Monthly pay used", a.money(basic), a.money(gross)), ("Leave days", str(days), str(days)),
               ("Encashment", a.money(on_basic), a.money(on_gross))]
    a.steps = [f"On basic: {a.money(basic)} ÷ 30 × {days} = {a.money(on_basic)}.",
               f"On gross: {a.money(gross)} ÷ 30 × {days} = {a.money(on_gross)}.",
               "Some policies divide by 26 working days instead of 30, which raises either figure."]
    a.flags = ["The OSH Code's leave rules cover only 'workers' (not managers, or supervisors earning over ₹18,000 a "
               "month); for others, company policy sets the encashment terms.",
               "Encashment is taxed as salary. Whether the exemption for leave encashment at retirement also covers "
               "resignation is unsettled, so expect TDS on it."]
    a.missing = ["Your leave policy's pay basis (basic or gross) and divisor (30 or 26): together they set the figure."]
    a.next_steps = ["Find the leave policy in your HR portal or offer letter.", "Check the encashment line in your F&F statement against it."]
    facts = {"basic": basic, "gross": gross, "days": days}
    prompt = compose(rng, ["Resigning.", "", "F&F soon."],
                     [f"{days} days of earned leave left", f"basic {amount(basic, rng)}", f"gross {amount(gross, rng)} a month"],
                     ["How much leave encashment will I get?", "leave encashment kitna milega?", "what will they pay for my leaves?"],
                     "casual")
    t = Trace(a)
    t.rounded(t.times("On basic", t.div("Basic per day", basic, 30), days, f"{days} days"), on_basic)
    t.rounded(t.times("On gross", t.div("Gross per day", gross, 30), days, f"{days} days"), on_gross)
    return Row(calc=t.lines, family="ask_leave_policy", scope="ask", prompt=prompt, answer=a, facts=facts,
               values={"on_basic": on_basic, "on_gross": on_gross}, flags=["ASK_LEAVE_POLICY"],
               dropped=["leave_basis"], template="casual")
