"""Report charts from the training rows and measured results.

python scripts/make_charts.py   →  docs/release/charts/*.png

Dataset charts are counted from data/upload/v11xfs_w4_visualize.jsonl (built by visualize_export.py from the release
rows). Result charts use the measured numbers in RESULTS below (sources: docs/release/ANALYSIS_NOTES.md and the
AutoScientist run list); nothing is estimated.
"""
import json
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/release/charts"
SCOPE_COL = {"job switch / TDS": "#2f6fb0", "exit / F&F": "#d0782a", "ask, don't guess": "#3a9a5b"}

# Official AutoScientist charts, all on the same 4,905 calculation rows (w2) + Adaption domain rows.
DOSE = [(0, 92.3, 3), (1500, 80.0, 29), (4000, 72.8, 37)]
# Final answer correct on the 550 held-out questions (score_eval.py, headline-strict).
ACCURACY = [("Base\nQwen3.5-4B", 1), ("AutoScientist\nrun 1", 84), ("+ fix rows", 92), ("+ softened\ncitations", 92),
            ("+ trace\nfixes", 96), ("+ provenance,\nr 64 (released)", 96)]
# Same 550 questions by input style (ANALYSIS_NOTES.md): base vs trace-fix model.
STYLE = [("Casual / WhatsApp", 329, 2, 95), ("Hinglish", 81, 0, 95), ("Email to HR", 78, 0, 99),
         ("Form 130 Part B", 20, 0, 100), ("HR letter", 15, 0, 100), ("Offer letter", 12, 0, 100),
         ("AIS extract", 10, 0, 90), ("Relieving letter", 5, 0, 100)]
# 14 non-wins of the trace-fix model in the replicated judge (200 held-out questions).
LOSSES = [("Judge's outdated knowledge\n(2025/2026 rules called \"hallucinated\")", 8),
          ("Judge preferred HR practice\nover the law", 4), ("Language mismatch", 1), ("Genuine model error", 1)]


def style():
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "figure.dpi": 150, "savefig.bbox": "tight"})


def save(fig, name):
    fig.savefig(OUT / name)
    plt.close(fig)
    print("wrote", OUT / name)


def families(rows):
    c = Counter((r["scope"], r["family"]) for r in rows)
    order = sorted(c, key=lambda k: (list(SCOPE_COL).index(k[0]), -c[k]))
    fig, ax = plt.subplots(figsize=(8, 8.5))
    ax.barh([f for _, f in order][::-1], [c[k] for k in order][::-1], color=[SCOPE_COL[s] for s, _ in order][::-1])
    for i, k in enumerate(order[::-1]):
        ax.text(c[k] + 4, i, str(c[k]), va="center", fontsize=8)
    for s, col in SCOPE_COL.items():
        ax.bar(0, 0, color=col, label=f"{s} ({sum(v for (sc, _), v in c.items() if sc == s):,})")
    ax.legend(loc="lower right", frameon=False)
    ax.set_xlabel("training rows")
    ax.set_title(f"{len(c)} scenario families, {len(rows):,} engine-verified rows")
    save(fig, "families.png")


