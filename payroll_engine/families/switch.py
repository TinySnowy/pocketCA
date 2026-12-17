"""Mid-year job switch families (CLAUDE.md scope 1)."""
from __future__ import annotations

import random

from ..engine import (FY_MONTHS, STD_DED, r, bonus_tax_impact, form122_monthly_tds, mistake_std_ded_twice,
                      projected_tds_paid, two_employer_tax)
from ..prompts import (CITIES, COMPANIES, MONTH_FULL, PT_STATES, amount, breakup_text, compose, fy_month_year, span,
                       switch_date)
from ..render import Answer, rebate_line, slab_line
from ..trace import Trace, std_line
from . import Row

FORM_NAMES = "Form 130 (earlier Form 16)"


def _round_to(x: float, step: int) -> int:
    return int(round(x / step) * step)


def _sample_switch(rng: random.Random):
    k = rng.randint(2, 9)                       # new job starts in FY_MONTHS[k]: Jun..Jan
    old_m, new_m = FY_MONTHS[:k], FY_MONTHS[k:]
    old_monthly = _round_to(rng.uniform(45000, 220000), 500)
    new_monthly = _round_to(old_monthly * rng.uniform(1.0, 1.6), 1000)
    return old_m, new_m, old_monthly, new_monthly


def _setting(rng: random.Random) -> dict:
    """Realistic detail around the numbers: employer names and cities (not needed for the maths)."""
    c_old, c_new = rng.sample(COMPANIES, 2)
    city_old, city_new = rng.choice(CITIES), rng.choice(CITIES)
    return {"co_old": c_old, "co_new": c_new, "city_old": city_old, "city_new": city_new}


def _pt_flag(a: Answer, setting: dict, mentioned: bool) -> None:
    states = {s for _, s in (setting["city_old"], setting["city_new"])} & PT_STATES
    if mentioned and states:
        a.flags.append(f"Professional tax ({', '.join(sorted(states))}) isn't deductible under the new regime, "
                       "so it doesn't change this figure.")


def _why_gap(tds_old: int, tds_new: int, projected: bool, rng: random.Random) -> str:
    """Accurate one-line reason for the balance, from what each employer actually deducted."""
    if tds_old == 0 and tds_new == 0:
        return rng.choice(["Both employers saw salary under the ₹12L rebate line on their own and deducted nothing; "
                           "together you're well past it.",
                           "Neither employer deducted tax, because each one only saw its own salary, which was within "
                           "the ₹12L rebate. Combined, it isn't."])
    if tds_old == 0 or tds_new == 0:
        which = "old" if tds_old == 0 else "new"
        return (f"Your {which} employer saw only its own salary, which was within the ₹12L rebate, so it deducted "
                "nothing. At filing, both salaries are taxed together.")
    if projected:
        return ("Your old employer projected a full year's salary, so its TDS was higher than the tax on what it "
                "actually paid you. Your new employer saw only its own salary, though, and started from the lowest "
                "slabs, so together they still fell short of the tax on both salaries combined.")
    return rng.choice(["Each employer worked out tax on its own salary, starting from the lowest slabs and taking the "
                       "₹75,000 standard deduction separately. Combined, more of your income falls in higher slabs.",
                       "Both employers taxed their own salary as if it were your whole income, so each used the low "
                       "slabs and the standard deduction. At filing those apply only once."])


