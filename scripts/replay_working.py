"""Regenerate the **Working** block of training rows from their seeds, for the same scenarios.

python scripts/replay_working.py --train data/release/train_calc.jsonl --check            # replay must match stored Working
python scripts/replay_working.py --train data/release/train_calc.jsonl --out new.jsonl   # splice in the current trace

Each row was made by one of three seeded generators (seed 6: generate.py, 300: generate_gaps.py, 400:
generate_fixes.py) with its own child seed, so replaying a generator's loop reproduces every scenario exactly. Trace
changes don't consume random numbers, so the scenario stays identical; only the Working text can change. Prompts and
the rest of each (rewritten) completion are kept as they are.
"""
import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import generate as gen                      # noqa: E402
from soften_citations import apply as soften   # noqa: E402
import generate_gaps as gaps                # noqa: E402
import generate_fixes as fixes              # noqa: E402
from payroll_engine.families import exit as ex, more as mo   # noqa: E402


def stream(seed: int, upto: int):
    """Rows of one generator run, in order (index → Row)."""
    rng = random.Random(seed)
    out = []
    if seed == 6:
        samplers, weights = zip(*gen.FAMILIES)
        for _ in range(upto + 1):
            f = rng.choices(samplers, weights)[0]
            out.append(f(random.Random(rng.getrandbits(64))))
    elif seed == 300:
        for _tag, n, fn in gaps.PLAN:
            for _ in range(n):
                out.append(fn(random.Random(rng.getrandbits(64))))
    elif seed == 400:                       # same loop as generate_fixes.main, n=200
        child = lambda: random.Random(rng.getrandbits(64))
        n = 200
        while sum(r.family == "gratuity_addback" for r in out) < n:
            r = ex.gratuity_case(child())
            if r.family == "gratuity_addback" and any("Add-back:" in l and "= ₹0" not in l for l in r.calc):
                out.append(r)
        quota, got = n // 4, Counter()
        while sum(got.values()) < 4 * quota:
            r = mo.epf_withdrawal(child())
            k = fixes.epf_case(r)
            if got[k] < quota:
                got[k] += 1; out.append(r)
        out += [mo.pt_two_states(child()) for _ in range(n)]
    return out


def working(row) -> str:
    return "**Working**\n" + "\n".join(f"{i}. {l}" for i, l in enumerate(row.calc, 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--families", default="exit_epf_withdrawal,exit_fnf_timelines,gratuity_boundary,gratuity_long,"
                                           "gratuity_round_up,gratuity_fixed_term,gratuity_addback,switch_pt_states")
    ap.add_argument("--check", action="store_true", help="only report whether the replay matches the stored Working")
    ap.add_argument("--out")
    ap.add_argument("--soften", action="store_true", help="apply the release citation softening (tax sections) to the new Working")
    ap.add_argument("--all", action="store_true", help="every family")
    a = ap.parse_args()
    fams = set(a.families.split(","))
    if a.all:
        fams = {json.loads(l)["meta"]["family"] for l in Path(a.train).read_text().splitlines() if l.strip()}
    rows = [json.loads(l) for l in Path(a.train).read_text().splitlines() if l.strip()]
    need = {}
    for r in rows:
        if r["meta"]["family"] in fams:
            need.setdefault(r["meta"]["seed"], set()).add(r["meta"]["idx"])
    streams = {s: stream(s, max(ix)) for s, ix in need.items()}
    stats, changed = Counter(), 0
    for r in rows:
        m = r["meta"]
        if m["family"] not in fams:
            continue
        new = streams[m["seed"]][m["idx"]]
        assert new.family == m["family"], (m["seed"], m["idx"], new.family, m["family"])
        assert new.values == m["values"] and new.facts == m["facts"], (m["seed"], m["idx"])
        old_w, rest = r["completion"].split("\n\n**Answer**", 1)
        w = soften(working(new)) if a.soften else working(new)
        stats["same" if w == old_w else "different"] += 1
        if not a.check and w != old_w:
            r["completion"] = w + "\n\n**Answer**" + rest
            m["working_v2"] = True
            changed += 1
    print(dict(stats), f"({sum(stats.values())} rows in {len(fams)} families)")
    if a.out:
        Path(a.out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
        print(f"replaced the Working of {changed} rows → {a.out}")


if __name__ == "__main__":
    main()
