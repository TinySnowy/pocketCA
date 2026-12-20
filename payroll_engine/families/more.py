"""The remaining families: Form 122 not filed, EPF withdrawal, the 17 Sep EPF ceiling change, PT across
states, offer comparison, regime choice at filing, F&F timelines and joining-bonus clawback."""
from __future__ import annotations

import random
from dataclasses import replace
from datetime import date, timedelta

from ..engine import (FY_MONTHS, Salary, annual_tax_from_salary, clawback, ctc_to_inhand, epf_month,
                      epf_withdrawal_tds, fnf_due_dates, form122_monthly_tds, pt_annual, projected_tds_paid,
                      round10)
from ..parse import rupee_amounts
from ..prompts import COMPANIES, MONTH_FULL, amount, compose, fmt_date, span, switch_date
from ..render import Answer
from ..trace import Trace, std_line
from . import Row
from .switch import _round_to, _sample_switch

STATE_CITY = {"Karnataka": "Bengaluru", "Maharashtra": "Pune", "Telangana": "Hyderabad", "West Bengal": "Kolkata",
              "Gujarat": "Ahmedabad", "Tamil Nadu": "Chennai", "Delhi": "Delhi", "Haryana": "Gurugram"}


def form122_undeclared(rng: random.Random) -> Row:
    """New joiner never declared the previous salary: the new employer's TDS is right for its salary alone."""
    old_m, new_m, om, nm = _sample_switch(rng)
    prev_sal = om * len(old_m)
    prev_tds = projected_tds_paid(om, len(old_m))[0]
    d, _ = form122_monthly_tds(prev_sal, prev_tds, nm, len(new_m))
    if d["shortfall_if_undeclared"] < 5000:
        return form122_undeclared(rng)
    U, S, D = d["monthly_tds_undeclared"], d["shortfall_if_undeclared"], d["monthly_tds_declared"]
    a = Answer(headline="")
    a.headline = (f"**Their {a.money(U)} a month is right for their salary alone, but it leaves about {a.money(S)} of the "
                  f"year's tax unpaid.** Declaring your previous salary in Form 122 (earlier Form 12B) now would raise TDS "
                  f"to about {a.money(D)} a month.")
    a.table = [(f"Salary, previous employer ({span(old_m)})", a.money(prev_sal)),
               (f"Salary here ({a.money(nm)} × {len(new_m)})", a.money(nm * len(new_m))),
               ("Tax for the year (combined)", a.money(d["annual_tax"])),
               ("TDS, previous employer", a.money(prev_tds, "−")),
               ("TDS here without Form 122", a.money(d["undeclared_total"], "−")),
               ("Left to pay", a.money(S))]
    a.steps = [f"Combined salary {a.money(d['projected_total_salary'])}; less ₹75,000 once → taxable {a.money(d['taxable'])}.",
               f"Tax on that (new regime slabs, s.156 rebate test, 4% cess): {a.money(d['annual_tax'])}.",
               f"Your new employer only sees {a.money(nm * len(new_m))}, so it deducts {a.money(U)} a month: "
               f"{a.money(d['undeclared_total'])} in all.",
               f"Tax − previous TDS − this employer's TDS = {a.money(S)} still unpaid."]
    a.flags = ["Without Form 122, each employer works out tax on its own salary alone, starting from the lowest slabs and "
               "giving the full standard deduction, so together they deduct too little; at filing it all counts once.",
               "TDS uses the average method (s.392); payroll can raise later months once you declare."]
    if S >= 10000:
        a.flags.append("More than ₹10,000 would be due after TDS, so advance tax applies; interest can follow.")
    a.next_steps = ["Submit Form 122 with the previous employer's salary and TDS this month, so the remaining months cover the gap.",
                    "If the year ends first, pay the balance as self-assessment tax before filing."]
    t = Trace(a)
    t.months(f"This employer, from {new_m[0]}", new_m)
    ns = t.times("This employer's salary", nm, len(new_m), f"{len(new_m)} months")
    tax = t.tax(std_line(t, t.sum_("Combined salary", [prev_sal, ns])))
    t.times("This employer's TDS without Form 122", U, len(new_m), f"{len(new_m)} months")
    rem = t.minus("Tax − previous TDS", tax, prev_tds)
    t.payable(t.minus("Left to pay", rem, d["undeclared_total"]), d["shortfall_if_undeclared"])
    t.rounded(t.div(f"With Form 122: (tax − previous TDS) spread over {len(new_m)} months", rem, len(new_m)), D)
    facts = {"switch_month": new_m[0], "prev_salary": prev_sal, "prev_tds": prev_tds, "new_monthly": nm, "tds_now": U}
    tds_now = f"they deduct {amount(U, rng)} a month" if U else "they deduct no TDS"
    prompt = compose(rng, ["", "Payroll query.", "Doubt about my TDS."],
                     [f"joined on {switch_date(new_m[0], rng)} at {amount(nm, rng)} a month", tds_now,
                      f"previous company paid {amount(prev_sal, rng)} for {span(old_m)} and cut {amount(prev_tds, rng)} TDS",
                      rng.choice(["I never filled Form 12B/122", "didn't tell the new company about my old salary"]),
                      "new regime"],
                     ["Is my TDS right?", "will I have to pay more later?", "Is this enough TDS for the year?"],
                     rng.choice(["casual", "email"]))
    return Row(calc=t.lines, family="switch_form122_undeclared", scope="switch", prompt=prompt, answer=a, facts=facts,
               values={"shortfall": S, "monthly_tds_declared": D, "monthly_tds_now": U}, flags=["FORM122_SHORTFALL"],
               template="casual")