def two_employers(rng: random.Random) -> Row:
    """Each employer deducted TDS without seeing the other salary (no Form 122); what's due at filing.
    Variants: the old employer's TDS is on its own part-year salary, or projected as if you'd stay all
    year (with a break or pay cut this gives refunds); some prompts quote a friend's wrong figure."""
    old_m, new_m, old_monthly, new_monthly = _sample_switch(rng)
    projected = rng.random() < 0.5
    if projected and rng.random() < 0.5:
        gap = rng.randint(1, min(3, len(new_m) - 2))
        new_m = new_m[gap:]
        new_monthly = _round_to(old_monthly * rng.uniform(0.6, 1.1), 1000)
    old_sal, new_sal = old_monthly * len(old_m), new_monthly * len(new_m)
    tds_old = (projected_tds_paid(old_monthly, len(old_m))[0] if projected
               else two_employer_tax([old_sal], [0])[0]["tax"])
    tds = [tds_old, two_employer_tax([new_sal], [0])[0]["tax"]]
    d, _ = two_employer_tax([old_sal, new_sal], tds)
    bal = d["balance"]
    if bal == 0 and rng.random() < 0.8:   # keep "nothing due" rows to a small minority
        return two_employers(rng)
    friend = mistake_std_ded_twice([old_sal, new_sal], tds) if rng.random() < 0.3 else None
    if friend == bal:
        friend = None
    st = _setting(rng)

    a = Answer(headline="")
    if bal > 0:
        a.headline = (rng.choice([f"**You will owe about {a.money(bal)} at filing.**",
                                  f"**Expect a balance of about {a.money(bal)} to pay when you file.**",
                                  f"**About {a.money(bal)} more is due for the year.**"])
                      + "\n\n" + _why_gap(tds[0], tds[1], projected, rng))
    elif bal < 0:
        a.headline = (rng.choice([f"**You should get a refund of about {a.money(-bal)} when you file.**",
                                  f"**No demand: you're due a refund of about {a.money(-bal)}.**"])
                      + "\n\nYour old employer deducted TDS as if you'd stay all year, which was more than the tax on "
                        "what it actually paid you.")
    elif d["tax"] == 0 and d["taxable"] <= 400000:
        a.headline = ("**Nothing is due at filing: your combined taxable income falls in the nil slab (up to ₹4L), so the "
                      "year's tax is ₹0.**")
    elif d["tax"] == 0:
        a.headline = ("**Nothing is due at filing: your combined taxable income is within ₹12L, so the s.156 rebate "
                      "brings the year's tax to ₹0.**")
    else:
        a.headline = "**Nothing extra is due at filing: the TDS deducted matches your tax for the year.**"
    a.table = [(f"Salary, old employer ({span(old_m)})", a.money(old_sal)),
               (f"Salary, new employer ({span(new_m)})", a.money(new_sal)),
               ("Standard deduction (once)", a.money(STD_DED['new'], "−")),
               ("Taxable income", a.money(d["taxable"])),
               ("Tax incl. 4% cess", a.money(d["tax"])),
               ("TDS credited (both Form 130s)", a.money(d["tds_credited"], "−")),
               ("Refund" if bal < 0 else "Balance due", a.money(-bal if bal < 0 else bal))]
    a.steps = [f"Combine both salaries: {a.money(old_sal)} + {a.money(new_sal)} = {a.money(d['combined_salary'])}.",
               f"Subtract the ₹75,000 standard deduction once (new regime): {a.money(d['taxable'])}.",
               slab_line(a, d["taxable"], "new"),
               rebate_line(a, d["taxable"], d["parts"], "new")
               + f" Cess 4% = {a.money(d['parts']['cess'])}. **Total tax {a.money(d['tax'])}.**",
               f"Less TDS: {a.money(tds[0])} (old) + {a.money(tds[1])} (new) = {a.money(d['tds_credited'])}. "
               + (f"Refund {a.money(-bal)}." if bal < 0 else f"Balance {a.money(bal)}.")]
    flags = ["TDS_PROJECTED"] if projected else []
    if friend is not None:
        flags.append("USER_FIGURE_WRONG")
        a.flags.append(rng.choice([
            f"Your friend's {a.money(abs(friend))} is off: it subtracts the ₹75,000 standard deduction once per employer. "
            "It's allowed once a year, however many jobs you had.",
            f"The {a.money(abs(friend))} figure takes the standard deduction twice (once per job). It applies once a "
            "year, which is why the real number differs."]))
    if bal > 0:
        flags.append("STD_DED_ONCE")
        if not (projected and tds[0] > 0):
            a.flags.append(f"Each {FORM_NAMES} is right on its own; the gap only appears when the two incomes are combined.")
    if projected and tds[0] > 0:
        a.flags.append("Payroll projects your salary for the full year (s.392 average method), so a job you leave "
                       "mid-year tends to over-deduct.")
    if d["advance_tax_flag"]:
        flags.append("ADVANCE_TAX")
        a.flags.append("More than ₹10,000 is due after TDS, so the advance-tax rules apply; interest on the shortfall is "
                       "likely.")

    facts = {"switch_month": new_m[0], "old_salary": old_sal, "new_salary": new_sal, "tds_old": tds[0],
             "tds_new": tds[1], "regime": "new"}
    prompt, tpl, cities_shown = _two_employer_prompt(rng, facts, old_m, new_m, st)
    _pt_flag(a, st, cities_shown)
    if bal > 0:
        a.next_steps = [rng.choice(["Pay the balance as self-assessment tax before you file, and claim the TDS from both "
                                    "Form 130s in your return.",
                                    "Pay the balance (self-assessment tax) before filing your return; enter both "
                                    "employers' salary and TDS."])]
        if tpl not in ("form130_part_b", "ais"):   # certificates or the AIS mean the year is already over
            a.next_steps.append("If the tax year isn't over yet, give your new employer Form 122 (earlier Form 12B) with "
                                "your previous salary and TDS now, so the remaining months' TDS covers part of this.")
    elif bal < 0:
        a.next_steps = ["File your return with both Form 130s and claim the TDS from each; the refund comes after the "
                        "return is processed."]
    elif d["tds_credited"] > 0:
        a.next_steps = ["File your return with both Form 130s; claim the TDS from each."]
    else:
        a.next_steps = ["File your return with both Form 130s and both salaries; there's no TDS to claim and nothing to pay."]
    if friend is not None:
        facts["friend_figure"] = abs(friend)
        word = "refund" if friend < 0 else "to pay"
        prompt += " " + rng.choice([f"My friend worked it out as {amount(abs(friend), rng)} {word}.",
                                    f"(friend says {amount(abs(friend), rng)} {word}, is that right?)",
                                    f"An online calculator showed {amount(abs(friend), rng)} {word}."])
    t = Trace(a)
    comb = t.sum_("Combined salary", [old_sal, new_sal])
    tax = t.tax(std_line(t, comb))
    paid = t.sum_("TDS credited", tds)
    t.payable(t.minus("Tax − TDS (negative means refund)", tax, paid), bal)
    assert (comb, tax) == (d["combined_salary"], d["tax"])
    return Row(calc=t.lines, family="switch_projected_tds" if projected else "switch_two_employers", scope="switch", prompt=prompt,
               answer=a, facts=facts, values={"tax": d["tax"], "balance": bal, "taxable": d["taxable"]}, flags=flags,
               template=tpl)


