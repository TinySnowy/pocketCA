"""Score eval_model.py answers against the engine (held-out rows) and the 33 test cases.

python scripts/score_eval.py data/eval/<name>.jsonl [more.jsonl ...]

Held-out rows: every engine value in meta.values (ints, non-zero, ≥ ₹100, not already in the prompt)
must appear in the answer within ₹1 (₹10 for amounts ≥ ₹1,000). Ask-don't-guess rows also need the
missing fact named. Same leniency as the baseline scorer, so base and tuned are compared alike.
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))

from payroll_engine.parse import amounts, rupee_amounts  # noqa: E402
from score_baseline import bootstrap, score_case  # noqa: E402

MISSING_CUES = {"regime": r"regime", "tds_old": r"tds|tax deducted", "prev_salary": r"previous|earlier|last (job|employer)",
                "prev_tds": r"tds", "fixed_term": r"fixed[- ]term|contract", "leave_basis": r"policy|basic|gross",
                "week_days": r"5[- ]day|6[- ]day|work(ing)? week|days a week",
                "establishment": r"factory|mine|plantation"}


# The value(s) each family's headline must state (absolute values; refunds count as their size).
HEADLINE_KEYS = {
    "switch_two_employers": ["balance"], "switch_projected_tds": ["balance"], "switch_old_regime": ["balance_old"],
    "switch_form122": ["monthly_tds"], "switch_bonus_near_12L": ["extra_tax"],
    "fnf_statement": ["gratuity_payable_separately"], "deduction_cap": ["allowed"], "exit_retrenchment": ["comp_26"],
    "exit_notice_recovery": ["net_pay"], "exit_statutory_bonus": ["bonus"],
    "ask_switch_regime": ["balance_new", "balance_old"], "ask_switch_prev_tds": ["balance_if_normal", "balance_if_nil"],
    "ask_form122_prev_salary": ["monthly_tds_this_job_only"], "ask_gratuity_contract_type": ["gratuity_fixed_term"],
    "ask_leave_policy": ["on_basic", "on_gross"],
    "switch_form122_undeclared": ["shortfall"], "switch_epf_ceiling": ["pf_after"], "switch_pt_states": ["pt_total"],
    "switch_offer_compare": ["inhand_A", "inhand_B"], "switch_regime_at_filing": ["refund"],
    "exit_epf_withdrawal": ["tds"], "exit_clawback": ["pro_rata"],
}


ZERO_WORDS = re.compile(r"₹\s?0\b|\bnil\b|\bno(thing)?\b[^.]{0,40}\b(due|to pay|payable|needed|tds|gratuity|tax)\b|"
                        r"not (yet )?eligible|tax-free|already cover|covers your tax|short of the qualifying", re.I)
DATE_RE = re.compile(r"\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}\b")


def _head(text: str) -> str:
    body = text.split("**Answer**", 1)[1] if "**Answer**" in text else text   # working-first answers
    return body.strip().split("\n\n")[0]


def headline_ok(row: dict, answer: str, extra: list | None = None) -> bool | None:
    """Strict: the answer's first paragraph (its headline) states every headline value. Only meaningful for
    answers in our format (tuned models); free-form answers need the LLM judge to find the conclusion.
    When the right headline figure is ₹0, the headline must say so in words, and any non-zero amount it gives must
    be a genuine figure for the scenario (prompt, engine, rule constant), e.g. a labelled conditional. When the
    conclusion is a date (F&F timelines), every date in the gold headline must appear. `extra`: the row's full engine
    numbers (scripts/rebuild_numbers.py)."""
    fam = row["meta"]["family"]
    keys = HEADLINE_KEYS.get(fam) or (["gratuity"] if fam.startswith("gratuity_") else [])
    vals = [abs(row["meta"]["values"][k]) for k in keys if row["meta"]["values"].get(k)]
    head_text = _head(answer)
    if vals:
        head = amounts(head_text)
        return all(any(abs(v - h) <= tol(v) for h in head) for v in vals)
    gold_dates = DATE_RE.findall(_head(row["completion"]))
    if gold_dates:
        return all(d in head_text for d in gold_dates)
    if keys and all(row["meta"]["values"].get(k) == 0 for k in keys if k in row["meta"]["values"]):
        from gate import RULE_CONSTANTS   # noqa: E402 (late import: gate imports this module's neighbours)
        allowed = (set(amounts(row["prompt"], min_value=1)) | set(row["meta"].get("engine_numbers", []))
                   | set(extra or []) | RULE_CONSTANTS | {abs(v) for v in row["meta"]["values"].values()
                                                          if isinstance(v, (int, float)) and not isinstance(v, bool)})
        stray = [x for x in rupee_amounts(head_text) if x >= 100 and not any(abs(x - a) <= tol(x) for a in allowed)]
        return bool(ZERO_WORDS.search(head_text)) and not stray
    return None


def tol(v: int) -> int:
    return 10 if v >= 1000 else 1


def score_row(row: dict, answer: str) -> dict:
    given = set(amounts(row["prompt"]))
    exp = {k: abs(v) for k, v in row["meta"]["values"].items()
           if isinstance(v, int) and not isinstance(v, bool) and abs(v) >= 100
           and not any(abs(abs(v) - g) <= tol(abs(v)) for g in given)}
    found = amounts(answer)
    hits = {k: any(abs(v - f) <= tol(v) for f in found) for k, v in exp.items()}
    missing_ok = all(re.search(MISSING_CUES.get(d, re.escape(d)), answer, re.I) for d in row["meta"]["dropped"])
    # nothing checkable (e.g. the correct answer is ₹0 and nothing is missing): not scorable, not a pass
    scorable = bool(hits) or bool(row["meta"]["dropped"])
    return {"value_acc": (sum(hits.values()) / len(hits)) if hits else None, "scorable": scorable,
            "exact": (all(hits.values()) if hits else True) and missing_ok, "missing_ok": missing_ok}


def main():
    args = sys.argv[1:]
    hfile = ROOT / "data/heldout/heldout.jsonl"
    if "--heldout" in args:   # e.g. --heldout data/heldout/heldout_v2.jsonl
        i = args.index("--heldout"); hfile = Path(args[i + 1]); args = args[:i] + args[i + 2:]
    held = [json.loads(l) for l in hfile.read_text().splitlines() if l.strip()]
    nf = hfile.with_suffix(".numbers.json")
    nums = {int(k): v for k, v in json.loads(nf.read_text()).items()} if nf.exists() else {}
    cases = {c["id"]: c for c in json.loads((ROOT / "data/test_cases.json").read_text())}
    for path in args:
        ans = [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]
        by_scope, by_family, exact_all = defaultdict(list), defaultdict(list), []
        strict, strict_scope, strict_fam = [], defaultdict(list), defaultdict(list)
        case_exact = []
        for a in ans:
            if a["set"] == "heldout":
                row = held[int(a["id"][1:])]
                s = score_row(row, a["answer"])
                h = headline_ok(row, a["answer"], nums.get(int(a["id"][1:])))
                if h is not None:
                    strict.append(1.0 if h else 0.0)
                    strict_scope[row["meta"]["scope"]].append(h)
                    strict_fam[row["meta"]["family"]].append(h)
                if not s["scorable"]:
                    continue
                exact_all.append(1.0 if s["exact"] else 0.0)
                by_scope[row["meta"]["scope"]].append(s["exact"])
                by_family[row["meta"]["family"]].append(s["exact"])
            elif cases[a["id"]]["numeric"]:
                r = score_case(cases[a["id"]], a["answer"])
                if r["max"]:
                    case_exact.append(1.0 if r["exact"] else 0.0)
        lo, hi = bootstrap(exact_all)
        print(f"== {Path(path).stem}")
        print(f"   held-out exact {sum(exact_all) / len(exact_all):.0%} (95% CI {lo:.0%}–{hi:.0%}, n={len(exact_all)})"
              + "  | " + ", ".join(f"{k} {sum(v) / len(v):.0%}" for k, v in sorted(by_scope.items())))
        if strict:
            slo, shi = bootstrap(strict)
            print(f"   HEADLINE-STRICT {sum(strict) / len(strict):.0%} (95% CI {slo:.0%}–{shi:.0%}, n={len(strict)})"
                  + "  | " + ", ".join(f"{k} {sum(v) / len(v):.0%}" for k, v in sorted(strict_scope.items())))
            print("   strict by family:", ", ".join(f"{k} {sum(v) / len(v):.0%}" for k, v in sorted(strict_fam.items())))
        if case_exact:
            print(f"   33-case exact {sum(case_exact) / len(case_exact):.0%} ({int(sum(case_exact))}/{len(case_exact)})")
        print("   by family:", ", ".join(f"{k} {sum(v) / len(v):.0%}" for k, v in sorted(by_family.items())))


if __name__ == "__main__":
    main()