def epf_withdrawal(rng: random.Random) -> Row:
    """Withdraw vs transfer EPF on leaving: TDS under 5 years of service (10%, 20% without PAN)."""
    years = rng.choice([1, 2, 3, 3, 4, 4, 6, 8])
    bal = _round_to(rng.uniform(30000, 900000), 500)
    pan = rng.random() < 0.8
    tds, _ = epf_withdrawal_tds(bal, years, pan)
    a = Answer(headline="")
    rate = "10%" if pan else "20% (no PAN)"
    if years >= 5:
        a.headline = (f"**No TDS: after {years} years of continuous service, withdrawing your {a.money(bal)} EPF balance "
                      "is tax-free.** Transferring keeps it growing, though.")
    elif bal < 50000:
        a.headline = (f"**No TDS, because the balance is under ₹50,000, but with under 5 years of service the "
                      f"{a.money(bal)} is still taxable income for the year.** Transferring avoids that.")
    else:
        a.headline = (f"**Withdrawing now means TDS of {a.money(tds)} ({rate}) on {a.money(bal)}, and the amount is taxable "
                      "for the year. Transferring it to your next employer's PF avoids both.**")
    a.table = [("EPF balance", a.money(bal)), ("Continuous service", f"{years} years"),
               ("PAN linked", "yes" if pan else "no"), ("TDS if withdrawn", a.money(tds))]
    a.steps = [f"Service {years} years: " + ("5 years or more, so the withdrawal is tax-free and has no TDS." if years >= 5
                                             else "under 5 years, so the withdrawal is taxable salary-type income."),
               ("TDS applies only from ₹50,000; " + (f"{rate} of {a.money(bal)} = {a.money(tds)}." if tds
                                                      else "none is deducted here.")) if years < 5 else
               "No TDS applies after 5 years of continuous service.",
               "Service with earlier employers counts towards the 5 years if that PF was transferred, not withdrawn."]
    a.flags = ["EPFO's board approved cutting the wait for a full withdrawal after job loss from 12 months to 2 (Nov "
               "2026), but it isn't notified yet, so the 12-month rule still applies.",
               "The pension (EPS) part follows its own rules: a monthly pension needs 10 years of service; with less, you "
               "take a withdrawal benefit or a scheme certificate that carries your service forward."]
    if years < 5:
        a.flags.append("Before 5 years the withdrawal is taxable: past years are recomputed as if the fund hadn't been "
                       "recognised, and the extra tax is due this year. TDS is only a prepayment towards it.")
        a.flags.append("It stays tax-free even before 5 years if you left because of ill-health, closure of the business or "
                       "another cause beyond your control.")
    a.missing = ["Whether you'll join another EPF-covered employer soon: a transfer keeps your service count and avoids tax."]
    a.next_steps = ["If you're joining a new employer, transfer instead: with an Aadhaar-linked UAN it usually happens "
                    "automatically, otherwise apply online on the EPFO portal (Form 13)."]
    if years < 5 and not pan:
        a.next_steps.append("Link your PAN before withdrawing: without it TDS is 20% instead of 10%.")
    t = Trace(a)     # the three tests, each on its own line: a model shown only "TDS: x × 10%" guesses the branch
    yrs = f"{years} year{'s' if years != 1 else ''}"
    if years >= 5:
        t.add(f"Service: {yrs} ≥ 5 years, so the withdrawal is tax-free and no TDS applies")
    else:
        t.add(f"Service: {yrs} < 5 years, so the withdrawal is taxable and TDS can apply")
        if bal < 50000:
            t.add(f"Balance: {t.m(bal)} < ₹50,000, so no TDS is deducted")
        else:
            t.add(f"Balance: {t.m(bal)} ≥ ₹50,000, so TDS applies")
            t.add("PAN linked to UAN: " + ("yes, so the rate is 10%" if pan else "no, so the rate is 20%"))
            t.rounded(t.times("TDS", bal, 0.10 if pan else 0.20, "10%" if pan else "20%"), tds)
    assert (tds > 0) == (years < 5 and bal >= 50000), (years, bal, tds)
    facts = {"balance": bal, "years": years}
    prompt = compose(rng, ["", "PF question.", "Leaving my job."],
                     [f"{years} years of service", f"EPF balance {amount(bal, rng)}",
                      rng.choice(["taking a break before the next job", "not sure about the next job yet", "moving abroad for a while"]),
                      "PAN linked to UAN" if pan else "my PAN isn't linked to UAN"],
                     ["Should I withdraw or transfer? TDS?", "how much tax if I withdraw?", "Can I withdraw, and what's the TDS?"],
                     "casual")
    return Row(calc=t.lines, family="exit_epf_withdrawal", scope="exit", prompt=prompt, answer=a, facts=facts,
               values={"tds": tds}, flags=["EPF_WITHDRAWAL"], dropped=[], template="casual")