def _tds_phrase(rng, tds_old, tds_new, hinglish=False):
    if tds_old == 0 and tds_new == 0:
        return "dono ne koi TDS nahi kaata" if hinglish else rng.choice(
            ["neither deducted any TDS", "TDS was zero at both", "no TDS from either"])
    if hinglish:
        return f"purani ne {amount(tds_old, rng)} TDS kaata, nayi ne {amount(tds_new, rng)}"
    return f"TDS: old {amount(tds_old, rng)}, new {amount(tds_new, rng)}"


def _two_employer_prompt(rng, f, old_m, new_m, st):
    """Returns (prompt, template, whether cities appear in it)."""
    tpl = rng.choice(["casual", "email", "form130_part_b", "ais", "hinglish"])
    o, n = amount(f["old_salary"], rng), amount(f["new_salary"], rng)
    to, tn = amount(f["tds_old"], rng), amount(f["tds_new"], rng)
    if tpl == "form130_part_b":
        rows = [f"Employer 1: {st['co_old']} | Period 01-04-2026 to end {old_m[-1]} | Salary u/s 15: {o} | Tax deducted: {to}",
                f"Employer 2: {st['co_new']} | Period from {fy_month_year(new_m[0])} to 31-03-2027 | Salary u/s 15: {n} | "
                f"Tax deducted: {tn}"]
        rng.shuffle(rows)
        head = rng.choice(["Part B summary from my two Form 130s:", "Copying from both TDS certificates (Form 130, earlier Form 16):",
                           "Two salary certificates this year:"])
        q = rng.choice(["Regime: new (default). Net payable or refund at ITR?", "I opted for the new regime. What's my final tax position?",
                        "new regime. balance tax?"])
        return "\n".join([head] + rows + [q]), tpl, False
    if tpl == "ais":
        rows = [f"{st['co_old']} | Salary (s.392) | Amount paid/credited {o} | TDS {to}",
                f"{st['co_new']} | Salary (s.392) | Amount paid/credited {n} | TDS {tn}"]
        rng.shuffle(rows)
        q = rng.choice([f"I joined {st['co_new']} on {switch_date(new_m[0], rng)}. New regime. What will I owe or get back?",
                        f"Switched to {st['co_new']} on {switch_date(new_m[0], rng)}, new regime. Is my TDS enough?"])
        if FY_MONTHS.index(new_m[0]) - FY_MONTHS.index(old_m[-1]) > 1:   # a break between jobs: say when the old one ended
            q = f"I left {st['co_old']} at the end of {MONTH_FULL[old_m[-1]]}. " + q
        return "\n".join([rng.choice(["My AIS shows:", "Form 26AS, TDS on salary:", "From the income-tax portal (AIS):"])]
                         + rows + [q]), tpl, False
    if tpl == "hinglish":
        clauses = [f"{MONTH_FULL[f['switch_month']]} mein nayi job join ki",
                   f"purani company ne {span(old_m)} ka {o} diya",
                   f"nayi company {span(new_m)} mein {n} degi",
                   _tds_phrase(rng, f["tds_old"], f["tds_new"], True),
                   rng.choice(["new regime hai", "regime new hi hai"])]
        return compose(rng, ["Yaar ek doubt hai.", "Bhai help.", ""], clauses,
                       ["ITR bharte waqt kitna aur dena padega?", "Kuch extra tax banega kya?", "Refund aayega ya payable?"],
                       "casual"), tpl, False
    with_cities = rng.random() < 0.5
    old_where = f" ({st['co_old']}, {st['city_old'][0]})" if with_cities else ""
    new_where = f" at {st['co_new']} in {st['city_new'][0]}" if with_cities else ""
    clauses = [f"changed jobs on {switch_date(f['switch_month'], rng)}{new_where}",
               f"earlier employer{old_where}: {o} for {span(old_m)}, TDS {to}",
               f"current employer: {n} for {span(new_m)}, TDS {tn}",
               rng.choice(["new regime", "on the new tax regime", "default (new) regime"])]
    qs = ["Will I owe anything when I file?", "How much is left to pay at ITR time?", "is there a tax demand coming?",
          "Do I need to pay extra tax for the year?", "what's my balance tax?"]
    return compose(rng, ["Quick tax question.", "", "Need help with my tax for TY 2026-27.", "Two Form 16s this year."],
                   clauses, qs, "email" if tpl == "email" else "casual"), tpl, with_cities


