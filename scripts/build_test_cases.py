"""Parse docs/test-cases.md into data/test_cases.json (the machine-readable 33-case set)."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "test-cases.md"
OUT = ROOT / "data" / "test_cases.json"

SECTION_KEYS = {
    "**Expected values**": "values",
    "**Expected flags**": "flags",
    "**Expected missing-fact flags**": "missing_facts",
}


def parse_value(raw: str):
    raw = raw.strip()
    if re.fullmatch(r"-?\d+", raw):
        return int(raw)
    return raw


def parse(text: str) -> list[dict]:
    cases = []
    for block in re.split(r"^## ", text, flags=re.M)[1:]:
        lines = block.splitlines()
        cid, stage, family = [p.strip() for p in lines[0].split("·")]
        case = {"id": cid, "stage": stage, "family": family, "prompt": "",
                "values": {}, "flags": [], "missing_facts": [], "note": ""}
        mode = None
        prompt_lines = []
        for line in lines[1:]:
            s = line.strip()
            if s == "**Prompt**":
                mode = "prompt"
            elif s in SECTION_KEYS:
                mode = SECTION_KEYS[s]
            elif s.startswith("Note:"):
                case["note"] = s[len("Note:"):].strip()
                mode = None
            elif mode == "prompt" and s.startswith(">"):
                prompt_lines.append(s[1:])
            elif mode == "values" and s.startswith("- `"):
                m = re.match(r"- `([^`]+)`:\s*(.*)", s)
                case["values"][m.group(1)] = parse_value(m.group(2))
            elif mode in ("flags", "missing_facts") and s.startswith("- "):
                case[mode].append(s[2:])
        case["prompt"] = "\n".join(prompt_lines).strip()
        # flag-only cases (J05, J08, S06) carry a single "computations" entry instead of values
        case["numeric"] = "computations" not in case["values"]
        cases.append(case)
    return cases


def main():
    cases = parse(SRC.read_text())
    assert len(cases) == 33, f"expected 33 cases, got {len(cases)}"
    assert sum(c["numeric"] for c in cases) == 30, "expected 30 numeric cases"
    OUT.write_text(json.dumps(cases, indent=2, ensure_ascii=False))
    print(f"wrote {len(cases)} cases to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    sys.exit(main())