def epf_ceiling(rng: random.Random) -> Row:
    """PF deduction change around the 17 Sep 2026 ceiling increase (₹15,000 → ₹25,000), September prorated."""
    basic = _round_to(rng.uniform(12000, 60000), 500)
    m1, m2 = rng.choice([("Aug", "Sep"), ("Sep", "Oct"), ("Aug", "Oct"), ("Oct", "Nov")])
    p1, p2 = epf_month(basic, m1)["employee_pf"], epf_month(basic, m2)["employee_pf"]
    a = Answer(headline="")
    if p1 == p2 and basic >= 25000:
        a.headline = (f"**No change is expected: your basic of {a.money(basic)} is above the ₹25,000 ceiling in both months, "
                      f"so PF stays 12% of ₹25,000 = {a.money(p2)}.**")
    elif p1 == p2:
        a.headline = (f"**No change is expected: your basic of {a.money(basic)} is within the ceiling in both months, so PF "
                      f"stays 12% of basic = {a.money(p2)}.**")
    else:
        a.headline = (f"**Yes, that's right: the EPF wage ceiling rose from ₹15,000 to ₹25,000 on 17 September 2026, so your "
                      f"PF went from {a.money(p1)} to {a.money(p2)}.**")
    a.table = [("Basic", a.money(basic)), (f"PF in {m1}", a.money(p1)), (f"PF in {m2}", a.money(p2))]
    a.steps = ["EPF is 12% of PF wages, which are capped at the ceiling: ₹15,000 up to 16 Sep 2026, ₹25,000 from 17 Sep 2026.",
               "September 2026 is split: 16 days at the old ceiling and 14 days at the new one."]
    t = Trace(a)
    for mon, pf in ((m1, p1), (m2, p2)):
        if mon == "Sep":
            assert t.epf_sep(basic) == pf
        else:
            cap = 25000 if mon in ("Oct", "Nov") else 15000
            wage = min(basic, cap)
            t.add(f"{mon}: PF wage = lower of {t.m(basic)} and the {t.m(cap)} ceiling = {t.m(wage)}")
            t.rounded(t.times(f"{mon} PF", wage, 0.12, "12%"), pf)
    a.flags = (["Your employer may contribute on your full basic if you both opt for it; the pension (EPS) share stays "
                "capped at the ceiling."] if basic > 15000 else []) + [
               "The Labour Ministry's FAQ says the Labour Code wage rule applies to PF: if your allowances are more than "
               "half your total pay, the excess is added back to PF wages (it only matters below the ceiling)."]
    if m2 == "Sep":
        sep_wage = min(basic * 16 / 30, 8000) + min(basic * 14 / 30, 25000 * 14 / 30)
        a.next_steps = [f"Check that September's payslip shows the prorated PF wage of about {a.money(round(sep_wage))} "
                        "(16 days at the old ceiling, 14 at the new one)."]
    else:
        a.next_steps = [f"Check that {MONTH_FULL[m2]}'s payslip shows a PF wage of "
                        f"{a.money(min(basic, 25000 if m2 in ('Oct', 'Nov') else 15000))}."]
    facts = {"basic": basic, "pf_before": p1, "pf_after": p2}
    prompt = compose(rng, ["", "Payslip question."],
                     [f"basic {amount(basic, rng)}", f"PF was {amount(p1, rng)} in {MONTH_FULL[m1]}",
                      f"now {amount(p2, rng)} in {MONTH_FULL[m2]} 2026"],
                     ["why did my PF change?", "Is the new PF deduction right?", "PF kyun badh gaya?"], "casual")
    return Row(calc=t.lines, family="switch_epf_ceiling", scope="switch", prompt=prompt, answer=a, facts=facts,
               values={"pf_before": p1, "pf_after": p2}, flags=["EPF_CEILING_2026"], template="casual")