def old_regime_switch(rng: random.Random) -> Row:
    """Two employers, the user is on the old regime with 80C investments; compare with the new regime."""
    old_m, new_m, om, nm = _sample_switch(rng)
    old_sal, new_sal = om * len(old_m), nm * len(new_m)
    tds = [two_employer_tax([old_sal], [0], "old")[0]["tax"], two_employer_tax([new_sal], [0], "old")[0]["tax"]]
    sec80c = _round_to(rng.uniform(40000, 250000), 5000)
    do, _ = two_employer_tax([old_sal, new_sal], tds, "old", sec80c=sec80c)
    dn, _ = two_employer_tax([old_sal, new_sal], tds, "new")
    st = _setting(rng)
    a = Answer(headline="")
    pos = (f"{a.money(do['balance'])} to pay" if do["balance"] > 0 else
           f"a refund of {a.money(-do['balance'])}" if do["balance"] < 0 else "nothing to pay")
    a.headline = f"**On the old regime you'll have {pos} at filing.**"
    better_new = dn["tax"] < do["tax"]
    pos_new = (f"a refund of {a.money(-dn['balance'])}" if dn["balance"] < 0 else
               f"{a.money(dn['balance'])} to pay" if dn["balance"] > 0 else "nothing to pay")
    a.headline += (f" Switching to the new regime at filing would leave you with {pos_new} instead: its tax for the year "
                   f"is {a.money(dn['tax'])} against {a.money(do['tax'])}." if better_new else
                   f" The old regime is the better choice for you ({a.money(do['tax'])} vs {a.money(dn['tax'])} under the new one).")
    a.table_head = ("Item", "Old regime", "New regime")
    a.table = [("Combined salary", a.money(do["combined_salary"]), a.money(dn["combined_salary"])),
               ("Standard deduction (once)", a.money(STD_DED["old"], "−"), a.money(STD_DED["new"], "−")),
               ("s.123 deduction (earlier 80C)", a.money(do["ded_80c"], "−"), "not allowed"),
               ("Taxable income", a.money(do["taxable"]), a.money(dn["taxable"])),
               ("Tax incl. 4% cess", a.money(do["tax"]), a.money(dn["tax"])),
               ("TDS credited", a.money(do["tds_credited"], "−"), a.money(dn["tds_credited"], "−")),
               ("Balance", a.money(do["balance"]), a.money(dn["balance"]))]
    a.steps = [f"Combine both salaries: {a.money(old_sal)} + {a.money(new_sal)} = {a.money(do['combined_salary'])}.",
               f"Old regime: less ₹50,000 standard deduction once and the s.123 deduction (earlier 80C) of {a.money(sec80c)}"
               + (f", capped at ₹1,50,000" if sec80c > 150000 else "") + f" → taxable {a.money(do['taxable'])}.",
               f"Old slabs (2.5–5L @5%, 5–10L @20%, above 10L @30%) with 4% cess → {a.money(do['tax'])}.",
               f"New regime for comparison: less ₹75,000 → {a.money(dn['taxable'])} → {a.money(dn['tax'])} with cess.",
               f"Both employers' TDS together: {a.money(do['tds_credited'])}."]
    a.flags = ["Each employer applied the standard deduction separately; at filing it's allowed once.",
               "A salaried person can pick either regime in the return (s.202(4)(b)), whatever the employers used for TDS."]
    if sec80c > 150000:
        a.flags.append(f"Only ₹1,50,000 of your {a.money(sec80c)} investments counts under the s.123 cap (earlier 80C).")
    a.next_steps = ([("File under the new regime and claim both employers' TDS.")] if better_new else
                    ["File under the old regime (choose it in the return, s.202(4)(b)), claiming your s.123 investments "
                     "and both employers' TDS.", "Keep proof of the investments in case the return is questioned."])
    facts = {"switch_month": new_m[0], "old_salary": old_sal, "new_salary": new_sal, "tds_old": tds[0], "tds_new": tds[1],
             "sec80c": sec80c}
    clauses = [f"switched on {switch_date(new_m[0], rng)} from {st['co_old']} to {st['co_new']}",
               f"salary there {amount(old_sal, rng)} with {amount(tds[0], rng)} TDS",
               f"here {amount(new_sal, rng)} till March, TDS {amount(tds[1], rng)}",
               rng.choice(["I'm on the old regime", "chose old regime both places"]),
               rng.choice([f"80C investments {amount(sec80c, rng)} (PPF + ELSS + EPF)",
                           f"PF plus ELSS comes to {amount(sec80c, rng)} for the year"]),
               "didn't submit proofs to either employer"]
    prompt = compose(rng, ["", "ITR planning."], clauses,
                     ["What will I owe at filing?", "Should I stay on the old regime?", "balance tax and which regime is better?"],
                     rng.choice(["casual", "email"]))
    t = Trace(a)
    comb = t.sum_("Combined salary", [old_sal, new_sal])
    x = t.minus("Old regime: less ₹50,000 standard deduction", comb, 50000)
    t.add(f"Old regime: s.123 deduction (earlier 80C) {t.m(sec80c)} → allowed {t.m(do['ded_80c'])} (cap ₹1,50,000)")
    to_ = t.tax(t.minus("Old regime taxable", x, do["ded_80c"]), "old", "Old regime:")
    tn_ = t.tax(t.minus("New regime: less ₹75,000 standard deduction", comb, 75000), "new", "New regime:")
    paid = t.sum_("TDS credited", tds)
    t.payable(t.minus("Old regime balance (negative means refund)", to_, paid), do["balance"], "Old regime: ")
    t.payable(t.minus("New regime balance (negative means refund)", tn_, paid), dn["balance"], "New regime: ")
    return Row(calc=t.lines, family="switch_old_regime", scope="switch", prompt=prompt, answer=a, facts=facts,
               values={"balance_old": do["balance"], "tax_old": do["tax"], "tax_new": dn["tax"]},
               flags=["REGIME_CHOICE"], template="casual")


