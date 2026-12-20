"""Export the release training rows with metadata columns, for Adaption Visualize charts.

python scripts/visualize_export.py --train data/rows_v11xfs_w4.train.jsonl --out data/upload/v11xfs_w4_visualize.jsonl
"""
import argparse
import json
import re
from pathlib import Path

STATES = {"Maharashtra": r"maharashtra|mumbai|pune", "Karnataka": r"karnataka|bengaluru|bangalore",
          "Telangana/AP": r"telangana|hyderabad|andhra", "Tamil Nadu": r"tamil nadu|chennai", "West Bengal": r"west bengal|kolkata",
          "Gujarat": r"gujarat|ahmedabad", "Delhi": r"delhi", "Haryana": r"haryana|gurugram|gurgaon",
          "Uttar Pradesh": r"uttar pradesh|noida|lucknow", "Kerala": r"kerala|kochi", "Rajasthan": r"rajasthan|jaipur"}
HINGLISH = r"\b(hai|hain|kya|nahi|mera|meri|mujhe|kitna|kitni|kaise|bhai|yaar|toh|kar|raha|rahi|chahiye|wala|abhi|pehle|baad|kab)\b"
STYLE = {"casual": "chat message", "email": "email to HR", "hinglish": "chat message", "form130_part_b": "Form 130 / Form 16 text",
         "ais": "AIS / 26AS extract", "offer": "offer letter", "hr_letter": "HR letter", "letter": "relieving letter"}


def cols(r):
    m, p, c = r["meta"], r["prompt"], r["completion"]
    working = c.split("**Answer**")[0]
    answer = c.split("**Answer**", 1)[1] if "**Answer**" in c else ""
    states = [s for s, rx in STATES.items() if re.search(rx, p, re.I)]
    reg = m["facts"].get("regime") or ("old" if re.search(r"old regime", p, re.I) else "new" if re.search(r"new regime", p, re.I) else "not stated in prompt")
    ft = m["facts"].get("fixed_term")
    return {
        "prompt": p, "completion": c,
        "scope": {"switch": "job switch / TDS", "exit": "exit / F&F", "ask": "ask, don't guess"}[m["scope"]],
        "family": m["family"],
        "input_style": STYLE.get(m["template"], m["template"]),
        "language": "Hinglish" if len(re.findall(HINGLISH, p, re.I)) >= 2 else "English",
        "state": states[0] if len(states) == 1 else ("two states" if len(states) > 1 else "not stated"),
        "regime": reg,
        "contract_type": "not applicable" if ft is None else ("fixed-term" if ft else "permanent"),
        "missing_fact": ", ".join(m["dropped"]) or "none",
        "working_steps": len(re.findall(r"^\d+\. ", working, re.M)),
        "prompt_words": len(p.split()),
        "answer_words": len(c.split()),
        "flags": len(re.findall(r"^- ", answer.split("**What to do next**")[0], re.M)),
        "origin": "fix rows" if m.get("fix") else "gap rows" if m.get("gap") else "main sampler",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = [cols(json.loads(l)) for l in Path(a.train).read_text().splitlines() if l.strip()]
    Path(a.out).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
    print(len(rows), "rows →", a.out)


if __name__ == "__main__":
    main()
