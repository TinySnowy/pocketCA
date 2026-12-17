"""Run the 33 test cases through local Ollama Qwen3.5-4B (CLAUDE.md section 8).

Usage: python scripts/run_baseline.py --config <name> [--ids J01 S02 ...]

*_rec configs use Qwen's recommended sampling from the Qwen3.5-4B model card (the fair baseline).
The original greedy configs (temperature 0) are kept for the record: with thinking on they looped.

Saves one JSON per case to data/baseline_raw/<config>/<id>.json with the full response
(including thinking). Resumable: cases with an existing output file are skipped.
"""
import argparse
import json
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "data" / "test_cases.json"
OUT_DIR = ROOT / "data" / "baseline_raw"
URL = "http://localhost:11434/api/chat"
MODEL = "qwen3.5:4b-mlx-bf16"
GREEDY = {"temperature": 0, "presence_penalty": 0, "num_ctx": 8192}
# Greedy + thinking looped (J01, J02 hit 7,500 tokens with no answer). Cap below num_ctx so a run
# stops cleanly; done_reason "length" = the model never finished.
GREEDY_THINK = {**GREEDY, "num_predict": 7500}
# Qwen3.5-4B model card: thinking (general) temp 1.0, top_p 0.95, top_k 20, min_p 0, presence 1.5;
# non-thinking (general) temp 0.7, top_p 0.8, top_k 20, min_p 0, presence 1.5. The card suggests
# 32,768 output tokens; 16k context is what fits beside the 9.5 GB model on a 16 GB Mac.
REC_THINK = {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "presence_penalty": 1.5,
             "num_ctx": 16384, "num_predict": 15000}
REC_NOTHINK = {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "presence_penalty": 1.5,
               "num_ctx": 8192}

CONFIGS = {
    "think_off": {"think": False, "system": None, "options": GREEDY},
    "think_on": {"think": True, "system": None, "options": GREEDY_THINK},
    "prompted_off": {"think": False, "system": "prompted", "options": GREEDY},
    "prompted_on": {"think": True, "system": "prompted", "options": GREEDY_THINK},
    "think_off_rec": {"think": False, "system": None, "options": REC_NOTHINK},
    "think_on_rec": {"think": True, "system": None, "options": REC_THINK},
    "prompted_off_rec": {"think": False, "system": "prompted", "options": REC_NOTHINK},
    "prompted_on_rec": {"think": True, "system": "prompted", "options": REC_THINK},
}


def system_prompt(kind):
    if kind is None:
        return None
    return (ROOT / "scripts" / "prompted_system.md").read_text()


def run(config: str, ids: list[str] | None):
    cfg = CONFIGS[config]
    out = OUT_DIR / config
    out.mkdir(parents=True, exist_ok=True)
    sys_msg = system_prompt(cfg["system"])
    cases = json.loads(CASES.read_text())
    if ids:
        cases = [c for c in cases if c["id"] in ids]
    for c in cases:
        path = out / f"{c['id']}.json"
        if path.exists():
            continue
        messages = ([{"role": "system", "content": sys_msg}] if sys_msg else []) + [
            {"role": "user", "content": c["prompt"]}]
        body = {"model": MODEL, "stream": False, "think": cfg["think"], "options": cfg["options"],
                "messages": messages}
        t0 = time.time()
        resp = requests.post(URL, json=body, timeout=3600)
        resp.raise_for_status()
        d = resp.json()
        rec = {"id": c["id"], "config": config, "request": body,
               "content": d["message"].get("content", ""),
               "thinking": d["message"].get("thinking", ""),
               "done_reason": d.get("done_reason"), "eval_count": d.get("eval_count"),
               "wall_s": round(time.time() - t0, 1)}
        path.write_text(json.dumps(rec, indent=2, ensure_ascii=False))
        print(f"{config} {c['id']} {rec['wall_s']}s {rec['eval_count']} tok {rec['done_reason']}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True, choices=CONFIGS)
    ap.add_argument("--ids", nargs="*")
    a = ap.parse_args()
    run(a.config, a.ids)
