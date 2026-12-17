"""Score baseline answers on the 30 numeric test cases (CLAUDE.md section 8).

python scripts/score_baseline.py --config think_off [--config think_on ...]

Per value: correct if any amount in the answer is within ₹1 (₹10 for amounts ≥ ₹1,000).
Lenient on purpose: the number only has to appear somewhere in the answer, so these scores are an
upper bound on base-model accuracy (which favours the base in the go/no-go call).
Skipped values: zeros, non-integers, values under ₹100 (counts like years or months), and values
already stated in the prompt (repeating a given number proves nothing).
Headline values count double. Flags and missing facts are not scored here.
"""
import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from payroll_engine.parse import amounts  # noqa: E402

HEADLINE = {
    "J01": {"inhand_month_avg", "inhand_year"}, "J02": {"inhand_difference"}, "J03": {"fixed_inhand_month_avg"},
    "J04": {"pro_rata_if_clause_were_pro_rata"}, "J06": {"statutory_wages_month"},
    "J07": {"gratuity_ctc_component_annual"}, "M01": {"net_if_corrected"}, "M02": {"net_if_corrected"},
    "M03": {"pt_year"}, "M04": {"pt_year"}, "M05": {"monthly_tds_dec_mar"}, "M06": {"saving"},
    "M07": {"exempt_hra_2026_27"}, "M08": {"total_with_cess"}, "M09": {"annual_saving"}, "M10": {"extra_tax"},
    "M11": {"tax_with_bonus"}, "S01": {"difference_A_minus_B_excl_bonus"}, "S02": {"tax_due"}, "S03": {"tax_due"},
    "S04": {"new_employer_monthly_tds"}, "S05": {"tds_with_pan"}, "Y01": {"extra_due"},
    "Y02": {"refund_if_switch_at_filing"}, "L01": {"gratuity", "net_of_three"}, "L02": {"gratuity"},
    "L03": {"retrenchment_compensation_15_26"}, "L04": {"notice_recovery_allowed_this_period"},
    "L05": {"minimum_bonus"},
}
BOOT = 2000


def tol(v: int) -> int:
    return 10 if abs(v) >= 1000 else 1


def scored_values(case: dict) -> dict:
    given = set(amounts(case["prompt"]))
    out = {}
    for k, v in case["values"].items():
        if not isinstance(v, int) or v == 0 or abs(v) < 100:
            continue
        if any(abs(abs(v) - g) <= tol(v) for g in given):
            continue
        out[k] = abs(v)
    return out


def score_case(case: dict, answer: str) -> dict:
    found = amounts(answer)
    vals = scored_values(case)
    rows = {k: any(abs(v - f) <= tol(v) for f in found) for k, v in vals.items()}
    w = {k: 2 if k in HEADLINE.get(case["id"], ()) else 1 for k in vals}
    return {"id": case["id"], "values": rows, "weight": w,
            "points": sum(w[k] for k, ok in rows.items() if ok), "max": sum(w.values()),
            "exact": bool(rows) and all(rows.values())}


def bootstrap(xs: list[float], seed: int = 0) -> tuple[float, float]:
    rng = random.Random(seed)
    means = sorted(sum(rng.choice(xs) for _ in xs) / len(xs) for _ in range(BOOT))
    return means[int(0.025 * BOOT)], means[int(0.975 * BOOT)]


def run(config: str) -> dict:
    cases = [c for c in json.loads((ROOT / "data" / "test_cases.json").read_text()) if c["numeric"]]
    results, missing = [], []
    for c in cases:
        p = ROOT / "data" / "baseline_raw" / config / f"{c['id']}.json"
        if not p.exists():
            missing.append(c["id"])
            continue
        rec = json.loads(p.read_text())
        r = score_case(c, rec["content"])
        r["finished"] = rec["done_reason"] == "stop"
        results.append(r)
    scorable = [r for r in results if r["max"]]
    exact = [1.0 if r["exact"] else 0.0 for r in scorable]
    vacc = [r["points"] / r["max"] for r in scorable]
    summary = {
        "config": config, "cases_answered": len(results), "cases_missing": missing,
        "unfinished": [r["id"] for r in results if not r["finished"]],
        "case_exact": sum(exact) / len(exact) if exact else None,
        "case_exact_ci95": bootstrap(exact) if len(exact) >= 2 else None,
        "weighted_value_acc": sum(vacc) / len(vacc) if vacc else None,
        "weighted_value_acc_ci95": bootstrap(vacc) if len(vacc) >= 2 else None,
        "by_stage": {}, "cases": results,
    }
    for stage in "JMSYL":
        sub = [r for r in scorable if r["id"].startswith(stage)]
        if sub:
            summary["by_stage"][stage] = {"n": len(sub), "exact": sum(r["exact"] for r in sub),
                                          "value_acc": round(sum(r["points"] / r["max"] for r in sub) / len(sub), 3)}
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", action="append", required=True)
    a = ap.parse_args()
    for cfg in a.config:
        s = run(cfg)
        (ROOT / "data" / f"baseline_scores_{cfg}.json").write_text(json.dumps(s, indent=2))
        print(f"== {cfg}: answered {s['cases_answered']}, missing {len(s['cases_missing'])}, unfinished {s['unfinished']}")
        if s["case_exact"] is None:
            continue
        lo, hi = s["case_exact_ci95"]
        vlo, vhi = s["weighted_value_acc_ci95"]
        print(f"   case exact      {s['case_exact']:.0%}  (95% CI {lo:.0%}–{hi:.0%})")
        print(f"   value accuracy  {s['weighted_value_acc']:.0%}  (95% CI {vlo:.0%}–{vhi:.0%}, headline ×2)")
        print("   by stage:", {k: f"{v['exact']}/{v['n']} exact, {v['value_acc']:.0%} values" for k, v in s["by_stage"].items()})
        for r in s["cases"]:
            if r["max"]:
                miss = [k for k, ok in r["values"].items() if not ok]
                print(f"   {r['id']} {'EXACT' if r['exact'] else '     '} {r['points']}/{r['max']}"
                      + (f"  missed: {', '.join(miss)}" if miss else ""))


if __name__ == "__main__":
    main()
