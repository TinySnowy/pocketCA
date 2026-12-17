"""Check every number in an answer, not just the final one.

python scripts/check_numbers.py --heldout data/heldout/heldout.jsonl data/eval/<arm>.jsonl [more.jsonl ...]
python scripts/check_numbers.py --labels data/rows_v6_working.train.jsonl      # self-test on gold labels

1. Arithmetic: every "a op b = c" in the answer (and in the thinking, if any) is recomputed; a line is wrong if
   c is off by more than ₹1 (paise rounding). Date lines ("24 Oct 2018 + 7 years = ...") are skipped.
2. Provenance: every ₹ amount must come from somewhere: the prompt, a rule constant, the result of an
   arithmetic line in the same answer, or an engine value for the scenario. A misread input that is then
   computed "correctly" fails here.
3. All numbers right = the final answer (HEADLINE-STRICT) is right, no wrong line, no unexplained amount.
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))

from payroll_engine.parse import amounts, rupee_amounts  # noqa: E402
from gate import RULE_CONSTANTS, numeric_facts  # noqa: E402
from score_baseline import bootstrap  # noqa: E402
from score_eval import headline_ok  # noqa: E402

# slab bounds and thresholds an answer may quote without deriving them
CONSTANTS = RULE_CONSTANTS | {250000, 400000, 800000, 1000000, 1600000, 2000000, 2400000, 1275000, 5000000,
                              10000000, 20000000, 50000000, 1300000}
MONTHS = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{4}\b", re.I)   # a date
TOKEN = re.compile(r"(−\s*₹|-\s*₹)?₹?\s?(\d[\d,]*(?:\.\d+)?)(\s*%)?|([+×÷*/]|\s[−-]\s)")
OPS = {"+": "+", "×": "*", "*": "*", "÷": "/", "/": "/", "−": "-", "-": "-"}


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def _rhs(text: str):
    m = re.match(r"\s*(−|-)?\s*₹?\s?(\d[\d,]*(?:\.\d+)?)", text)
    if not m:
        return None
    return -_num(m.group(2)) if m.group(1) else _num(m.group(2))


def _expr(lhs: str, prev: float | None):
    """lhs → python expression, or None if it isn't a clean num-op-num chain (prose is ignored)."""
    parts = []
    for m in TOKEN.finditer(lhs):
        if m.group(4):
            parts.append(("op", OPS[m.group(4).strip()]))
        else:
            v = _num(m.group(2)) * (0.01 if m.group(3) else 1)
            parts.append(("num", -v if m.group(1) else v))
    if parts and parts[0][0] == "op" and prev is not None:
        parts.insert(0, ("num", prev))
    if len(parts) < 3 or [k for k, _ in parts] != ["num", "op"] * (len(parts) // 2) + ["num"]:
        return None
    return " ".join(repr(v) if k == "num" else v for k, v in parts)


def arithmetic(text: str):
    """[(line, computed, stated, ok)] for every checkable a-op-b=c segment."""
    out = []
    for line in text.splitlines():
        prev = None
        for seg in line.split(";"):
            if "=" not in seg or MONTHS.search(seg):
                continue
            lhs, rhs_text = seg.split("=", 1)
            lhs = lhs.rsplit(":", 1)[-1]
            stated = _rhs(rhs_text)
            e = _expr(lhs, prev)
            if stated is None or e is None:
                continue
            try:
                got = eval(e)  # noqa: S307 — numbers and + - * / only, built above
            except ZeroDivisionError:
                continue
            out.append((seg.strip(), got, stated, abs(got - stated) <= 1.0 + 1e-6 * abs(stated)))
            prev = stated
    return out


def check(row: dict, answer: str, reasoning: str = "", extra: list | None = None):
    text = reasoning + "\n" + answer
    lines = arithmetic(text)
    derived = {round(s) for _, _, s, _ in lines} | {int(abs(s)) for _, _, s, _ in lines}
    values = {abs(v) for v in row["meta"]["values"].values() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    allowed = (set(amounts(row["prompt"], min_value=1)) | set(numeric_facts(row["meta"]["facts"])) | CONSTANTS
               | {abs(x) for x in derived} | {round(v) for v in values} | set(row["meta"].get("engine_numbers", [])) | set(extra or []))
    unexplained = [x for x in rupee_amounts(text) if x >= 100 and not any(abs(x - a) <= 1 for a in allowed)]
    wrong = [l for l in lines if not l[3]]
    return {"lines": len(lines), "wrong": wrong, "unexplained": unexplained}


def report(name, results, heads):
    n = len(results)
    clean = [not r["wrong"] and not r["unexplained"] for r in results]
    allr = [c and h for c, h in zip(clean, heads) if h is not None]
    lines = sum(r["lines"] for r in results)
    wrong = sum(len(r["wrong"]) for r in results)
    print(f"== {name}  (n={n})")
    print(f"   arithmetic: {lines} lines checked, {wrong} wrong ({wrong / max(lines, 1):.1%}); "
          f"answers with a wrong line {sum(bool(r['wrong']) for r in results) / n:.0%}")
    print(f"   provenance: answers with an unexplained ₹ amount {sum(bool(r['unexplained']) for r in results) / n:.0%}")
    if allr:
        lo, hi = bootstrap([1.0 if x else 0.0 for x in allr])
        print(f"   ALL-NUMBERS-RIGHT {sum(allr) / len(allr):.0%} (95% CI {lo:.0%}–{hi:.0%}, n={len(allr)})"
              f"  | final answer right {sum(h for h in heads if h is not None) / len(allr):.0%}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--heldout", default=str(ROOT / "data/heldout/heldout.jsonl"))
    ap.add_argument("--labels", help="self-test: check the gold completions in a row file")
    ap.add_argument("--show", type=int, default=0, help="print N failing answers per file")
    ap.add_argument("--gold", action="store_true", help="self-test: check the held-out file's own gold answers")
    a = ap.parse_args()
    if a.labels:
        rows = [json.loads(l) for l in Path(a.labels).read_text().splitlines() if l.strip()]
        res = [check(r, r["completion"], r.get("reasoning", "")) for r in rows]
        report(f"labels {Path(a.labels).name}", res, [headline_ok(r, r["completion"]) for r in rows])
        fam = defaultdict(int)
        for r, x in zip(rows, res):
            if x["wrong"] or x["unexplained"]:
                fam[r["meta"]["family"]] += 1
        for r, x in [(r, x) for r, x in zip(rows, res) if x["wrong"] or x["unexplained"]][:a.show]:
            print("  ", r["meta"]["family"], [w[:3] for w in x["wrong"][:2]], x["unexplained"][:4])
        print("   failing by family:", dict(fam))
        return
    held = [json.loads(l) for l in Path(a.heldout).read_text().splitlines() if l.strip()]
    # full engine numbers incl. trace intermediates (scripts/rebuild_numbers.py); older held-out meta lacks them
    nums_file = Path(a.heldout).with_suffix(".numbers.json")
    nums = {int(k): v for k, v in json.loads(nums_file.read_text()).items()} if nums_file.exists() else {}
    if a.gold:
        res = [check(r, r["completion"], "", nums.get(i)) for i, r in enumerate(held)]
        report(f"gold {Path(a.heldout).name}", res, [headline_ok(r, r["completion"], nums.get(i)) for i, r in enumerate(held)])
        for r, x in [(r, x) for r, x in zip(held, res) if x["wrong"] or x["unexplained"]][:a.show]:
            print("  ", r["meta"]["family"], [w[:3] for w in x["wrong"][:2]], x["unexplained"][:4])
        return
    for path in a.files:
        ans = [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]
        ans = [x for x in ans if x["set"] == "heldout"]
        res, heads = [], []
        for x in ans:
            row = held[int(x["id"][1:])]
            res.append(check(row, x["answer"], x.get("reasoning", ""), nums.get(int(x["id"][1:]))))
            heads.append(headline_ok(row, x["answer"], nums.get(int(x["id"][1:]))))
        report(Path(path).stem, res, heads)
        for x, r in [(x, r) for x, r in zip(ans, res) if r["wrong"] or r["unexplained"]][:a.show]:
            print("  ", x["id"], [w[:3] for w in r["wrong"][:2]], r["unexplained"][:4])


if __name__ == "__main__":
    main()
