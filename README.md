# pocketCA-4B

**Salary, switches and settlements, worked out for India.** pocketCA-4B, fine-tuned from Qwen3.5-4B with Adaption's AutoScientist, works out the money side of a salaried working life: the tax across employers, bonuses and regime choice, offers compared on real take-home pay, professional tax and PF, and everything owed when you leave, from gratuity and final settlement to EPF withdrawal. It reads questions the way people send them (WhatsApp shorthand, Hinglish, pasted Form 130s, HR emails), shows its working before the answer, and asks for missing facts instead of guessing.

**Why it matters.** For India's salaried workforce, the gap between what an offer letter promises and what reaches the bank account is governed by layers of tax, payroll and labour rules that almost no one can check. Every payslip, bonus, job offer, regime choice and exit involves multi-step calculations where one wrong assumption costs real money: a routine mid-year job switch can leave ₹1.5 lakh owed at filing that neither employer flagged. A CA is expensive and out of reach for most, HR is often wrong or conflicted, and general AI models fail at exactly this: they guess instead of calculating, can't chain the steps, and answer with rules the Income-tax Act 2025 and the Labour Codes have just rewritten. Base Qwen3.5-4B gets these questions fully right 1% of the time; pocketCA-4B gets 96%.

**Every number in the training data comes from the rules engine in this repo, never from an LLM.**

**Videos:** [Quick solution walkthrough](https://youtu.be/1_G7MMd2UUc) · [Live demo of the chat](https://youtu.be/RjR39Ke4Lfk).

| | Base Qwen3.5-4B | pocketCA-4B |
|---|---|---|
| AutoScientist task win rate vs base (Gemini 3.1 Pro judge) | 7% | **93.3%** (best run 95.1%) |
| Final answer correct, 550 unseen questions (scored by code) | 1% | **96%** |
| Every number in the working correct | 0% | **94%** |

- Model: [Hugging Face](https://huggingface.co/TinySnowy/pocketCA-4B) · [Kaggle](https://www.kaggle.com/models/alokvernekar/pocketca-4b)
- Dataset: [Hugging Face](https://huggingface.co/datasets/TinySnowy/pocketCA-Instruct) · [Kaggle](https://www.kaggle.com/datasets/alokvernekar/pocketca-instruct)
- Full write-up (runs, ablations, judge replication, tradeoffs, charts): [docs/release/MODEL_CARD.md](docs/release/MODEL_CARD.md)

## How it works

1. **Rules engine** (`payroll_engine/`): Tax Year 2026-27 under the Income-tax Act 2025 and the Labour Codes, checked against the primary texts, 139 tests. Every function returns a value and its steps.
2. **Seeded scenarios:** 28 families across job switch and TDS, exit and F&F, and "ask, don't guess" rows where a fact that changes the number is missing.
3. **Working-first answers:** one calculation step per line, then the answer, flags and next steps, all rendered from engine output.
4. **Realistic prompts, frozen numbers:** an LLM restyles the questions and rewords the answers; a validator rejects any rewrite that changes a number or fact.
5. **AutoScientist** trains Qwen3.5-4B (LoRA) on the 4,905 rows; we score every model on held-out questions by code and with a replica of its judge, and fix the data where it fails.

## What we found

- **Working before the answer is the difference.** Trained answer-first, a model got about 5% of final answers right; working-first, 90%+ with the same content.
- **Writing out the decisions fixes the weak families.** Spelling out each test in the working (EPF withdrawal's three tests, the gratuity cap, weekdays in F&F deadlines) took accuracy from 92% to 96%.
- **The judge's knowledge is the ceiling.** In 13 of the 14 comparisons our model lost in a replica of the judge, its answer was correct; most were the judge calling 2025–26 law "hallucinated". Short source notes ("Finance Act 2025", "in force since 21 Nov 2025") cut those losses; we kept the current law.
- **General questions cost task score, not accuracy.** Adding 1,500 of Adaption's domain rows lifted the domain win rate from 0–3% (calculation-only models) to 29% and kept calculation accuracy at 97%, but the task win rate fell to 80%. We release the calculation model and report the tradeoff.
- **Visualize found real gaps.** Professional tax only ever at the top slab, and F&F questions only ever asked after a delay, became 298 targeted rows; a chart that was wrong (30% refunds vs 7% actual) was caught before acting.

## What's here

| Path | What it is |
|---|---|
| `payroll_engine/engine.py` | Rules engine, Tax Year 2026-27: both tax regimes, rebate and marginal relief, surcharge and cess, two-employer TDS, previous-employer declaration, EPF ceilings, professional tax (6 states), Labour Code wages, gratuity, leave encashment, notice claims, retrenchment, statutory bonus, deduction cap, EPF withdrawal TDS. Every function returns `(value, steps)` |
| `payroll_engine/trace.py` | One-operation-per-line working, asserted against the engine |
| `payroll_engine/families/` | 28 seeded scenario families (job switch, exit and F&F, ask-don't-guess) |
| `payroll_engine/render.py`, `prompts.py`, `parse.py` | Answer renderer, prompt composer (casual, email, Hinglish, document), amount parser |
| `tests/` | 139 tests: published worked examples, 33 hand-written cases, edge cases, generator and gate |
| `scripts/generate.py`, `gate.py`, `split.py` | Row generation, verification gate (every ₹ figure traced to the engine), held-out split with leak checks |
| `scripts/replay_working.py` | Regenerates the working of stored rows from their seeds, verified against the engine |
| `scripts/rewrite_deepseek.py`, `validate_rewrite.py` | LLM prose rewrite with frozen numbers, and the validator that rejects any changed fact |
| `scripts/soften_citations.py` | Deterministic citation softening (zero amounts changed) |
| `scripts/eval_hf.py`, `score_eval.py`, `check_numbers.py` | Batched evaluation, final-answer scoring, all-numbers check |
| `scripts/judge_neutral.py`, `judge_pairwise.py` | Pairwise LLM judge (replicating AutoScientist's), with cost guards |
| `scripts/visualize_export.py`, `make_charts.py` | Dataset export for Visualize, and the report charts |
| `scripts/merge_release.py` | Merge the AutoScientist LoRA into the base and smoke-test it |
| `notebooks/showcase_executed.ipynb` | Base vs pocketCA-4B on held-out questions, scored by code (50-question sample: base 6/50, pocketCA 49/50) |
| `docs/release/` | Model card, [INTEGRITY.md](docs/release/INTEGRITY.md) (every decision made to keep the scores honest), [ANALYSIS_NOTES.md](docs/release/ANALYSIS_NOTES.md) (raw tables), charts |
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