def pt_two_states(rng: random.Random, lo: int = 18000, hi: int = 200000) -> Row:
    """Professional tax when moving between states mid-year. lo/hi set the first salary's range (the low-salary
    variant uses 8,000-30,000 so the lower PT bands are exercised)."""
    s1, s2 = rng.sample(list(STATE_CITY), 2)
    k = rng.randint(3, 9)
    m1, m2 = FY_MONTHS[:k], FY_MONTHS[k:]
    g1 = _round_to(rng.uniform(lo, hi), 500)
    g2 = _round_to(g1 * rng.uniform(1.0, 1.4), 500)
    gender = rng.choice(["male", "female"])
    p1, st1 = pt_annual(s1, g1, gender, m1)
    p2, st2 = pt_annual(s2, g2, gender, m2)
    a = Answer(headline="")
    t = Trace(a)
    assert (t.pt(s1, g1, gender, m1), t.pt(s2, g2, gender, m2)) == (p1, p2)
    total = t.sum_("PT for the year", [p1, p2])
    a.headline = (f"**Professional tax for the year comes to {a.money(total)}: {a.money(p1)} in {s1} and {a.money(p2)} in {s2}.**")
    a.table = [(f"{s1} ({span(m1)}, {a.money(g1)}/month)", a.money(p1)), (f"{s2} ({span(m2)}, {a.money(g2)}/month)", a.money(p2)),
               ("Total", a.money(total))]
    a.steps = [st1[0], st2[0], f"Total: {a.money(p1)} + {a.money(p2)} = {a.money(total)}."]
    a.numbers.update(rupee_amounts(st1[0] + " " + st2[0]))   # the engine's own step text carries its figures
    a.flags = ["Under the new regime PT isn't deductible from taxable income; under the old regime it is."]
    for s in (s1, s2):
        if s == "West Bengal":
            a.flags.append("West Bengal revised its PT slabs from 1 October 2026, so the monthly amount changes mid-year.")
        if s == "Tamil Nadu":
            a.flags.append("Tamil Nadu (Greater Chennai) charges PT half-yearly on half-yearly gross; other local bodies' rates differ.")
        if s in ("Delhi", "Haryana"):
            a.flags.append(f"{s} has no professional tax.")
        if s == "Maharashtra" and gender == "female":
            a.flags.append("Maharashtra exempts women earning up to ₹25,000 a month.")
    a.missing = (["Which local body you work under in Tamil Nadu: rates outside Greater Chennai differ."]
                 if "Tamil Nadu" in (s1, s2) else [])
    a.next_steps = ["Check each payslip's PT line against these months; ask payroll to correct any over-deduction."]
    facts = {"gross1": g1, "gross2": g2, "move_month": m2[0]}
    prompt = compose(rng, ["", "PT doubt."],
                     [f"worked in {STATE_CITY[s1]} till {MONTH_FULL[m1[-1]]} at {amount(g1, rng)} a month",
                      f"moved to {STATE_CITY[s2]} from {MONTH_FULL[m2[0]]}, now {amount(g2, rng)} a month",
                      rng.choice(["female" if gender == "female" else "male", f"I'm {'a woman' if gender == 'female' else 'a man'}"])],
                     ["How much professional tax for the full year?", "total PT for FY 26-27?", "what PT should my payslips show?"],
                     "casual")
    return Row(calc=t.lines, family="switch_pt_states", scope="switch", prompt=prompt, answer=a, facts=facts,
               values={"pt_total": total, "pt_first": p1, "pt_second": p2}, flags=["PT_STATES"], template="casual")