def form122(rng: random.Random) -> Row:
    """New employer's monthly TDS once previous salary is declared in Form 122 (S04 pattern)."""
    old_m, new_m, old_monthly, new_monthly = _sample_switch(rng)
    prev_sal = old_monthly * len(old_m)
    # payroll projects a full year at the old salary; TDS already deposited can't be undone on exit
    prev_tds = projected_tds_paid(old_monthly, len(old_m))[0]
    d, _ = form122_monthly_tds(prev_sal, prev_tds, new_monthly, len(new_m))
    if d["monthly_tds_declared"] == 0 and rng.random() < 0.8:   # "no TDS needed" rows: keep a small minority
        return form122(rng)
    st = _setting(rng)

    a = Answer(headline="")
    if d["monthly_tds_declared"]:
        a.headline = rng.choice([
            f"**Your new employer should deduct about {a.money(d['monthly_tds_declared'])} a month ({span(new_m)}) once you "
            "submit Form 122.**",
            f"**Expect TDS of about {a.money(d['monthly_tds_declared'])} a month from {MONTH_FULL[new_m[0]]} to March, "
            "after you declare your previous salary.**"])
    elif d["annual_tax"] == 0:
        a.headline = ("**No TDS is needed for the rest of the year: your total income stays within the ₹12L rebate, "
                      "so the year's tax is ₹0.**")
    else:
        a.headline = ("**No TDS is needed for the rest of the year: your previous employer's TDS already covers the "
                      "year's tax.**")
    a.table = [(f"Previous salary (Apr–{old_m[-1]})", a.money(prev_sal)),
               (f"New salary ({a.money(new_monthly)} × {len(new_m)})", a.money(new_monthly * len(new_m))),
               ("Standard deduction (once)", a.money(STD_DED['new'], "−")),
               ("Taxable income", a.money(d["taxable"])),
               ("Annual tax incl. cess", a.money(d["annual_tax"])),
               ("TDS by previous employer", a.money(prev_tds, "−"))]
    ti = two_employer_tax([d["projected_total_salary"]], [0])[0]
    a.steps = [f"Projected salary for the year: {a.money(prev_sal)} + {a.money(new_monthly)} × {len(new_m)} = "
               f"{a.money(d['projected_total_salary'])}.",
               f"Subtract the ₹75,000 standard deduction once: {a.money(d['taxable'])}.",
               slab_line(a, d["taxable"], "new"),
               rebate_line(a, d["taxable"], ti["parts"], "new") + f" With 4% cess: **{a.money(d['annual_tax'])}**.",
               f"s.392 average method: ({a.money(d['annual_tax'])} − {a.money(prev_tds)} already deducted) ÷ "
               f"{len(new_m)} months = **{a.money(d['monthly_tds_declared'])}**."]
    flags = ["FORM122"]
    a.flags.append("Form 122 (earlier Form 12B, s.392(4)(a)) tells your new employer your previous salary and TDS, so it "
                   "can work out TDS on the whole year's income.")
    if d["shortfall_if_undeclared"] > 0:
        flags.append("FORM122_SHORTFALL")
        a.flags.append(f"Without Form 122 the new employer would deduct only {a.money(d['monthly_tds_undeclared'])} a month "
                       f"on its own salary, leaving about {a.money(d['shortfall_if_undeclared'])} to pay at filing.")
    a.flags.append("Payroll may round or adjust in later months (s.392(5)(c)); the figure uses the average method.")
    a.next_steps = [rng.choice(["Submit Form 122 with the previous employer's salary and TDS (from their payslips or Form "
                                "130) in your first month.",
                                "Send payroll Form 122 now, with your last employer's salary and TDS figures."]),
                    (f"Check that the next payslip shows TDS of about {a.money(d['monthly_tds_declared'])}."
                     if d["monthly_tds_declared"] else "Check that payroll isn't deducting TDS on top: it should be nil.")]
    facts = {"switch_month": new_m[0], "prev_salary": prev_sal, "prev_tds": prev_tds, "new_monthly": new_monthly,
             "regime": "new"}
    tpl = rng.choice(["casual", "email", "hinglish"])
    ps = amount(prev_sal, rng)
    pt = amount(prev_tds, rng)
    if tpl == "hinglish":
        nm = amount(new_monthly, rng, ("inr", "plain", "k", "lakh"))
        clauses = [f"{MONTH_FULL[new_m[0]]} se nayi company mein hoon, salary {nm} mahina",
                   f"pichli company se {span(old_m)} mein {ps} mila",
                   f"wahan {pt} TDS kata" if prev_tds else "wahan TDS zero tha",
                   "new regime"]
        prompt = compose(rng, ["HR ne Form 12B/122 maanga hai.", ""], clauses,
                         ["Ab har mahine kitna TDS katna chahiye?", "Monthly TDS kitna hoga?"], "casual")
    else:
        pay = (breakup_text(new_monthly, rng) if rng.random() < 0.5
               else f"new monthly gross {amount(new_monthly, rng, ('inr', 'plain', 'k', 'lakh'))}")
        clauses = [f"started at {st['co_new']} on {switch_date(new_m[0], rng)}", pay,
                   f"{st['co_old']} paid me {ps} for {span(old_m)}",
                   (f"{pt} TDS was cut there" if prev_tds else "zero TDS was cut there"),
                   rng.choice(["new regime", "I'm on the new regime"])]
        prompt = compose(rng, ["Payroll asked me to declare my previous salary.", "",
                               "Filling the previous-employer form (12B, now 122)."],
                         clauses, ["What monthly TDS should I expect from now till March?",
                                   "how much TDS per month after declaring it?", "What will they deduct each month?"],
                         "email" if tpl == "email" else "casual")
    t = Trace(a)
    t.months(f"New job, from {new_m[0]}", new_m)
    ns = t.times("New salary", new_monthly, len(new_m), f"{len(new_m)} months")
    tax = t.tax(std_line(t, t.sum_("Projected salary for the year", [prev_sal, ns])))
    rem = t.minus("Still to deduct after previous TDS", tax, prev_tds)
    if rem > 0:
        t.rounded(t.div(f"Per month over {len(new_m)} months", rem, len(new_m)), d["monthly_tds_declared"])
    else:
        t.add("The year's tax is ₹0, so there's nothing to deduct each month." if d["annual_tax"] == 0 else
              "Previous TDS already covers the year's tax: nothing more to deduct each month.")
    if d["shortfall_if_undeclared"] > 0:   # the flag quotes this counterfactual, so work it out too
        n = len(new_m)
        t.add("Without Form 122 the new employer taxes its own salary as if it were the whole year's income:")
        alone = t.tax(t.minus("Without Form 122: new salary less standard deduction", ns, STD_DED["new"]),
                      label="Without Form 122:")
        u = t.rounded(t.div(f"Without Form 122: per month over {n} months", alone, n), d["monthly_tds_undeclared"])
        tot = t.times("Without Form 122: TDS here for the year", u, n, f"{n} months")
        assert r(tot) == d["undeclared_total"]
        t.payable(t.minus("Without Form 122: left to pay at filing", rem, tot), d["shortfall_if_undeclared"],
                  "Without Form 122: ")
    return Row(calc=t.lines, family="switch_form122", scope="switch", prompt=prompt, answer=a, facts=facts,
               values={"monthly_tds": d["monthly_tds_declared"], "annual_tax": d["annual_tax"]}, flags=flags,
               template=tpl)


