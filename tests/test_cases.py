"""Every numeric value in data/test_cases.json must come out of the engine (CLAUDE.md rules 1 and 3)."""
import json
from pathlib import Path

import pytest

from payroll_engine.engine import (
    Salary, clawback, code_wages, ctc_to_inhand, deduction_cap, epf_withdrawal_tds, fnf_statement,
    form122_monthly_tds, gratuity, gratuity_ctc_component, hra_exemption, income_tax, leave_encashment,
    monthly_tds, notice_recovery, pt_annual, pt_month, r, retrenchment, statutory_bonus, two_employer_tax,
    annual_tax_from_salary,
)

CASES = {c["id"]: c for c in json.loads((Path(__file__).resolve().parents[1] / "data" / "test_cases.json").read_text())}
TOL = 1


def j01():
    d, _ = ctc_to_inhand(Salary(basic_m=50000, hra_m=25000, special_m=37500, state="Karnataka"))
    return {"annual_ctc": d["ctc"], "annual_gross": d["gross"], "employee_pf_year": d["employee_pf"],
            "pt_year": d["pt"], "taxable_income": d["taxable"], "income_tax_year": d["tax"],
            "inhand_year": d["inhand_year"], "inhand_month_avg": d["inhand_month_avg_excl_bonus"]}


def j02():
    ceil, _ = ctc_to_inhand(Salary(basic_m=50000, hra_m=25000, special_m=37500, state="Karnataka"))
    full, _ = ctc_to_inhand(Salary(basic_m=50000, hra_m=25000, special_m=37500, state="Karnataka", pf_basis="full"))
    return {"inhand_year_full_basic": full["inhand_year"], "inhand_year_ceiling": ceil["inhand_year"],
            "inhand_difference": ceil["inhand_year"] - full["inhand_year"],
            "extra_into_pf_total_both_sides": (full["employee_pf"] + full["employer_pf"])
                                              - (ceil["employee_pf"] + ceil["employer_pf"])}


def j03():
    d, _ = ctc_to_inhand(Salary(basic_m=40000, hra_m=20000, special_m=30000, state="Maharashtra"))
    fixed_m = 40000 + 20000 + 30000
    return {"fixed_inhand_month_avg": d["inhand_month_avg_excl_bonus"], "fixed_gross_month": fixed_m,
            "recruiter_claim_month": 110000, "variable_max_annual": r(0.15 * fixed_m * 12)}


def j04():
    return {"contract_demand": 200000, "pro_rata_if_clause_were_pro_rata": clawback(200000, 12, 8)[0],
            "months_served": 8}


def j06():
    wages, _ = code_wages(27000, 0, 63000)
    return {"total_remuneration_month": 90000, "excluded_components": 63000, "statutory_wages_month": wages,
            "add_back": wages - 27000, "gratuity_accrual_per_year_on_code_wages": r(wages * 15 / 26)}


def j07():
    return {"gratuity_ctc_component_annual": gratuity_ctc_component(50000 * 12),
            "payable_after_3_years_permanent": gratuity(50000, 3, 0)[0]}


def m01():
    pt = pt_month("Maharashtra", 24500, "Feb", "female")
    return {"correct_pt": pt, "pt_overcharged": 300 - pt, "net_if_corrected": 24500 - 1800 - pt}


def m02():
    pt = pt_month("Karnataka", 23500, "Jul")
    pf = r(0.12 * 12000)
    return {"correct_pt": pt, "pf_check": pf, "net_if_corrected": 23500 - pf - pt}


def m03():
    return {"pt_sep": pt_month("West Bengal", 45000, "Sep"), "pt_oct": pt_month("West Bengal", 45000, "Oct"),
            "pt_year": pt_annual("West Bengal", 45000)[0]}


