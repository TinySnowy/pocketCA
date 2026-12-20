"""Full-and-final settlement and exit families (CLAUDE.md scope 2)."""
from __future__ import annotations

import random
from datetime import date, timedelta

from ..engine import (code_wages_detail, deduction_cap_detail, fnf_statement, gratuity_detail, gratuity_flags,
                      leave_encashment, notice_recovery, retrenchment, service_between, statutory_bonus)
from ..prompts import COMPANIES, amount, compose, fmt_date
from ..render import Answer
from ..trace import Trace, std_line
from . import Row

GRATUITY_FLAG_TEXT = {
    "GRATUITY_240_DAY_LIKELY": (
        "s.54 Code on Social Security deems a year of continuous service at 240 days worked (190 in a 5-day week). "
        "High Courts have applied this to service of 4 years 9 months and more, so you may well be eligible: "
        "contested, and not yet tested under the Code."),
    "GRATUITY_190_DAY_ARGUABLE": (
        "In an office with this work week, the s.54 deeming rule (190 days in a 5-day week, 240 in a 6-day week) "
        "could reach 5 years if paid weekly offs count as days worked. That reading is untested; raise it, don't rely on it."),
    "GRATUITY_190_DAY_ASK_WEEK": (
        "Under s.54 a year can count at 190 days worked in a 5-day-week office (240 in a 6-day week), so whether "
        "your office works 5 or 6 days a week matters; see Missing facts."),
}
# s.18 lists authorised deductions; whether contractual notice recovery is one of them is not settled.
S18_FLAG = ("The 50% cap covers authorised deductions only (Code on Wages s.18(2), which includes advances and overpaid "
            "wages). Notice-pay recovery isn't on that list, so it can't be deducted from wages at all.")


def _ymd(y: int, m: int, d: int = 0) -> str:
    parts = ([f"{y} year{'s' if y != 1 else ''}"] if y else []) + ([f"{m} month{'s' if m != 1 else ''}"] if m else [])
    if d:
        parts.append(f"{d} day{'s' if d != 1 else ''}")
    return " ".join(parts) or "0 months"


def _lwd(rng: random.Random) -> date:
    """A last working day inside Tax Year 2026-27."""
    return date(2026, 5, 1) + timedelta(days=rng.randint(0, 320))


