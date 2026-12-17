"""Wording must match the scenario: a sentence may appear only when its claim is true for that row.

Each test generates many rows of a family and checks one sentence against the row's own facts and engine values.
These are the contradictions the LLM review of v7 found (CLAUDE.md §6: every claim derived, not just every number).
"""
import random
import re

import pytest

from payroll_engine.families import exit as ex, more as mo, switch as sw

N = 300


def rows(sampler, n=N):
    return [sampler(random.Random(s)) for s in range(n)]


def answer(row):
    return row.answer.render()


def test_two_employers_zero_balance_reason():
    for r in rows(sw.two_employers):
        a = answer(r)
        tds = r.facts["tds_old"] + r.facts["tds_new"]
        if "TDS deducted matches your tax" in a or "TDS already covers" in a:
            assert tds > 0, a[:200]
        if "claim the TDS from each" in a:
            assert tds > 0, a[:200]
        if "rebate brings the year's tax to ₹0" in a:
            assert r.values["tax"] == 0


def test_projected_rows_never_call_old_form_right():
    for r in rows(sw.two_employers):
        if r.family == "switch_projected_tds" and r.facts["tds_old"] > 0:
            a = answer(r)
            assert "right on its own" not in a
            assert "Each employer worked out tax on its own salary" not in a


def test_form122_no_tds_reason():
    for r in rows(sw.form122, 600):
        a = answer(r)
        if r.values["monthly_tds"] == 0:
            assert "higher TDS" not in a
            if r.values["annual_tax"] == 0:
                assert "already covers" not in a and "already covered" not in a, a[:200]


def test_bonus_words_follow_the_prompt():
    for r in rows(sw.bonus_near_rebate):
        a = answer(r)
        assert "still to come" not in a
        if "arrears" in r.prompt.lower():
            assert "bonus" not in a.lower() and "bonus" not in " ".join(r.calc).lower(), a[:300]


def test_epf_ceiling_wording():
    for r in rows(mo.epf_ceiling):
        a = answer(r)
        basic = r.facts["basic"]
        if "within the ceiling" in a:
            assert basic <= 25000
        if "above the ₹25,000 ceiling" in a:
            assert basic >= 25000
        assert "or the prorated September figure" not in a
        m = re.search(r"shows a PF wage of ₹([\d,]+)\.", a)
        if m:
            assert int(m.group(1).replace(",", "")) <= 25000


def test_gratuity_boundary_table_shows_the_conditional_figure():
    for r in rows(ex.gratuity_case, 600):
        a = answer(r)
        assert "work out that case" not in " ".join(r.calc)
        assert "Settled for now" not in a
        if r.values["gratuity"] == 0 and ("if it applies" in a or "would be about" in a or "could make it about" in a):
            assert "Gratuity if the fifth year is deemed complete" in a, a[:400]
        if r.values["gratuity"] == 0 and "deemed" not in a:
            assert "the gratuity rises" not in a


def test_fnf_wording():
    for r in rows(ex.fnf):
        a = answer(r)
        assert "payable in full" not in a
        assert "What 'gross' covers" not in a
        if "If HR nets everything" in a:
            assert "before your final month's salary" in a


@pytest.mark.parametrize("sampler", [sw.two_employers, sw.form122, sw.bonus_near_rebate])
def test_no_ambiguous_advance_tax_wording(sampler):
    for r in rows(sampler, 100):
        assert "advance tax applied" not in answer(r)


def test_prompt_states_the_old_job_period_when_there_is_a_gap():
    from payroll_engine.prompts import MONTH_FULL
    for r in rows(sw.two_employers, 600):
        a = answer(r)
        m = re.search(r"Salary, old employer \((\w+)–(\w+)\)", a)
        if m and r.template == "ais":
            end = m.group(2)
            new_first = r.facts["switch_month"]
            from payroll_engine.engine import FY_MONTHS
            if FY_MONTHS.index(new_first) - FY_MONTHS.index(end) > 1:
                assert MONTH_FULL[end] in r.prompt, r.prompt


def test_epf_withdrawal_no_contradictions():
    for r in rows(mo.epf_withdrawal):
        a = answer(r)
        assert "Tax beyond the TDS" not in a
        if r.facts.get("years", 0) >= 5:
            assert "Before 5 years the withdrawal is taxable" not in a
        if "| PAN linked | yes |" in a or r.facts.get("years", 0) >= 5:
            assert "Link your PAN" not in a
        assert "it's automatic once" not in a


def test_research_corrections_hold():
    samplers = [sw.two_employers, sw.bonus_near_rebate, sw.old_regime_switch, ex.gratuity_case, ex.fnf,
                ex.statutory_bonus_case, mo.clawback_case, mo.fnf_timelines]
    for sampler in samplers:
        for r in rows(sampler, 150):
            a = answer(r)
            for bad in ("Controlling Authority", "isn't void", "20 or more employees", "s.16 of the 2025 Act",
                        "s.89 under the 1961 Act", "even though you've left", "80C-equivalent"):
                assert bad not in a, (sampler.__name__, bad)


def test_nil_slab_reason():
    for r in rows(sw.two_employers, 400):
        if r.values["tax"] == 0 and r.values["taxable"] <= 400000:
            assert "s.156 rebate brings" not in answer(r)
