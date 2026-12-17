"""Unit tests for engine behaviour outside the 33 cases: published worked examples, boundaries, bug fixes."""
import pytest

from payroll_engine.engine import (
    Salary, annual_tax_from_salary, ctc_to_inhand, epf_month, gratuity, gratuity_flags, income_tax, inr,
    monthly_tds, pt_annual, pt_month,
)


# --- s.156 rebate marginal relief (docs/research-and-build-plan.md 1.1, Taxmann)
@pytest.mark.parametrize("taxable,total", [(1200000, 0), (1210000, 10400), (1275000, 74100)])
def test_rebate_marginal_relief(taxable, total):
    assert income_tax(taxable)[0] == total


def test_rebate_at_12_7_lakh_is_500():
    assert income_tax(1270000)[1]["rebate"] == 500


def test_no_rebate_from_12_8_lakh():
    assert income_tax(1280000)[1]["rebate"] == 0


def test_surcharge_marginal_relief_just_above_50_lakh():
    # tax at 50L = 10,80,000; income 10,000 over → surcharge capped at 7,000
    assert income_tax(5010000)[1]["surcharge"] == 7000


# --- EPF at the new ₹25,000 ceiling (EPF circular scenario)
def test_epf_at_25k_ceiling():
    e = epf_month(25000, "Oct")
    assert (e["employee_pf"], e["employer_eps"], e["employer_epf"], e["edli"]) == (3000, 2083, 917, 125)


def test_epf_september_proration():
    assert epf_month(50000, "Sep")["employee_pf"] == 2360


# --- gratuity boundaries and flags (docs/legal-check.md Q3)
@pytest.mark.parametrize("y,m,exp", [(4, 7, 0), (4, 11, 0), (5, 6, 144231), (5, 7, 173077)])
def test_gratuity_boundaries(y, m, exp):
    assert gratuity(50000, y, m)[0] == exp


def test_gratuity_cap():
    assert gratuity(500000, 30, 0)[0] == 2000000


@pytest.mark.parametrize("months,week,flags", [
    (6, None, []), (7, None, ["GRATUITY_190_DAY_ASK_WEEK"]), (7, 5, ["GRATUITY_190_DAY_ARGUABLE"]),
    (7, 6, []), (8, 6, ["GRATUITY_190_DAY_ARGUABLE"]), (9, None, ["GRATUITY_240_DAY_LIKELY"]),
])
def test_gratuity_boundary_flags(months, week, flags):
    assert gratuity_flags(4, months, week_days=week) == flags


def test_no_gratuity_flags_for_fixed_term_or_5_years():
    assert gratuity_flags(4, 7, fixed_term=True) == []
    assert gratuity_flags(5, 7) == []


# --- professional tax
def test_pt_state_aliases_and_no_pt_states():
    assert pt_month("KA", 40000, "Feb") == 300
    assert pt_month("Jammu and Kashmir", 40000, "Apr") == 0
    assert pt_month("New Delhi", 40000, "Apr") == 0


def test_pt_unmodelled_state_raises():
    with pytest.raises(ValueError, match="MISSING_PT_TABLE"):
        pt_month("Kerala", 40000, "Apr")


def test_tn_partial_year_uses_actual_half_year_gross():
    total, steps = pt_annual("Tamil Nadu", 40000, months=["Oct", "Nov", "Dec", "Jan", "Feb", "Mar"])
    assert total == 1250 and "Apr–Sep" not in steps[0]


# --- bug fixes
def test_monthly_avg_excl_bonus_ignores_bonus_tax():
    base = dict(basic_m=50000, hra_m=25000, special_m=37500, state="Karnataka")
    no_bonus = ctc_to_inhand(Salary(**base))[0]["inhand_month_avg_excl_bonus"]
    with_bonus = ctc_to_inhand(Salary(**base, annual_bonus=300000))[0]["inhand_month_avg_excl_bonus"]
    assert with_bonus == no_bonus


def test_nps_with_zero_basic_does_not_crash():
    annual_tax_from_salary(Salary(basic_m=0, special_m=100000, state="Delhi", employer_nps_m=5000))


def test_80d_above_under_60_max_raises():
    with pytest.raises(ValueError):
        annual_tax_from_salary(Salary(basic_m=50000, state="Delhi", regime="old", sec80d=100000), "old")