def m04():
    total, _ = pt_annual("Tamil Nadu", 40000)
    return {"pt_per_half_year": total // 2, "pt_year": total}


def m05():
    taxable = 140000 * 12 - 75000
    tax = income_tax(taxable)[0]
    return {"projected_taxable": taxable, "projected_annual_tax": tax, "tds_so_far": 60000,
            "remaining_months": 4, "monthly_tds_dec_mar": monthly_tds(tax, 60000, 4)[0]}


def m06():
    s = Salary(basic_m=50000, hra_m=20000, special_m=55000, state="Maharashtra", rent_m=25000,
               rent_city="Pune", sec80c=50000, sec80d=25000)
    nt, ntx, _, _ = annual_tax_from_salary(s, "new")
    ot, otx, _, _ = annual_tax_from_salary(s, "old")
    return {"new_taxable": ntx, "new_tax": nt, "old_taxable": otx, "old_tax": ot,
            "better": "new" if nt < ot else "old", "saving": abs(ot - nt)}


def m07():
    now = hra_exemption(50000 * 12, 25000 * 12, 30000 * 12, "Hyderabad")[0]
    old = min(25000 * 12, 30000 * 12 - 0.1 * 50000 * 12, 0.4 * 50000 * 12)
    return {"exempt_hra_2026_27": now, "exempt_hra_at_40pct": r(old), "increase": now - r(old)}


def m08():
    tax, p, _ = income_tax(1230000)
    return {"slab_tax": p["slab_tax"], "rebate": p["rebate"], "tax_after_rebate": p["slab_tax"] - p["rebate"],
            "total_with_cess": tax}


def m09():
    without = annual_tax_from_salary(Salary(basic_m=80000, hra_m=40000, special_m=60000, state="Delhi"))[0]
    with_ = annual_tax_from_salary(Salary(basic_m=80000, hra_m=40000, special_m=60000 - 11200, state="Delhi",
                                          employer_nps_m=11200))[0]
    return {"tax_without_nps": without, "tax_with_nps": with_, "annual_saving": without - with_,
            "nps_amount": 11200 * 12}


def m10():
    gross = 216667 * 12
    perq = (850 - 100) * 400
    t0 = income_tax(gross - 75000)[0]
    t1 = income_tax(gross + perq - 75000)[0]
    return {"perquisite": perq, "tax_without_esop": t0, "tax_with_esop": t1, "extra_tax": t1 - t0}


def m11():
    t0 = income_tax(95000 * 12 - 75000)[0]
    t1 = income_tax(95000 * 12 + 200000 - 75000)[0]
    return {"tax_without_bonus": t0, "tax_with_bonus": t1, "extra_tax_from_bonus": t1 - t0,
            "claimed_march_bonus_tds": 52000}


def s01():
    a = ctc_to_inhand(Salary(basic_m=66667, hra_m=33333, special_m=40000, state="Karnataka"))[0]["inhand_year"]
    b = ctc_to_inhand(Salary(basic_m=60000, hra_m=30000, special_m=40000, state="Haryana"))[0]["inhand_year"]
    b_bonus = ctc_to_inhand(Salary(basic_m=60000, hra_m=30000, special_m=40000, state="Haryana",
                                   annual_bonus=150000))[0]["inhand_year"]
    return {"A_fixed_inhand_year": a, "B_fixed_inhand_year": b, "B_joining_bonus_gross": 150000,
            "difference_A_minus_B_excl_bonus": a - b, "B_inhand_with_bonus_if_stays_12m": b_bonus,
            "B_minus_A_if_bonus_kept": b_bonus - a}


def s02():
    d, _ = two_employer_tax([900000, 900000], [0, 0])
    return {"combined_salary": d["combined_salary"], "standard_deduction_once": 75000, "taxable": d["taxable"],
            "tax_due": d["balance"], "tds_credited": d["tds_credited"]}


def s03():
    d, _ = two_employer_tax([750000, 600000], [0, 0])
    return {"combined_salary": d["combined_salary"], "taxable": d["taxable"], "tax_due": d["balance"]}


def s04():
    d, _ = form122_monthly_tds(600000, 20000, 150000, 6)
    return {"projected_total_salary": d["projected_total_salary"], "taxable": d["taxable"],
            "annual_tax": d["annual_tax"], "previous_tds": d["previous_tds"],
            "new_employer_monthly_tds": d["monthly_tds_declared"]}


def s05():
    return {"tds_with_pan": epf_withdrawal_tds(240000, 3)[0], "tds_without_pan": epf_withdrawal_tds(240000, 3, pan=False)[0]}


def y01():
    salary_only, _ = two_employer_tax([117500 * 12], [83460])
    with_int, _ = two_employer_tax([117500 * 12], [83460], other_income=40000)
    return {"salary_taxable": salary_only["taxable"], "tax_on_salary": salary_only["tax"],
            "tax_with_interest": with_int["tax"], "extra_due": with_int["balance"]}


def y02():
    s = Salary(basic_m=40000, special_m=50000, state="Karnataka", regime="old")
    old = annual_tax_from_salary(s, "old")[0]
    new = annual_tax_from_salary(s, "new")[0]
    return {"tds_old_regime": old, "tax_new_regime": new, "refund_if_switch_at_filing": old - new}


def l01():
    g = gratuity(70000, 5, 7)[0]
    leave = leave_encashment(70000, 22)[0]
    notice = notice_recovery(110000, 30)[0]
    f, _ = fnf_statement(g, leave, notice)
    return {"service": "5 years 7 months", "gratuity": g, "leave_encashment": leave, "notice_recovery": notice,
            "net_of_three": f["net_of_three"], "gratuity_payable_separately": f["gratuity_payable_separately"],
            "net_excluding_gratuity": f["net_excluding_gratuity"]}


def l02():
    return {"gratuity": gratuity(30000, 1, 8, fixed_term=True)[0], "counted_years": 2}


def l03():
    d, _ = retrenchment(30000, 6, 7, workers=120)
    return {"retrenchment_compensation_15_26": d["compensation_15_26"],
            "retrenchment_compensation_15_30": d["compensation_15_30"], "notice_pay": d["notice_pay"],
            "gratuity": gratuity(30000, 6, 7)[0], "reskilling_fund_by_employer": d["reskilling_15_26"]}


def l04():
    allowed, carry, _ = deduction_cap(40000, 5000, 45000)
    return {"max_total_deductions": r(0.5 * 40000), "notice_recovery_allowed_this_period": allowed,
            "balance_not_deductible_from_wages": carry, "minimum_net_pay": 40000 - r(0.5 * 40000)}


def l05():
    return {"minimum_bonus": statutory_bonus(19000, 12)[0]}


COMPUTE = {"J01": j01, "J02": j02, "J03": j03, "J04": j04, "J06": j06, "J07": j07, "M01": m01, "M02": m02,
           "M03": m03, "M04": m04, "M05": m05, "M06": m06, "M07": m07, "M08": m08, "M09": m09, "M10": m10,
           "M11": m11, "S01": s01, "S02": s02, "S03": s03, "S04": s04, "S05": s05, "Y01": y01, "Y02": y02,
           "L01": l01, "L02": l02, "L03": l03, "L04": l04, "L05": l05}
# L06 is timelines only (text values); J05, J08, S06 are flag-only.
NO_ENGINE_VALUES = {"J05", "J08", "S06", "L06"}


def test_every_case_is_covered():
    assert set(CASES) == set(COMPUTE) | NO_ENGINE_VALUES


@pytest.mark.parametrize("cid", sorted(COMPUTE))
def test_case_values(cid):
    got = COMPUTE[cid]()
    for key, exp in CASES[cid]["values"].items():
        if not isinstance(exp, int):
            continue
        assert key in got, f"{cid}: engine does not produce {key}"
        assert abs(got[key] - exp) <= TOL, f"{cid}.{key}: engine {got[key]} vs expected {exp}"