def offer_compare(rng: random.Random) -> Row:
    """Two offers, guaranteed year-1 in-hand; B has a joining bonus with a clawback (the S01 lesson)."""
    sa_, sb_ = rng.sample(["Karnataka", "Maharashtra", "Haryana", "Delhi", "Telangana"], 2)

    def mk(state):
        basic = _round_to(rng.uniform(40000, 110000), 500)
        return Salary(basic_m=basic, hra_m=_round_to(basic * 0.5, 500), special_m=_round_to(basic * rng.uniform(0.3, 0.9), 500),
                      state=state)
    A, B = mk(sa_), mk(sb_)
    jb = _round_to(rng.uniform(50000, 300000), 10000)
    var = rng.choice([10, 15, 20])
    da, db = ctc_to_inhand(A)[0], ctc_to_inhand(B)[0]
    dbb = ctc_to_inhand(replace(B, annual_bonus=jb))[0]
    a = Answer(headline="")
    better = "A" if da["inhand_year"] >= db["inhand_year"] else "B"
    a.headline = (f"**On guaranteed pay, offer {better} gives more in hand in year 1: {a.money(da['inhand_year'])} (A) vs "
                  f"{a.money(db['inhand_year'])} (B).** If you'd stay the full 12 months, B's joining bonus would make it "
                  f"{a.money(dbb['inhand_year'])}, but that part is conditional.")
    a.table_head = ("Item", "Offer A", "Offer B")
    a.table = [("Gross salary", a.money(da["gross"]), a.money(db["gross"])),
               ("Employee PF", a.money(da["employee_pf"], "−"), a.money(db["employee_pf"], "−")),
               ("Professional tax", a.money(da["pt"], "−"), a.money(db["pt"], "−")),
               ("Income tax (new regime)", a.money(da["tax"], "−"), a.money(db["tax"], "−")),
               ("Guaranteed in-hand, year 1", a.money(da["inhand_year"]), a.money(db["inhand_year"]))]
    a.steps = [f"A: gross {a.money(da['gross'])} − PF {a.money(da['employee_pf'])} − PT {a.money(da['pt'])} − tax "
               f"{a.money(da['tax'])} = {a.money(da['inhand_year'])}.",
               f"B: gross {a.money(db['gross'])} − PF {a.money(db['employee_pf'])} − PT {a.money(db['pt'])} − tax "
               f"{a.money(db['tax'])} = {a.money(db['inhand_year'])}.",
               f"B with the {a.money(jb)} bonus kept (taxed as salary): {a.money(dbb['inhand_year'])}."]
    a.flags = [f"A's variable pay ('up to {var}%') isn't guaranteed, so it's left out.",
               "B's joining bonus has a clawback: leave within 12 months and some or all of it goes back, and tax already "
               "paid on it is unlikely to be refunded.",
               "PF on the statutory ceiling is ₹1,800 a month to August, ₹2,360 for September (split at 17 Sep) and ₹3,000 "
               "from October, so monthly in-hand isn't flat."]
    a.missing = ["How much of A's variable pay was actually paid in past years."]
    a.next_steps = ["Ask A for the variable payout history, and B for the clawback clause in writing."]
    t = Trace(a)
    deductions = {}
    for name, d, sal in (("A", da, A), ("B", db, B), ("B with bonus", dbb, B)):
        if name == "B with bonus":
            g = t.sum_("B with bonus: gross + joining bonus", [db["gross"], jb])
        else:
            mg = t.sum_(f"{name}: monthly gross (basic + HRA + special)", [sal.basic_m, sal.hra_m, sal.special_m])
            g = t.times(f"{name}: gross for the year", mg, 12, "12 months")
            deductions[name] = (t.epf(sal.basic_m, FY_MONTHS, f"{name}:"), t.pt(sal.state, mg, sal.gender, FY_MONTHS, f"{name}:"))
        assert r_eq(g, d["gross"]) and deductions["B" if name == "B with bonus" else name] == (d["employee_pf"], d["pt"])
        tax = t.tax(std_line(t, d["gross"]), label=f"{name}:")
        assert tax == d["tax"]
        net = t.minus(f"{name}: after PF", d["gross"], d["employee_pf"])
        t.minus(f"{name}: in-hand", t.minus(f"{name}: after PT", net, d["pt"]), tax)
    facts = {"a_basic": A.basic_m, "b_basic": B.basic_m, "joining_bonus": jb}

    def desc(s, city):
        return f"{city}: basic {amount(s.basic_m, rng)}, HRA {amount(s.hra_m, rng)}, special {amount(s.special_m, rng)} a month"
    prompt = "\n".join([rng.choice(["Two offers, both new regime, PF on the statutory limit:", "Comparing two offers (new regime):"]),
                        f"A) {desc(A, STATE_CITY[sa_])}, plus variable up to {var}% of fixed",
                        f"B) {desc(B, STATE_CITY[sb_])}, plus a {amount(jb, rng)} joining bonus (12-month clawback)",
                        rng.choice(["Which gives more in hand in year 1, guaranteed only?", "Which is better in hand for year 1?"])])
    return Row(calc=t.lines, family="switch_offer_compare", scope="switch", prompt=prompt, answer=a, facts=facts,
               values={"inhand_A": da["inhand_year"], "inhand_B": db["inhand_year"], "inhand_B_bonus": dbb["inhand_year"]},
               flags=["VARIABLE_NOT_GUARANTEED", "CLAWBACK"], template="offer")