def steps(rows):
    fig, ax = plt.subplots(figsize=(7, 3.8))
    bins = range(0, 60, 2)
    for s, col in SCOPE_COL.items():
        ax.hist([r["working_steps"] for r in rows if r["scope"] == s], bins=bins, alpha=0.6, color=col, label=s)
    med = sorted(r["working_steps"] for r in rows)[len(rows) // 2]
    ax.axvline(med, color="k", ls="--", lw=1)
    ax.text(med + 0.5, ax.get_ylim()[1] * 0.92, f"median {med}", fontsize=9)
    ax.set_xlabel("calculation steps written out before the answer")
    ax.set_ylabel("rows")
    ax.legend(frameon=False)
    ax.set_title("Every answer shows its working, one operation per line")
    save(fig, "working_steps.png")


def inputs(rows):
    c = Counter((r["input_style"], r["language"]) for r in rows)
    styles = sorted({s for s, _ in c}, key=lambda s: sum(v for (t, _), v in c.items() if t == s))
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    en = [c[(s, "English")] for s in styles]
    hi = [c[(s, "Hinglish")] for s in styles]
    ax.barh(styles, en, color="#8aa4c8", label="English")
    ax.barh(styles, hi, left=en, color="#c8745a", label="Hinglish")
    for i, (a, b) in enumerate(zip(en, hi)):
        ax.text(a + b + 25, i, f"{a + b:,}  ({b} Hinglish)", va="center", fontsize=8)
    ax.set_xlabel("rows")
    ax.set_xlim(0, max(e + h for e, h in zip(en, hi)) * 1.3)
    ax.legend(frameon=False, loc="lower right")
    ax.set_title(f"Messy real-world input: chats, HR emails, pasted documents; {sum(hi) / len(rows):.0%} Hinglish")
    save(fig, "input_styles.png")


def ask(rows):
    names = {"regime": "tax regime", "leave_basis": "leave encashment basis", "fixed_term": "permanent vs fixed-term",
             "tds_old": "previous employer's TDS", "prev_salary, prev_tds": "previous salary and TDS",
             "establishment": "establishment type", "week_days": "office work week"}
    c = Counter(r["missing_fact"] for r in rows if r["missing_fact"] != "none")
    keys = [k for k, _ in c.most_common()]
    fig, ax = plt.subplots(figsize=(7, 3.4))
    ax.barh([names.get(k, k) for k in keys][::-1], [c[k] for k in keys][::-1], color=SCOPE_COL["ask, don't guess"])
    for i, k in enumerate(keys[::-1]):
        ax.text(c[k] + 1, i, str(c[k]), va="center", fontsize=8)
    ax.set_xlabel("rows")
    ax.set_title(f"Ask, don't guess: {sum(c.values())} rows where a fact that changes the number is missing")
    save(fig, "ask_missing_facts.png")


def dose():
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    x = [d for d, _, _ in DOSE]
    ax.plot(x, [t for _, t, _ in DOSE], "o-", color="#2f6fb0", label="task win rate (our held-out split)")
    ax.plot(x, [d for _, _, d in DOSE], "s-", color="#c8745a", label="domain win rate (Adaption's Personal Finance set)")
    for xi, t, d in DOSE:
        ax.annotate(f"{t:.1f}%", (xi, t), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8)
        ax.annotate(f"{d}%", (xi, d), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8)
    ax.set_xticks(x, ["0", "1,500", "4,000"])
    ax.set_xlabel("Adaption domain rows added to the 4,905 calculation rows")
    ax.set_ylabel("win rate vs base (%)")
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, loc="center right")
    ax.set_title("Official AutoScientist charts: task vs domain")
    save(fig, "task_vs_domain.png")


def accuracy():
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    labels, vals = zip(*ACCURACY)
    bars = ax.bar(labels, vals, color=["#999"] + ["#2f6fb0"] * (len(vals) - 2) + ["#c8745a"])
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v}%", ha="center", fontsize=9)
    ax.set_ylim(0, 105)
    ax.set_ylabel("final answer correct (%)")
    plt.xticks(fontsize=8)
    ax.set_title("550 unseen held-out questions, scored by code against the rules engine")
    save(fig, "accuracy.png")


def robustness():
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    labels = [f"{s}\n(n={n})" for s, n, _, _ in STYLE]
    xs = range(len(STYLE))
    ax.bar([x - 0.2 for x in xs], [b for *_, b, _ in STYLE], 0.4, color="#999", label="base Qwen3.5-4B")
    ax.bar([x + 0.2 for x in xs], [t for *_, t in STYLE], 0.4, color="#2f6fb0", label="fine-tuned (trace fixes)")
    ax.set_xticks(list(xs), labels, fontsize=8, rotation=30, ha="right")
    ax.set_ylim(0, 100)
    ax.set_ylabel("final answer correct (%)")
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2)
    ax.set_title("Accuracy holds across input styles", pad=34)
    save(fig, "robustness_by_style.png")


def losses():
    fig, ax = plt.subplots(figsize=(6.5, 3))
    labels, vals = zip(*LOSSES)
    ax.barh(labels[::-1], vals[::-1], color=["#c44", "#999", "#bbb", "#d0a030"][::-1])
    for i, v in enumerate(vals[::-1]):
        ax.text(v + 0.1, i, str(v), va="center", fontsize=9)
    ax.set_xlabel("non-wins out of 200 (replicated Gemini 3.1 Pro judge)")
    ax.set_title("Why the remaining comparisons were lost: our answer was correct in 13 of 14")
    save(fig, "judge_losses.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    style()
    rows = [json.loads(l) for l in open(ROOT / "data/upload/v11xfs_w4_visualize.jsonl")]
    families(rows); steps(rows); inputs(rows); ask(rows)
    dose(); accuracy(); robustness(); losses()


if __name__ == "__main__":
    main()
