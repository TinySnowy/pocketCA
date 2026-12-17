# pocketCA-4B

A small (4B) payroll and tax model for India's salaried workforce, fine-tuned from Qwen3.5-4B with Adaption's AutoScientist. It reads questions the way people send them (WhatsApp shorthand, Hinglish, payslips, offer letters, TDS certificates, HR emails), shows its working before the answer, and asks for missing facts instead of guessing.

**Every number in the training data comes from the rules engine in this repo, never from an LLM.**

| | Base Qwen3.5-4B | pocketCA-4B |
|---|---|---|
| AutoScientist task win rate vs base (Gemini 3.1 Pro judge) | — | **93.3%** |
| Final answer correct, 550 unseen questions (scored by code) | 1% | **92%** |
| Every number in the working correct | 0% | **89%** |

- Model: [huggingface.co/TinySnowy/pocketCA-4B](https://huggingface.co/TinySnowy/pocketCA-4B) · [kaggle.com/models/alokvernekar/pocketca-4b](https://www.kaggle.com/models/alokvernekar/pocketca-4b)
- Dataset: [huggingface.co/datasets/TinySnowy/pocketCA-Instruct](https://huggingface.co/datasets/TinySnowy/pocketCA-Instruct) · [kaggle.com/datasets/alokvernekar/pocketca-instruct](https://www.kaggle.com/datasets/alokvernekar/pocketca-instruct)
- Full write-up (runs, ablations, judge replication, tradeoffs): [docs/release/MODEL_CARD.md](docs/release/MODEL_CARD.md)

## What's here

| Path | What it is |
|---|---|
| `payroll_engine/engine.py` | Rules engine, Tax Year 2026-27: both tax regimes, rebate and marginal relief, surcharge and cess, two-employer TDS, previous-employer declaration, EPF ceilings, professional tax (6 states), Labour Code wages, gratuity, leave encashment, notice claims, retrenchment, statutory bonus, deduction cap, EPF withdrawal TDS. Every function returns `(value, steps)` |
| `payroll_engine/trace.py` | One-operation-per-line working, asserted against the engine |
| `payroll_engine/families/` | 28 seeded scenario families (job switch, exit and F&F, ask-don't-guess) |
| `payroll_engine/render.py`, `prompts.py`, `parse.py` | Answer renderer, prompt composer (casual, email, Hinglish, document), amount parser |
| `tests/` | 139 tests: published worked examples, 33 hand-written cases, edge cases, generator and gate |
| `scripts/generate.py`, `gate.py`, `split.py` | Row generation, verification gate (every ₹ figure traced to the engine), held-out split with leak checks |
| `scripts/rewrite_deepseek.py`, `validate_rewrite.py` | LLM prose rewrite with frozen numbers, and the validator that rejects any changed fact |
| `scripts/soften_citations.py` | Deterministic citation softening (zero amounts changed) |
| `scripts/general_rows.py` | General-question rows: generation, validation, LLM review |
| `scripts/eval_hf.py`, `score_eval.py`, `check_numbers.py` | Batched evaluation, final-answer scoring, all-numbers check |
| `scripts/judge_neutral.py`, `judge_pairwise.py` | Pairwise LLM judge (replicating AutoScientist's), with cost guards |
| `scripts/merge_release.py` | Merge the AutoScientist LoRA into the base and smoke-test it |
| `notebooks/showcase_executed.ipynb` | Base vs pocketCA-4B on held-out questions, scored by code |
| `docs/rules_reference.md`, `docs/legal-check.md` | The rules with primary sources, and the legal check behind the engine's flags |

## Quickstart

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest                                   # 139 engine and pipeline tests
.venv/bin/python scripts/generate.py --seed 3 --n 20 --format working --out /tmp/rows.jsonl
```

Rows are deterministic from their seeds. The rewrite step needs an OpenRouter key in `.env` (`OPENROUTER_API_KEY=...`); its outputs are cached, so the released dataset rebuilds without new API calls.

## License and scope

Code and model: Apache-2.0. Dataset: CC BY 4.0. Rules as of 17 December 2026 (Income-tax Act 2025, the four Labour Codes); central rules only, residents under 60. **Not tax or legal advice.**