def regime_at_filing(rng: random.Random) -> Row:
    """Employer deducted TDS on the old regime all year; switching at filing (Y02 pattern)."""
    state = rng.choice(["Karnataka", "Maharashtra", "Telangana", "Delhi", "Haryana"])
    basic = _round_to(rng.uniform(30000, 90000), 500)
    special = _round_to(basic * rng.uniform(0.5, 1.5), 500)
    s = Salary(basic_m=basic, special_m=special, state=state, regime="old")
    to, txo, _, pt = annual_tax_from_salary(s, "old")
    tn, txn, _, _ = annual_tax_from_salary(s, "new")
    if tn >= to:
        return regime_at_filing(rng)
    ee = ctc_to_inhand(s)[0]["employee_pf"]
    a = Answer(headline="")
    t = Trace(a)
    gross = t.times("Gross salary", t.sum_("Monthly gross: basic + special", [basic, special]), 12, "12 months")
    pt_t = t.pt(state, basic + special, s.gender, FY_MONTHS)
    ee_t = t.epf(basic, FY_MONTHS)
    assert (pt_t, ee_t) == (pt, ee)
    xo = t.minus("Old regime: less ₹50,000", gross, 50000)
    xo = t.minus("Less professional tax", xo, pt)
    t.add(f"s.123 deduction (earlier 80C): EPF {t.m(ee)} (cap ₹1,50,000) → {t.m(min(150000, ee))}")
    xo = t.minus("Old regime taxable", xo, min(150000, ee))
    assert r_eq(xo, txo)
    o = t.tax(xo, "old", "Old regime:")
    n = t.tax(std_line(t, gross), "new", "New regime:")
    refund = t.payable(t.minus("Refund (old-regime TDS − new-regime tax)", o, n), round10(o - n))
    a.headline = (f"**Yes, you can still fix it: filing under the new regime cuts the year's tax from {a.money(to)} to "
                  f"{a.money(tn)}, so about {a.money(refund)} of the TDS comes back as a refund.**")
    a.table_head = ("Item", "Old regime (what HR used)", "New regime")
    a.table = [("Taxable income", a.money(txo), a.money(txn)), ("Tax incl. cess", a.money(to), a.money(tn)),
               ("TDS deducted", a.money(to, "−"), a.money(to, "−")), ("Balance", a.money(0), a.money(-refund))]
    a.steps = [f"Old regime: {a.money(gross)} − ₹50,000 − PT {a.money(pt)} − EPF {a.money(min(150000, ee))} (s.123, earlier 80C) "
               f"= {a.money(txo)} → tax {a.money(to)}.",
               f"New regime: {a.money(gross)} − ₹75,000 = {a.money(txn)} → tax {a.money(tn)}"
               + (" (within ₹12L, so the s.156 rebate makes it nil)." if tn == 0 else "."),
               f"HR deducted the old-regime {a.money(to)}, so filing on the new regime returns {a.money(refund)}."]
    a.flags = ["A salaried person without business income can choose the regime when filing, whatever the employer used.",
               "The refund comes only after the return is processed."]
    a.next_steps = ["File your return choosing the new regime and claim the full TDS.",
                    "For next year, tell your employer you want the new regime (it's the default if you don't opt out)."]
    facts = {"basic": basic, "special": special}
    prompt = compose(rng, ["", "Did I lose money?"],
                     [f"told HR old regime in April", f"{STATE_CITY[state]}, basic {amount(basic, rng)} and special "
                      f"{amount(special, rng)} a month", "no rent, no investments except PF",
                      "they deducted tax as per old regime all year"],
                     ["Can I fix it now?", "can I still switch?", "Will I get anything back?"], "casual")
    return Row(calc=t.lines, family="switch_regime_at_filing", scope="switch", prompt=prompt, answer=a, facts=facts,
               values={"refund": refund, "tax_old": to, "tax_new": tn}, flags=["REGIME_CHOICE"], template="casual")