def _doj_for(lwd: date, y: int, m: int, rng: random.Random) -> date:
    """A joining date giving roughly y years m months of service up to lwd (days vary)."""
    total = lwd.year * 12 + (lwd.month - 1) - (y * 12 + m)
    return date(total // 12, total % 12 + 1, rng.randint(1, 28))


def _service(rng, kind):
    if kind == "boundary":
        return 4, rng.choice([6, 7, 7, 8, 9, 10, 11])
    if kind == "round_up":
        return rng.randint(5, 14), rng.choice([6, 7])
    return rng.randint(5, 25), rng.randint(0, 11)


def gratuity_case(rng: random.Random) -> Row:
    """Permanent gratuity at boundaries, fixed-term, the 50% wage test and the ₹20L cap.
    About a third of prompts give joining and leaving dates instead of a service length."""
    kind = rng.choice(["boundary", "round_up", "fixed_term", "addback", "long"])
    fixed = kind == "fixed_term"
    y, m = (rng.choice([(0, 11), (1, 0), (1, 5), (1, 8), (2, 7), (3, 2)]) if fixed else _service(rng, kind))
    d = 0
    use_dates = not fixed and rng.random() < 0.35
    if use_dates:
        lwd = _lwd(rng)
        doj = _doj_for(lwd, y, m, rng)
        y, m, d = service_between(doj, lwd)
    basic = int(round(rng.uniform(20000, 150000 if kind != "long" else 500000) / 500) * 500)
    # mostly below 50% (an add-back happens), sometimes above (the test passes and nothing is added)
    total = (int(round(basic / (rng.uniform(0.28, 0.48) if rng.random() < 0.7 else rng.uniform(0.5, 0.7)) / 1000) * 1000)
             if kind == "addback" else None)
    week = rng.choice([None, 5, 6]) if y == 4 and m in (7, 8) and not fixed else None

    a = Answer(headline="")
    flags, steps = [], []
    wages = basic
    if total:
        cw = code_wages_detail(basic, 0, total - basic)
        wages = cw["wages"]
        if cw["add_back"]:
            flags.append("WAGES_50PCT_ADDBACK")
            steps.append(f"Labour Code wages (s.2(y) Code on Wages): allowances of {a.money(cw['exclusions'])} are more than "
                         f"50% of your total pay ({a.money(cw['limit'])}), so {a.money(cw['add_back'])} is added back. "
                         f"Gratuity wages = {a.money(wages)}, not the basic of {a.money(basic)}.")
        else:
            steps.append(f"Labour Code 50% test: allowances of {a.money(cw['exclusions'])} are within 50% of your total pay "
                         f"({a.money(cw['limit'])}), so nothing is added back. Gratuity wages = basic, {a.money(basic)}.")
    gd = gratuity_detail(wages, y, m, fixed_term=fixed, days=d)
    amt, n, eligible = gd["amount"], gd["counted_years"], gd["eligible"]
    gflags = gratuity_flags(y, m, fixed_term=fixed, week_days=week)
    flags += gflags
    deemed = gratuity_detail(wages, 5, 0)["amount"] if gflags else None

    if eligible:
        a.headline = rng.choice([f"**Your gratuity is {a.money(amt)}.**", f"**You should get {a.money(amt)} as gratuity.**",
                                 f"**Gratuity due: {a.money(amt)}.**"])
    elif "GRATUITY_240_DAY_LIKELY" in gflags:
        a.headline = (f"**₹0 on a plain reading of the 5-year rule, but you are likely eligible under the 240-day rule: "
                      f"about {a.money(deemed)} if it applies.** This is contested, so expect to argue it.")
    elif "GRATUITY_190_DAY_ARGUABLE" in gflags:
        a.headline = (f"**Not eligible on the plain 5-year rule, so ₹0 by default.** An untested reading of the 190/240-day "
                      f"rule could make it about {a.money(deemed)}.")
    elif "GRATUITY_190_DAY_ASK_WEEK" in gflags:
        a.headline = ("**Not eligible on the plain 5-year rule, so ₹0 by default. But your work week could change this: "
                      f"tell me whether your office works 5 or 6 days a week.** If the 190-day reading applies, it would be "
                      f"about {a.money(deemed)}.")
    else:
        a.headline = rng.choice(["**You are not yet eligible for gratuity, so it is ₹0 for now.**",
                                 "**No gratuity is due yet: you're short of the qualifying service.**"])

    rule = "fixed-term: 1 year under s.53(1) and the 2026 Central Rules" if fixed else "5 years of continuous service (s.53(1))"
    svc = _ymd(y, m, d)
    if use_dates:
        steps.insert(0, f"Service from {doj.strftime('%d %b %Y')} to {lwd.strftime('%d %b %Y')} (last day counted): {svc}.")
    steps.append(f"Eligibility: {rule}: " + ("met." if eligible else f"not met on a plain reading ({svc})."))
    if deemed:
        steps.append(f"If the service is deemed 5 years: {a.money(wages)} × 15/26 × 5 = {a.money(deemed)}.")
    if eligible:
        part = _ymd(0, m, d)
        if n > y:
            why = f"{y} completed + 1, because the part year of {part} is more than six months"
        elif m or d:
            why = f"the part year of {part} isn't more than six months, so it doesn't count"
        else:
            why = "exactly whole years"
        steps.append(f"Counted years: {n} ({why}; s.53).")
        steps.append(f"{a.money(wages)} × 15/26 × {n} = {a.money(gd['raw'])}" + (" → capped at ₹20,00,000." if gd["capped"] else "."))
        if gd["capped"]:
            flags.append("GRATUITY_CAP")
    a.steps = steps
    a.table = [("Gratuity wages (monthly)", a.money(wages)), ("Service", svc),
               ("Counted years", str(n) if eligible else "0 on a plain reading" + (" (5 if deemed)" if deemed else "")),
               ("Gratuity" if eligible or not deemed else "Gratuity, plain reading", a.money(amt))]
    if deemed:
        a.table.append(("Gratuity if the fifth year is deemed complete", a.money(deemed)))
    for f in gflags:
        a.flags.append(GRATUITY_FLAG_TEXT[f])
    if fixed and not eligible:
        a.flags.append("The 1-year minimum for fixed-term staff comes from the 2026 Central Rules. Some argue a rule "
                       "can't add a condition the Code lacks, so it could be challenged, but employers will follow the Rules.")
    if fixed and eligible:
        a.flags.append("Fixed-term gratuity (Rule 33 of the 2026 Central Rules): after at least a year, a part year of six "
                       "months or more counts as a full year.")
        if y < 5:
            a.flags.append("This assumes your fixed term ran its course. If you resign before the term ends, the 5-year "
                           "rule may apply instead; that point is unsettled.")
    if eligible:
        a.flags.append(rng.choice(["Payable within 30 days of becoming due, with interest if late.",
                                   "It's due within 30 days of your exit; late payment carries interest."]))
        a.flags.append("Gratuity is tax-exempt up to ₹20,00,000, a lifetime limit across all your employers.")
    if gd["capped"]:
        a.flags.append("Statutory gratuity is capped at ₹20,00,000; a company scheme can pay more.")
    if not total and not fixed and (eligible or deemed):
        a.flags.append("If your allowances are more than half your total pay, the Labour Code adds the excess back to "
                       "wages and the gratuity rises; I've used basic+DA as given.")
    a.missing = (["Whether your office works 5 or 6 days a week: in a 5-day week, 4 years 7 months is arguably enough "
                  "if paid weekly offs count."] if "GRATUITY_190_DAY_ASK_WEEK" in gflags else [])
    a.next_steps = ([rng.choice(["Ask HR for the gratuity calculation in writing with your full and final settlement; if "
                                 "refused, approach the labour authority.",
                                 "Check the gratuity line in your F&F against this; if it's short, write to HR, then the "
                                 "labour authority."])]
                    if eligible else
                    ([f"Ask HR how they count the days you worked in your fifth year (your office works a {week}-day "
                      "week), and keep your joining and relieving letters."] if week else
                     ["Ask HR how they count service and your work week, and keep your joining and relieving letters."]))

    facts = {"basic": basic, "total_pay": total, "years": y, "months": m, "fixed_term": fixed, "week_days": week}
    emp = "fixed-term contract" if fixed else rng.choice(["permanent", "full-time permanent"])
    tpl = rng.choice(["casual", "email", "hinglish", "letter"]) if use_dates else rng.choice(["casual", "email", "hinglish"])
    pay_en = (f"basic {amount(basic, rng)} out of total monthly pay {amount(total, rng)}" if total
              else rng.choice([f"last drawn basic+DA {amount(basic, rng)}/month", f"basic {amount(basic, rng)} a month"]))
    when = (f"joined {fmt_date(doj, rng)}, last day {fmt_date(lwd, rng)}" if use_dates
            else f"{rng.choice(['leaving', 'last day is coming up', 'putting in my papers'])} after {svc}")
    if tpl == "letter":
        lines = [f"Employer: {rng.choice(COMPANIES)}", f"Date of joining: {fmt_date(doj, rng)}",
                 f"Last working day: {fmt_date(lwd, rng)}", f"Employment type: {emp}",
                 (f"Basic: {amount(basic, rng)} | Gross: {amount(total, rng)}" if total else f"Basic + DA: {amount(basic, rng)}")]
        if week:
            lines.append(f"Work week: {week} days")
        prompt = "\n".join([rng.choice(["From my relieving letter:", "HR exit summary:"])] + lines +
                           [rng.choice(["How much gratuity should I get?", "Gratuity in F&F is shown as nil. Is that right?"])])
    elif tpl == "hinglish":
        clauses = [(f"{fmt_date(doj, rng)} ko join kiya, {fmt_date(lwd, rng)} last day" if use_dates
                    else f"{svc} ho gaye company mein"), f"{emp} hoon",
                   (f"basic {amount(basic, rng)} aur total salary {amount(total, rng)} mahina" if total
                    else f"basic+DA {amount(basic, rng)} mahina")]
        if week:
            clauses.append(f"office {week} din ka hai")
        prompt = compose(rng, ["Resign kar raha hoon.", "Last day aa raha hai.", ""], clauses,
                         ["Gratuity milegi kya? Kitni?", "gratuity ka hisaab bata do", "Kitni gratuity banti hai?"], "casual")
    else:
        clauses = [when, f"{emp} employee", pay_en]
        if week:
            clauses.append(f"we work a {week}-day week")
        prompt = compose(rng, ["Gratuity question.", "", "Need to check my exit dues.", "Exit formalities going on."], clauses,
                         ["Am I eligible for gratuity, and how much?", "how much gratuity should HR pay?",
                          "Is gratuity due under the new Labour Codes? Amount?", "what's my gratuity?"],
                         "email" if tpl == "email" else "casual")
    t = Trace(a)
    n_t = t.service(y, m, d, doj if use_dates else None, lwd if use_dates else None, min_years=1 if fixed else 5,
                    rule=("fixed-term, Rule 33 of the 2026 Central Rules" if fixed else
                          "permanent, Code on Social Security s.53(1), in force since 21 Nov 2025"), fixed_term=fixed)
    assert n_t == (n if eligible else 0), (n_t, n, eligible)
    if total:
        t.add("Labour Code wage rule (Code on Wages, in force since 21 Nov 2025): allowances above 50% of total pay "
              "are added back to wages")
        excl = t.minus("Allowances: total pay − basic", total, basic)
        lim = t.times("50% of total pay", total, 0.5, "50%")
        if cw["add_back"]:
            ab = t.minus("Add-back: allowances − 50% limit", excl, lim)
            t.rounded(t.sum_("Gratuity wages: basic + add-back", [basic, ab]), wages)
        else:
            t.add(f"Allowances {t.m(excl)} ≤ {t.m(lim)}: no add-back, so gratuity wages = basic {t.m(basic)}")
    # the s.54 240-day (190 in a 5-day week) test written out per case, mirroring gratuity_flags, so the model learns
    # when the deemed figure applies instead of offering it at every 4-year service
    fifth = f"Fifth year: {_ymd(0, m, d)} worked"
    if eligible:
        t.gratuity(wages, n, amt)
    elif deemed:
        if "GRATUITY_240_DAY_LIKELY" in gflags:
            t.add(f"{fifth}; from about 4 years 9 months the s.54 240-day reading (190 in a 5-day week) is likely to "
                  "deem the fifth year complete (contested); if it does:")
        elif "GRATUITY_190_DAY_ASK_WEEK" in gflags:
            t.add(f"{fifth}; whether that reaches 190 days depends on a 5- or 6-day week, which isn't given; "
                  "if the s.54 reading deems the fifth year complete:")
        else:
            t.add(f"{fifth} in a {week}-day week; counting paid weekly offs, the s.54 reading could arguably reach "
                  f"{190 if week and week <= 5 else 240} days (untested); if it deems the fifth year complete:")
        t.gratuity(wages, 5, deemed, "If deemed 5 years")
    else:
        if not fixed and y == 4:
            t.add(f"{fifth}" + (f" in a {week}-day week, short of the 240 days the s.54 reading needs" if week
                                else "; the s.54 240-day reading is only arguable from 4 years 7 months")
                  + ", so it doesn't apply")
        t.add("So gratuity is ₹0.")
    return Row(calc=t.lines, family=f"gratuity_{kind}", scope="exit", prompt=prompt, answer=a, facts=facts,
               values={"gratuity": amt, "counted_years": n if eligible else 0}, flags=flags,
               dropped=["week_days"] if "GRATUITY_190_DAY_ASK_WEEK" in gflags else [], template=tpl)


def fnf(rng: random.Random) -> Row:
    """Full F&F: gratuity, leave encashment, notice recovery; gratuity shown separately (legal-check Q2)."""
    basic = int(round(rng.uniform(30000, 150000) / 1000) * 1000)
    gross = int(round(basic / rng.uniform(0.5, 0.7) / 1000) * 1000)   # basic ≥ 50%: no add-back
    use_dates = rng.random() < 0.4
    if use_dates:
        lwd = _lwd(rng)
        doj = _doj_for(lwd, rng.randint(5, 12), rng.randint(0, 11), rng)
        y, m, d = service_between(doj, lwd)
    else:
        y, m, d = rng.randint(5, 12), rng.randint(0, 11), 0
    leave_days = rng.randint(5, 45)
    notice, served = rng.choice([(30, 15), (60, 30), (60, 45), (90, 30), (90, 60)])
    short = notice - served
    rec_base = rng.choice(["gross", "basic"])
    gd = gratuity_detail(basic, y, m, days=d)
    if not gd["eligible"]:   # dates can land just under 5 years; this family is for eligible exits
        return fnf(rng)
    g = gd["amount"]
    lv, _ = leave_encashment(basic, leave_days)
    nr, _ = notice_recovery(gross if rec_base == "gross" else basic, short)
    fs, _ = fnf_statement(g, lv, nr)
    n = gd["counted_years"]

    a = Answer(headline="")
    if fs["net_excluding_gratuity"] >= 0:
        a.headline = rng.choice([
            f"**You should receive gratuity of {a.money(g)}, plus {a.money(fs['net_excluding_gratuity'])} if HR nets its "
            f"notice claim against your {a.money(lv)} leave encashment.** Notice pay can't be taken from your wages or "
            "gratuity, and netting it against leave encashment is a grey area.",
            f"**Expect {a.money(g)} as gratuity, and {a.money(lv)} of leave encashment ({a.money(fs['net_excluding_gratuity'])} "
            "if HR nets its notice claim against it).** That netting is a grey area; the notice claim can't come out of "
            "your wages."])
    else:
        a.headline = (f"**Gratuity of {a.money(g)} is due to you separately; HR's notice claim exceeds your leave "
                      f"encashment by {a.money(-fs['net_excluding_gratuity'])}.** If HR nets everything, you'd get "
                      f"{a.money(fs['net_of_three'])} (before your final month's salary), but notice pay can't be deducted "
                      "from wages and netting it against gratuity can be challenged.")
    a.table = [("Gratuity", a.money(g)), ("Leave encashment", a.money(lv)), ("HR's notice claim", a.money(nr, "−")),
               ("Leave encashment − notice claim", a.money(fs["net_excluding_gratuity"])),
               ("Net if all netted", a.money(fs["net_of_three"]))]
    svc = _ymd(y, m, d)
    part = _ymd(0, m, d)
    a.steps = ([f"Service from {doj.strftime('%d %b %Y')} to {lwd.strftime('%d %b %Y')}: {svc}."] if use_dates else []) + [
        f"Gratuity: {svc} counts as {n} years"
        + (f" (the part year of {part} is over six months)." if n > y else ".")
        + f" {a.money(basic)} × 15/26 × {n} = {a.money(g)}. Basic is at least half of gross, so no Labour Code add-back.",
        f"Leave encashment per policy: {a.money(basic)} ÷ 30 × {leave_days} days = {a.money(lv)}.",
        f"Notice shortfall: {notice} − {served} = {short} days at {rec_base} "
        f"({a.money(gross if rec_base == 'gross' else basic)}) ÷ 30 = {a.money(nr)}.",
        f"Leave − recovery = {a.money(fs['net_excluding_gratuity'])}; adding gratuity gives {a.money(fs['net_of_three'])}."]
    a.flags = ["Deducting notice recovery from gratuity can be challenged: s.53(6) allows forfeiture only for damage or "
               "misconduct, and the Kerala High Court (FACT v. Sebastian K. John, 2013) barred deducting notice pay from gratuity.",
               "Notice pay isn't an authorised deduction from wages (Code on Wages s.18(2)), so it can't come out of your "
               "final salary; netting it against leave encashment is a grey area, since that isn't 'wages' for this rule.",
               rng.choice(["Wages are due within 2 working days of exit; gratuity within 30 days.",
                           "Timelines: final wages within 2 working days of your exit, gratuity within 30 days."]),
               "How leave encashment on resignation is taxed is unsettled; expect TDS on it as salary."]
    a.missing = []
    a.next_steps = ["Ask HR for the F&F statement in writing with each item shown separately.",
                    rng.choice(["If gratuity is withheld or reduced, write to HR citing s.53(6), then apply to the "
                                "labour authority.",
                                "If HR nets the recovery against gratuity, object in writing citing s.53(6)."])]
    facts = {"basic": basic, "gross": gross, "years": y, "months": m, "leave_days": leave_days, "notice": notice,
             "served": served, "recovery_base": rec_base}
    tpl = rng.choice(["casual", "email", "hr_letter"])
    g_s, b_s = amount(gross, rng), amount(basic, rng)
    tenure = f"joined {fmt_date(doj, rng)}, last day {fmt_date(lwd, rng)}" if use_dates else f"{svc} of service"
    if tpl == "hr_letter":
        lines = [f"Notice period: {notice} days | Served: {served} days",
                 f"Shortfall recovery: {rec_base} salary basis",
                 f"Monthly gross: {g_s} | Basic: {b_s}",
                 f"Leave balance (EL): {leave_days} days, encashable at basic/30",
                 (f"Date of joining: {fmt_date(doj, rng)} | Last working day: {fmt_date(lwd, rng)}" if use_dates
                  else f"Length of service: {svc}")]
        rng.shuffle(lines)
        prompt = "\n".join([rng.choice(["HR sent me this summary before my exit:", "From my resignation acceptance mail:"])]
                           + lines + [rng.choice(["What should my F&F come to?", "Is their F&F going to be right? What should I get?"])])
    else:
        clauses = [f"notice is {notice} days but I can serve only {served}", f"shortfall gets recovered at {rec_base} salary",
                   f"gross {g_s} a month, basic {b_s}", f"{leave_days} days EL left, encashed at basic/30", tenure]
        prompt = compose(rng, ["Resigned last week.", "Exit formalities started.", ""], clauses,
                         ["Can you work out my full and final settlement?", "what will my F&F look like?",
                          "How much will I actually get in F&F?"], "email" if tpl == "email" else "casual")
    t = Trace(a)
    assert t.service(y, m, d, doj if use_dates else None, lwd if use_dates else None, min_years=5,
                     rule="permanent, s.53(1)") == n
    t.gratuity(basic, n, g)
    t.rounded(t.times("Leave encashment", t.div("Basic per day", basic, 30), leave_days, f"{leave_days} days"), lv)
    t.add(f"Notice shortfall: {notice} − {served} = {short} days")
    rbase = gross if rec_base == "gross" else basic
    t.rounded(t.times("Notice recovery", t.div(f"{rec_base.capitalize()} per day", rbase, 30), short, f"{short} days"), nr)
    net = t.minus("Leave encashment − notice recovery", lv, nr)
    t.sum_("If gratuity is netted too", [g, net])
    return Row(calc=t.lines, family="fnf_statement", scope="exit", prompt=prompt, answer=a, facts=facts,
               values={"gratuity": g, "leave": lv, "notice_recovery": nr, **fs}, flags=["GRATUITY_SETOFF"], template=tpl)


def deduction_cap_case(rng: random.Random) -> Row:
    """Final-month deductions above 50% of wages (L04 pattern)."""
    wages = int(round(rng.uniform(20000, 150000) / 1000) * 1000)
    stat = int(round(wages * rng.uniform(0.05, 0.2) / 100) * 100)
    proposed = int(round(wages * rng.uniform(0.6, 1.5) / 1000) * 1000)   # always above the room left under the cap
    item_en, item_hi = rng.choice([("the salary advance I took", "advance"), ("the company loan I still owe", "loan"),
                                   ("salary they say was overpaid earlier", "overpaid salary")])
    d = deduction_cap_detail(wages, stat, proposed)
    allowed, carry, cap = d["allowed"], d["carry"], d["cap"]
    a = Answer(headline="")
    a.headline = rng.choice([
        f"**Total deductions this month are capped at {a.money(cap)}, so at most {a.money(allowed)} of the recovery can "
        "come out of your final wages.**",
        f"**They can't take that much: the most that can come out of this month's pay for the recovery is "
        f"{a.money(allowed)}, because all deductions together are capped at {a.money(cap)}.**"])
    a.table = [("Wages earned", a.money(wages)), ("50% cap", a.money(cap)), ("PF/TDS etc.", a.money(stat, "−")),
               ("Recovery allowed now (at most)", a.money(allowed)), ("Balance not deductible from wages", a.money(carry)),
               ("Minimum net pay", a.money(d["net_pay"]))]
    a.steps = [f"Code on Wages s.18(3): total deductions in a wage period can't exceed 50% of wages: 50% × {a.money(wages)} = {a.money(cap)}.",
               f"PF, TDS and other deductions already take {a.money(stat)}, leaving room of {a.money(d['room'])}.",
               f"Recovery allowed this month: at most {a.money(allowed)}; the remaining {a.money(carry)} can't be taken from wages.",
               f"Your net pay can't drop below {a.money(d['net_pay'])}."]
    a.flags = [S18_FLAG, "Any excess has to be recovered in the manner the rules prescribe (s.18(4)), not by taking it "
               "all from this month's wages.", "Final wages are due within 2 working days of exit (Code on Wages s.17(2))."]
    a.next_steps = [rng.choice(["Reply in writing quoting s.18(3) and ask for a corrected F&F statement.",
                                "Write to HR citing the 50% cap in s.18(3) and ask them to revise the final payslip."])]
    facts = {"wages": wages, "statutory": stat, "proposed": proposed}
    tpl = rng.choice(["casual", "email", "hinglish"])
    if tpl == "hinglish":
        clauses = [f"last month ki salary {amount(wages, rng)} bani", f"{amount(proposed, rng)} {item_hi} recovery kaat rahe hain",
                   f"upar se {amount(stat, rng)} PF/TDS"]
        prompt = compose(rng, ["HR ne F&F bheja.", ""], clauses,
                         ["Kya ye legal hai?", "itna kaat sakte hain kya?", "Mujhe kitna milna chahiye?"], "casual")
    else:
        clauses = [f"wages for my final month: {amount(wages, rng)}", f"they're adjusting {amount(proposed, rng)} for {item_en}",
                   f"PF and TDS of {amount(stat, rng)} also come out"]
        prompt = compose(rng, ["My last payslip is basically empty.", "F&F dispute.", ""], clauses,
                         ["Can they take that much from one month's pay?", "is this legal?",
                          "How much can they actually deduct?"], "email" if tpl == "email" else "casual")
    t = Trace(a)
    t.times("50% cap on all deductions", wages, 0.5, "50%")
    room = t.minus("Room left after PF/TDS", cap, stat)
    t.add(f"Recovery allowed now: the lower of {t.m(proposed)} and {t.m(room)} = {t.m(allowed)}")
    t.minus("Not deductible from wages", proposed, allowed)
    t.minus("Net pay at least", t.minus("Wages − PF/TDS", wages, stat), allowed)
    return Row(calc=t.lines, family="deduction_cap", scope="exit", prompt=prompt, answer=a, facts=facts,
               values={"allowed": allowed, "carry": carry, "cap": cap}, flags=["DEDUCTION_CAP", "S18_AUTHORISED"],
               template=tpl)


def retrenchment_case(rng: random.Random) -> Row:
    """Layoff of a 'worker' (IR Code s.70): compensation on both divisor conventions, notice or pay in lieu, the
    Re-Skilling Fund credit, gratuity if 5+ years. Chapter X (300+ workers in a factory, mine or plantation) means
    3 months' notice and prior permission; when the establishment type isn't given and it matters, ask."""
    pay = int(round(rng.uniform(15000, 60000) / 500) * 500)
    y, m = rng.randint(1, 15), rng.randint(0, 11)
    workers = rng.choice([45, 80, 120, 250, 299, 320, 600, 1500])
    est, role = rng.choice([("factory", "machine operator"), ("factory", "technician"), ("plantation", "plantation worker"),
                            ("shop", "store associate"), ("warehouse", "warehouse picker"), ("hospital", "lab assistant"),
                            ("logistics company", "driver")])
    if rng.random() < 0.25:
        est = None                                   # the user didn't say what kind of establishment it is,
        role = rng.choice(["driver", "helper", "technician", "lab assistant"])   # so the role mustn't give it away
    d, _ = retrenchment(pay, y, m, workers, est)
    gd = gratuity_detail(pay, y, m)
    a = Answer(headline="")
    comp = (f"retrenchment compensation of {a.money(d['compensation_15_26'])} (15 days' pay per counted year on a "
            f"26-day month; {a.money(d['compensation_15_30'])} on a 30-day month)")
    grat = f", plus gratuity of about {a.money(gd['amount'])}" if gd["eligible"] else ""
    if d["chapter_x"]:
        a.headline = (f"**The legal minimum is {comp}, plus 3 months' notice or {a.money(d['notice_pay'])} in lieu"
                      f"{grat}.** With {workers} workers in a {est}, the employer also needs government permission first.")
    elif d["chapter_x_unknown"]:
        a.headline = (f"**The legal minimum is {comp}, plus one month's notice or {a.money(d['notice_pay'])} in lieu{grat}.** "
                      f"If your employer is a factory, mine or plantation, the 300-worker rules apply instead: 3 months' "
                      f"notice ({a.money(d['notice_pay_chapter_x'])} in lieu) and prior government permission.")
    else:
        a.headline = f"**The legal minimum is {comp}, plus one month's notice or {a.money(d['notice_pay'])} in lieu{grat}.**"
    a.table = [("Average monthly pay", a.money(pay)), ("Service", f"{_ymd(y, m)} → {d['counted_years']} counted years"),
               (f"Notice ({d['notice_months']} month{'s' if d['notice_months'] > 1 else ''}) or pay in lieu",
                a.money(d["notice_pay"])),
               ("Compensation (÷26 / ÷30)", f"{a.money(d['compensation_15_26'])} / {a.money(d['compensation_15_30'])}"),
               ("Gratuity", a.money(gd["amount"]) + ("" if gd["eligible"] else " (under 5 years)")),
               ("Re-Skilling Fund credit to you (15 days' wages)", a.money(d["reskilling_15_26"]))]
    a.steps = []
    a.flags = []
    if d["chapter_x"]:
        a.flags.append(f"A {est} with {workers} workers falls under Chapter X of the IR Code (s.77–79): retrenchment needs "
                       "prior government permission, so ask whether it was obtained.")
    elif workers >= 300:
        if est:
            a.flags.append(f"The 300-worker permission rule applies only to factories, mines and plantations, so a {est} "
                           "needs notice and compensation but not permission.")
    else:
        a.flags.append(f"With {workers} workers, no government permission is needed (that rule starts at 300, and only for "
                       "factories, mines and plantations).")
    a.flags += ["The employer must also put 15 days' last-drawn wages into the Worker Re-Skilling Fund, which is credited "
                "to you within 45 days, on top of compensation (IR Code s.83).",
                "Retrenchment compensation is tax-exempt up to the statutory amount, capped at ₹5,00,000.",
                "All of this applies only with at least a year of continuous service, which you have."]
    if gd["eligible"]:
        a.flags.append("Gratuity uses your last drawn wages, while compensation uses average pay; I've used the same "
                       "figure for both, so check your last payslip.")
    a.missing = (["Whether your employer is a factory, mine or plantation: with 300+ workers that means 3 months' notice and "
                  "government permission."] if d["chapter_x_unknown"] else [])
    a.missing.append("Whether you're a 'worker' under the IR Code: managerial staff and supervisors earning over ₹18,000 a "
                     "month aren't, and then these statutory minimums don't apply (your contract does).")
    a.next_steps = ["Ask for the settlement in writing with each item shown separately.",
                    "If anything is short, write to HR first, then approach the labour authority."]
    facts = {"pay": pay, "years": y, "months": m, "workers": workers, "establishment": est}
    where = f"{est} has {workers} workers" if est else f"company has {workers} workers"
    prompt = compose(rng, ["Getting laid off.", "Retrenchment notice received.", ""],
                     [f"I'm a {role}", f"about {amount(pay, rng)} a month on average", f"{_ymd(y, m)} of service", where],
                     ["What's the minimum they must pay by law?", "what am I owed?", "Is 'severance as per law' enough? How much?"],
                     "casual")
    t = Trace(a)
    assert t.service(y, m) == d["counted_years"]
    x15 = t.times("Pay × 15 days", pay, 15, "15")
    t.rounded(t.times("Compensation (÷26)", t.div("Per counted year, 26-day month", x15, 26), d["counted_years"]),
              d["compensation_15_26"])
    t.rounded(t.times("Compensation (÷30)", t.div("Per counted year, 30-day month", x15, 30), d["counted_years"]),
              d["compensation_15_30"])
    if d["chapter_x"] or d["chapter_x_unknown"]:
        t.times("Notice pay in lieu, 3 months (factory, mine or plantation with 300+ workers)", pay, 3, "3")
    t.rounded(t.div("Re-Skilling Fund credit: 15 days' wages", x15, 26), d["reskilling_15_26"])
    if gd["eligible"]:
        t.gratuity(pay, gd["counted_years"], gd["amount"])
    return Row(calc=t.lines, family="exit_retrenchment", scope="exit", prompt=prompt, answer=a, facts=facts,
               values={"comp_26": d["compensation_15_26"], "comp_30": d["compensation_15_30"], "gratuity": gd["amount"]},
               flags=["RETRENCH_DIVISOR", "WORKER_STATUS"] + (["ASK_ESTABLISHMENT"] if d["chapter_x_unknown"] else []),
               dropped=["establishment"] if d["chapter_x_unknown"] else [], template="casual")


def notice_recovery_case(rng: random.Random) -> Row:
    """Unserved notice recovered from the final month's wages, limited by the 50% cap."""
    gross = int(round(rng.uniform(30000, 200000) / 1000) * 1000)
    notice, served = rng.choice([(30, 10), (60, 30), (60, 15), (90, 45), (90, 30), (90, 60)])
    short = notice - served
    rec, _ = notice_recovery(gross, short)
    days_worked = rng.choice([10, 15, 20, 30])
    earned, _ = leave_encashment(gross, days_worked)          # final month's wages: gross ÷ 30 × days worked
    stat = int(round(earned * rng.uniform(0.05, 0.15) / 100) * 100)
    net = earned - stat
    a = Answer(headline="")
    a.headline = rng.choice([
        f"**They can't take the {a.money(rec)} notice recovery out of your final wages: notice pay isn't an authorised "
        f"deduction under the Code on Wages (s.18). You should get your {a.money(earned)} wages less only PF/TDS of "
        f"{a.money(stat)}, which is {a.money(net)}.** They can still claim the notice amount from you separately.",
        f"**Your final pay shouldn't be cut for the notice shortfall: expect {a.money(net)} ({a.money(earned)} wages less "
        f"{a.money(stat)} PF/TDS).** The {a.money(rec)} notice claim isn't a deduction the Code on Wages allows from "
        "wages; it's a separate contract claim."])
    a.table = [("Notice shortfall", f"{short} days"), ("Notice claim at gross", a.money(rec)),
               (f"Final month's wages ({days_worked} days)", a.money(earned)), ("PF/TDS etc.", a.money(stat, "−")),
               ("Final pay due", a.money(net))]
    a.steps = [f"Shortfall: {notice} − {served} = {short} days × {a.money(gross)} ÷ 30 = {a.money(rec)}.",
               f"Final month's wages: {a.money(gross)} ÷ 30 × {days_worked} = {a.money(earned)}.",
               f"Only authorised deductions (PF, TDS) come out: {a.money(earned)} − {a.money(stat)} = {a.money(net)}."]
    a.flags = ["Code on Wages s.18(1) allows only the deductions listed in s.18(2), and notice pay isn't on that list, so "
               "it can't come out of your wages at all, whatever the 50% cap.",
               "The employer's remedy is a contract claim, and a court awards only reasonable compensation up to the "
               "stated amount (Contract Act s.74).",
               "Netting the claim against your leave encashment is a grey area: leave encashment isn't 'wages' for this rule.",
               "Final wages are due within 2 working days of your last day (Code on Wages s.17(2))."]
    a.next_steps = [rng.choice(["If the final payslip deducts the notice amount, object in writing citing Code on Wages s.18 "
                                "and ask for your full wages.",
                                "Ask HR in writing to pay your final wages in full; if they want the notice amount, they "
                                "can raise it separately."]),
                    "If you'd rather settle, offering your earned-leave balance against the shortfall is a common compromise."]
    facts = {"gross": gross, "notice": notice, "served": served, "days_worked": days_worked, "statutory": stat}
    prompt = compose(rng, ["", "Notice period issue."],
                     [f"notice is {notice} days, serving only {served}", f"gross {amount(gross, rng)} a month",
                      f"I'll have worked {days_worked} days in my last month", f"PF and TDS that month about {amount(stat, rng)}",
                      "company says shortfall will be recovered at gross"],
                     ["How much can they deduct from my last salary?", "will my final salary be zero?", "what will I actually get?"],
                     "casual")
    t = Trace(a)
    t.add(f"Notice shortfall: {notice} − {served} = {short} days")
    pd = t.div("Gross per day", gross, 30)
    t.rounded(t.times("Notice claim", pd, short, f"{short} days"), rec)
    t.rounded(t.times("Final month's wages", pd, days_worked, f"{days_worked} days"), earned)
    t.add("Notice pay isn't an authorised wage deduction (Code on Wages s.18(2)), so only PF/TDS come out")
    assert t.minus("Final pay: wages − PF/TDS", earned, stat) == net
    return Row(calc=t.lines, family="exit_notice_recovery", scope="exit", prompt=prompt, answer=a, facts=facts,
               values={"recovery": rec, "net_pay": net}, flags=["NOTICE_NOT_DEDUCTIBLE"], template="casual")


def statutory_bonus_case(rng: random.Random) -> Row:
    """Minimum statutory bonus for a low-wage employee who left."""
    wage = int(round(rng.uniform(9000, 21000) / 500) * 500)
    months = rng.randint(2, 12)
    amt, _ = statutory_bonus(wage, months)
    a = Answer(headline="")
    a.headline = rng.choice([
        f"**Yes: the statutory minimum is about {a.money(amt)}** (8.33% of ₹7,000 a month for {months} months), payable "
        "within 8 months of the accounting year's end.",
        f"**You're owed at least {a.money(amt)} as statutory bonus** for the months you worked."])
    a.table = [("Monthly wages", a.money(wage)), ("Eligible (≤ ₹21,000)", "yes"), ("Bonus wage used", "₹7,000 (or minimum wage)"),
               ("Months worked", str(months)), ("Minimum bonus (8.33%)", a.money(amt))]
    a.steps = [f"Eligibility: wages {a.money(wage)} ≤ ₹21,000 a month and at least 30 days worked in the year.",
               "Bonus is calculated on ₹7,000 a month or the scheduled minimum wage, whichever is higher, even if you earn more.",
               f"Minimum 8.33%: ₹7,000 × {months} × 8.33% = {a.money(amt)}. The maximum is 20%."]
    a.flags = ["Bonus is owed for the months worked in the accounting year, including if you leave part-way through.",
               "Payable within 8 months of the accounting year's end (Code on Wages s.39): 30 November for a March "
               "year-end."]
    a.missing = ["Your state's scheduled minimum wage for your job: if it's above ₹7,000, the bonus rises with it."]
    a.next_steps = ["Ask HR in writing for the bonus, with your full and final settlement (F&F) if you're leaving.",
                    "If it isn't paid by the deadline, approach the labour authority."]
    facts = {"wage": wage, "months": months}
    prompt = compose(rng, ["", "Left my job."], [f"I earned {amount(wage, rng)} a month", f"worked {months} months of the year",
                                                 "no bonus was paid"],
                     ["Am I owed statutory bonus? How much?", "bonus milega kya?", "what's the minimum bonus by law?"], "casual")
    t = Trace(a)
    bbase = t.times("Bonus wage base", 7000, months, f"{months} months")
    t.rounded(t.times("Minimum bonus", bbase, 0.0833, "8.33%"), amt)
    return Row(calc=t.lines, family="exit_statutory_bonus", scope="exit", prompt=prompt, answer=a, facts=facts,
               values={"bonus": amt}, flags=["BONUS_MIN_WAGE"], template="casual")
