"""Generated rows are deterministic per seed and every row passes the number/fact gate."""
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from gate import check_row  # noqa: E402
from payroll_engine.families import ask, exit as ex, more as mo, switch as sw  # noqa: E402
from payroll_engine.parse import amounts, rupee_amounts  # noqa: E402

SAMPLERS = [sw.two_employers, sw.form122, sw.bonus_near_rebate, sw.old_regime_switch, ex.gratuity_case, ex.fnf, ex.deduction_cap_case,
            ex.retrenchment_case, ex.notice_recovery_case, ex.statutory_bonus_case, ask.switch_missing_regime,
            ask.switch_missing_prev_tds, ask.form122_missing_prev, ask.gratuity_missing_type, ask.leave_missing_policy,
            mo.form122_undeclared, mo.epf_withdrawal, mo.epf_ceiling, mo.pt_two_states, mo.offer_compare,
            mo.regime_at_filing, mo.fnf_timelines, mo.clawback_case]


@pytest.mark.parametrize("sampler", SAMPLERS, ids=lambda f: f.__name__)
def test_same_seed_same_row(sampler):
    a, b = sampler(random.Random(42)), sampler(random.Random(42))
    assert a.prompt == b.prompt and a.answer.render() == b.answer.render()


@pytest.mark.parametrize("sampler", SAMPLERS, ids=lambda f: f.__name__)
def test_rows_pass_gate(sampler):
    for seed in range(200):
        row = sampler(random.Random(seed)).to_json(seed, 0)
        assert check_row(row) is None, (seed, check_row(row), row["prompt"])


def test_switch_matches_s02_when_both_employers_pay_9_lakh():
    from payroll_engine.engine import two_employer_tax
    assert two_employer_tax([900000, 900000], [0, 0])[0]["balance"] == 150800


@pytest.mark.parametrize("text,exp", [("1.5L", [150000]), ("9 lakh", [900000]), ("₹1,50,800", [150800]),
                                      ("261k", [261000]), ("12.75l", [1275000]), ("50%", [])])
def test_amount_parser(text, exp):
    assert amounts(text) == exp


def test_rupee_parser_reads_slab_ranges():
    assert rupee_amounts("₹4–8L @5% = ₹20,000; ₹16–17.25L") == [400000, 800000, 20000, 1600000, 1725000]