def r_eq(x: float, y: int) -> bool:
    return abs(x - y) < 1


def fnf_timelines(rng: random.Random, mode: str = "late") -> Row:
    """Statutory F&F timelines: wages in 2 working days, gratuity in 30 days, bonus in 8 months.
    mode "late" (default): asked 15-100 days after the last day. "early": asked before final wages are due.
    "between": wages already late, gratuity's 30 days not yet over."""
    lwd = date(2026, 5, 1) + timedelta(days=rng.randint(0, 200))
    d = fnf_due_dates(lwd)
    if mode == "late":
        today = lwd + timedelta(days=rng.randint(15, 100))
    elif mode == "early":
        today = lwd + timedelta(days=rng.randint(0, (d["wages_due"] - lwd).days - 1))
    else:
        today = d["wages_due"] + timedelta(days=rng.randint(1, (d["gratuity_due"] - d["wages_due"]).days - 1))
    hr = rng.choice(["90 days", "60 days", "45 days", "the next payroll cycle", "3 months"])
    f = lambda x: x.strftime("%d %b %Y")
    late = (today - d["wages_due"]).days
    grat_passed = today > d["gratuity_due"]
    a = Answer(headline="")
    if late <= 0:
        a.headline = (f"**Nothing is late yet: your final wages are due by {f(d['wages_due'])}, and gratuity, if you're "
                      f"eligible, by {f(d['gratuity_due'])}.** HR's \"{hr}\" goes beyond the 2-working-day rule for wages.")
    elif mode == "late":   # unchanged wording for the original rows
        a.headline = (f"**Your final wages were due by {f(d['wages_due'])}, so they're already {late} days late; gratuity, if "
                      f"you're eligible, was due by {f(d['gratuity_due'])}.** HR's \"{hr}\" has no basis for wages.")
    else:
        a.headline = (f"**Your final wages were due by {f(d['wages_due'])}, so they're already {late} days late; gratuity, if "
                      f"you're eligible, is due by {f(d['gratuity_due'])}, which hasn't passed yet.** HR's \"{hr}\" has no "
                      "basis for wages.")
    a.table = [("Last working day", f(lwd)), ("Final wages due (2 working days)", f(d["wages_due"])),
               ("Gratuity due (30 days)", f(d["gratuity_due"])),
               ("Statutory bonus for this year due (if eligible)", f(d["bonus_due"]))]
    a.steps = ["Code on Wages s.17(2): wages are due within 2 working days of resignation, removal or retrenchment.",
               "Gratuity is due within 30 days of becoming payable (on exit), with interest if paid late.",
               f"Statutory bonus is due within 8 months of the accounting year's end: {f(d['bonus_due'])} for this year, "
               f"and {f(d['bonus_due_previous_year'])} for last year's if still unpaid.",
               "These cover wages, gratuity and bonus; other F&F items (leave encashment per policy, reimbursements) follow "
               "your policy."]
    a.flags = ["'Working days' depends on your establishment's week and holidays; I've assumed Monday–Friday.",
               "Rules differ between the Central and State spheres; check which applies to your employer.",
               "Statutory bonus applies only if your wages are ₹21,000 a month or less."]
    a.missing = ["Whether your employer is in the Central or State sphere, and your service length (gratuity needs 5 years, "
                 "or 1 for fixed-term)."]
    a.next_steps = ["Write to HR citing Code on Wages s.17(2) and the 30-day gratuity rule, with these dates.",
                    "If nothing moves, approach the labour authority (Inspector-cum-Facilitator)."]
    if late <= 0:
        a.next_steps = [f"Note the dates: if final wages haven't arrived by {f(d['wages_due'])}, write to HR citing Code on "
                        "Wages s.17(2).", "Ask HR now for the F&F breakup and the payment date in writing."]
    t = Trace(a)     # weekday, each working day, and month-by-month day counts written out (CLAUDE.md §6)
    cal = ", ".join(f"{date(lwd.year, m, 1).strftime('%b')} {date(lwd.year, m, 1).strftime('%a')}" for m in range(1, 13))
    t.add(f"{lwd.year} months start on: {cal}")     # the anchor is written out, not recalled (models misremembered it)
    t.add(f"Final wages: 2 working days after the last working day ({f(lwd)}; Code on Wages s.17(2), in force since 21 Nov 2025)")
    t.working_days_after(lwd, 2, d["wages_due"])
    t.add(f"Gratuity: 30 days after the last working day")
    t.add_days(lwd, 30, d["gratuity_due"])
    if late > 0:
        t.days_between(d["wages_due"], today, "Wages late by")
    else:
        t.add(f"Today {f(today)} is before {f(d['wages_due'])}: wages not yet due")
    if mode != "late":
        t.add(f"Today {f(today)} is {'after' if grat_passed else 'before'} {f(d['gratuity_due'])}: gratuity "
              f"{'overdue' if grat_passed else 'not yet due'}")
    facts = {}
    prompt = compose(rng, ["", "F&F delay." if mode == "late" else "F&F question."],
                     [f"last working day was {fmt_date(lwd, rng)}", f"it's now {fmt_date(today, rng)}",
                      f"no F&F yet, HR says '{hr}'", rng.choice([f"company: {rng.choice(COMPANIES)}", "private company"])],
                     (["What are the legal timelines?", "is this legal?", "when should I have been paid?"] if mode == "late"
                      else ["What are the legal timelines?", "is this legal?", "when should I get paid?"]), "casual")
    return Row(calc=t.lines, family="exit_fnf_timelines", scope="exit", prompt=prompt, answer=a, facts=facts,
               values={}, flags=["FNF_TIMELINES"], template="casual")