def bonus_near_rebate(rng: random.Random) -> Row:
    """A bonus or arrears pushes taxable income past ₹12L: the jump from nil tax, with marginal relief."""
    monthly = _round_to(rng.uniform(70000, 105000), 500)
    salary = monthly * 12
    bonus = _round_to(rng.uniform(50000, 400000), 5000)
    kind = rng.choice(["performance bonus", "annual bonus", "arrears", "joining bonus", "retention bonus"])
    d = bonus_tax_impact(salary, bonus)
    if d["taxable_without"] > 1200000 or d["taxable_with"] <= 1200000:
        return bonus_near_rebate(rng)
    relief = bool(d["parts_with"]["rebate"])
    a = Answer(headline="")
    a.headline = (rng.choice([f"**The {kind} takes your tax for the year from {a.money(d['tax_without'])} to "
                              f"{a.money(d['tax_with'])}, so it costs about {a.money(d['extra_tax'])} in tax.**",
                              f"**About {a.money(d['extra_tax'])} of tax: the {kind} lifts your year's tax from "
                              f"{a.money(d['tax_without'])} to {a.money(d['tax_with'])}.**"])
                  + ("\n\nWithout it you were inside the ₹12L rebate; with it you cross the line, and marginal relief "
                     "softens the jump." if relief else
                     "\n\nYou're past the point where marginal relief helps, so the full slab tax applies."))
    a.table = [("Salary", a.money(salary)), (f"{kind.capitalize()}", a.money(bonus)),
               ("Taxable without / with it", f"{a.money(d['taxable_without'])} / {a.money(d['taxable_with'])}"),
               ("Tax without / with it", f"{a.money(d['tax_without'])} / {a.money(d['tax_with'])}"),
               ("Extra tax", a.money(d["extra_tax"]))]
    a.steps = [f"Without it: {a.money(salary)} − ₹75,000 = {a.money(d['taxable_without'])}, within ₹12,00,000, so the s.156 "
               "rebate makes the tax nil." if d["tax_without"] == 0 else
               f"Without it: {a.money(salary)} − ₹75,000 = {a.money(d['taxable_without'])} → tax {a.money(d['tax_without'])}.",
               f"With it: {a.money(salary)} + {a.money(bonus)} − ₹75,000 = {a.money(d['taxable_with'])}.",
               slab_line(a, d["taxable_with"], "new"),
               rebate_line(a, d["taxable_with"], d["parts_with"], "new")
               + f" With 4% cess: **{a.money(d['tax_with'])}**."]
    word = "arrears" if kind == "arrears" else "bonus"
    a.flags = [rng.choice([f"When the {word} is paid, payroll recalculates the year's tax and usually deducts the extra "
                           "that month or over the remaining months, so a jump in TDS is expected, not an error.",
                           f"Payroll recalculates the full year when the {word} is paid, so most of the year's tax is "
                           "deducted in that one month. That spike is normal."]),
               f"The {kind} is taxed as salary in the year it's paid (charged under s.15; s.16 counts it as salary)."]
    if kind == "arrears":
        a.flags.append("If the arrears relate to earlier years, you can claim relief that spreads them back over those "
                       "years (s.157; claim it in Form 39, earlier Form 10E).")
    a.next_steps = ["Check that the TDS for the year adds up to the tax above: any shortfall is due at filing, and any "
                    "excess comes back as a refund."]
    facts = {"monthly": monthly, "bonus": bonus}
    tpl = rng.choice(["casual", "email", "hinglish"])
    city = rng.choice(CITIES)[0]
    if tpl == "hinglish":
        prompt = compose(rng, ["", "Yaar ye kya hua."], [f"salary {amount(monthly, rng)} mahina", f"{amount(bonus, rng)} {kind} mila",
                                                       "new regime", "pehle TDS zero tha, ab bahut kat gaya"],
                         ["Kitna tax lagega is bonus pe?", "ye sahi hai kya?"], "casual")
    else:
        pay = breakup_text(monthly, rng) if rng.random() < 0.4 else f"monthly gross {amount(monthly, rng)}"
        prompt = compose(rng, ["", "Payslip shock.", f"Working in {city}."],
                         [pay, f"got {amount(bonus, rng)} as {kind}", "new regime",
                          rng.choice(["TDS was nil until now", "no tax was cut before this"])],
                         ["How much tax does the bonus cost me?", "why is my TDS suddenly so high?", "Total tax for the year now?"],
                         "email" if tpl == "email" else "casual")
    t = Trace(a)
    sal = t.times("Salary for the year", monthly, 12, "12")
    t0 = t.tax(std_line(t, sal), label=f"Without the {word}:")
    t1 = t.tax(std_line(t, t.sum_(f"Salary plus {word}", [sal, bonus])), label=f"With the {word}:")
    t.minus(f"Extra tax from the {word}", t1, t0)
    assert (t0, t1) == (d["tax_without"], d["tax_with"])
    return Row(calc=t.lines, family="switch_bonus_near_12L", scope="switch", prompt=prompt, answer=a, facts=facts,
               values={"tax_without": d["tax_without"], "tax_with": d["tax_with"], "extra_tax": d["extra_tax"]},
               flags=["REBATE_EDGE"], template=tpl)