def test_monthly_tds_with_no_months_left_raises():
    with pytest.raises(ValueError):
        monthly_tds(100000, 0, 0)


@pytest.mark.parametrize("x,s", [(1000, "₹1,000"), (150800, "₹1,50,800"), (10000000, "₹1,00,00,000"), (-58667, "-₹58,667")])
def test_inr_format(x, s):
    assert inr(x) == s


# --- TDS patterns and common mistakes
from payroll_engine.engine import bonus_tax_impact, mistake_std_ded_twice, projected_tds_paid  # noqa: E402


def test_projected_tds_paid_six_months_at_1_5_lakh():
    # ₹1,50,000 × 12 = ₹18L → taxable ₹17.25L → ₹1,50,800 (S02 figure) → ₹12,566.67/month × 6
    assert projected_tds_paid(150000, 6)[0] == 75400


def test_bonus_tax_impact_matches_m11():
    d = bonus_tax_impact(95000 * 12, 200000)
    assert (d["tax_without"], d["tax_with"], d["extra_tax"]) == (0, 67600, 67600)


def test_std_ded_twice_understates_s02():
    # ₹18L − 2 × ₹75,000 = ₹16.5L → ₹1,30,000 + cess = ₹1,35,200 instead of ₹1,50,800
    assert mistake_std_ded_twice([900000, 900000], [0, 0]) == 135200


def test_deduction_cap_figures_add_up_exactly():
    from payroll_engine.engine import deduction_cap_detail
    d = deduction_cap_detail(64333, 3800, 128667)
    assert d["allowed"] + d["carry"] == 128667
    assert d["cap"] - 3800 == d["room"] and d["net_pay"] == 64333 - 3800 - d["allowed"]


# --- service from dates, old-regime two-employer, Form 122 shortfall
from datetime import date  # noqa: E402

from payroll_engine.engine import form122_monthly_tds, gratuity_detail, service_between, two_employer_tax  # noqa: E402


def test_service_between_l01_dates():
    # L01: joined 1 May 2021, LWD 15 Dec 2026 → 5y 7m 15d (last day counted) → 6 counted years, ₹2,42,308
    y, m, d = service_between(date(2021, 5, 1), date(2026, 12, 15))
    assert (y, m) == (5, 7)
    assert gratuity_detail(70000, y, m, days=d)["amount"] == 242308


def test_six_months_and_a_day_counts_but_exactly_six_does_not():
    assert gratuity_detail(26000, 5, 6, days=1)["counted_years"] == 6
    assert gratuity_detail(26000, 5, 6, days=0)["counted_years"] == 5


def test_two_employers_old_regime_with_80c():
    # ₹18L − ₹50,000 − ₹1,50,000 = ₹16L; 12,500 + 1,00,000 + 1,80,000 = 2,92,500; +4% = 3,04,200
    d, _ = two_employer_tax([900000, 900000], [0, 0], regime="old", sec80c=200000)
    assert (d["taxable"], d["tax"], d["ded_80c"]) == (1600000, 304200, 150000)


def test_form122_shortfall_matches_s04_pattern():
    d, _ = form122_monthly_tds(600000, 20000, 150000, 6)
    assert d["monthly_tds_declared"] == 12917
    assert d["shortfall_if_undeclared"] == d["annual_tax"] - 20000 - d["monthly_tds_undeclared"] * 6


def test_fnf_due_dates_l06():
    # L06: LWD Wed 30 Sep 2026 → wages by Fri 2 Oct, gratuity by 30 Oct; bonus for FY 2026-27 by 30 Nov 2027,
    # and any unpaid FY 2025-26 bonus by 30 Nov 2026
    from payroll_engine.engine import fnf_due_dates
    d = fnf_due_dates(date(2026, 9, 30))
    assert (d["wages_due"], d["gratuity_due"]) == (date(2026, 10, 2), date(2026, 10, 30))
    assert (d["bonus_due"], d["bonus_due_previous_year"]) == (date(2027, 11, 30), date(2026, 11, 30))


def test_fnf_wages_due_skips_weekend():
    from payroll_engine.engine import fnf_due_dates
    assert fnf_due_dates(date(2026, 10, 30))["wages_due"] == date(2026, 11, 3)   # Fri → Mon, Tue