def clawback_case(rng: random.Random) -> Row:
    """Joining-bonus clawback: the clause's figure, the pro-rata figure, no legal verdict (J04 pattern)."""
    bonus = _round_to(rng.uniform(50000, 500000), 5000)
    period = rng.choice([12, 12, 18, 24])
    served = rng.randint(2, period - 1)
    clause = rng.choice(["full", "pro_rata"])
    pr, _ = clawback(bonus, period, served)
    a = Answer(headline="")
    t = Trace(a)
    t.add(f"Months still to serve: {period} − {served} = {period - served}")
    x = t.times("Bonus × months still to serve", bonus, period - served, f"{period - served}")
    t.rounded(t.div(f"Pro-rata share over the {period}-month period", x, period), pr)
    if clause == "full":
        a.headline = (f"**The clause lets them demand the full {a.money(bonus)}, but whether all of it is enforceable is "
                      f"uncertain.** A pro-rata figure of {a.money(pr)} is a common negotiating point, not an entitlement.")
    else:
        a.headline = (f"**Under a pro-rata clause, about {a.money(pr)}: the share of {a.money(bonus)} for the "
                      f"{period - served} months you won't serve.**")
    a.table = [("Joining bonus", a.money(bonus)), ("Clawback period", f"{period} months"), ("Served", f"{served} months"),
               ("Pro-rata share", a.money(pr))]
    a.steps = [f"The clause says: {'recoverable in full' if clause == 'full' else 'recoverable pro-rata'} if you leave within "
               f"{period} months.",
               f"Pro-rata share: {a.money(bonus)} × {period - served}/{period} = {a.money(pr)}."]
    a.flags = ["Under Contract Act s.74 a court awards only reasonable compensation up to the amount in the clause, so a "
               "full recovery can be contested.",
               "Recovering it from your wages may not be an authorised deduction under Code on Wages s.18 (it isn't an "
               "advance), so don't accept a wage deduction without agreeing it in writing.",
               "The bonus was taxed as salary when paid; repaying it is unlikely to bring that tax back (S.S.N. Ravi v. ACIT, "
               "ITAT Chennai 2016). Get the treatment in writing."]
    a.missing = ["The exact clause wording, including whether they recover the gross bonus or the amount after TDS."]
    a.next_steps = ["Ask HR for the clause and their calculation in writing before paying anything.",
                    "Offer the pro-rata figure if the clause is ambiguous, and settle it as a separate payment."]
    facts = {"bonus": bonus, "period": period, "served": served}
    clause_txt = "recoverable in full" if clause == "full" else "recoverable pro-rata"
    prompt = compose(rng, ["", "Leaving early."],
                     [f"joining bonus {amount(bonus, rng)}, \"{clause_txt} if you leave within {period} months\"",
                      f"I've served {served} months", "they want it back"],
                     ["How much do I actually owe?", "Can they take all of it?", "What should I pay back?"], "casual")
    return Row(calc=t.lines, family="exit_clawback", scope="exit", prompt=prompt, answer=a, facts=facts,
               values={"pro_rata": pr}, flags=["CLAWBACK", "NO_LEGAL_VERDICT"], template="casual")
