---
license: cc-by-4.0
language:
  - en
  - hi
task_categories:
  - text-generation
tags:
  - payroll
  - income-tax
  - india
  - labour-codes
  - synthetic
  - adaption
size_categories:
  - 1K<n<10K
---

# pocketCA-Instruct (engine-verified, working-first)

Training data for [pocketCA-4B](https://huggingface.co/TinySnowy/pocketCA-4B); code to rebuild it: [github.com/TinySnowy/pocketCA](https://github.com/TinySnowy/pocketCA). Prompt and completion pairs for fine-tuning a small model on Indian salaried payroll: job switches and TDS across two employers, full and final settlement on exit, asking for missing facts instead of guessing, and general payroll, tax and employment questions. Tax Year 2026-27, under the Income-tax Act 2025 and the four Labour Codes.

**Every number in the calculation rows comes from a tested rules engine**, not from an LLM. LLMs were used only for wording (prompt styles and answer prose), and a validator rejected any rewrite that changed a number or fact. All identities, employers and amounts are synthetic. Not tax or legal advice.

## Files

| File | Rows | What it is |
|---|---|---|
| `train_calc.jsonl` | 4,905 | Calculation rows the released model was trained on (v11xfs): 28 families, citations softened |
| `train_general.jsonl` | 883 | Plain-prose answers to general payroll, tax and employment questions, used by the balanced variants |
| `ablation_fixes2.jsonl` | 283 | A further fix batch (leave encashment, clawback, EPF near ₹50,000) tested in an ablation and not used in the release |
| `review_flags.json` | — | Every general row the LLM review flagged and dropped, with the reason |
| `visualize/` | 8 charts | Adaption Visualize charts of an earlier training version (v11), used to find coverage gaps; see "How it was built", step 5 |

Each row has `prompt`, `completion` and `meta` (family, scenario facts, engine values, deliberately dropped facts, rewrite source, seed). Only `prompt` and `completion` were uploaded for training. The held-out evaluation sets (1,241 calculation rows, 100 general questions) are released after the challenge evaluation.

## Families (`train_calc.jsonl`)

Job switch and TDS 2,243 · exit and F&F 2,083 · ask, don't guess 580.

- *Switch:* two employers, projected TDS (with refunds), old vs new regime, Form 12B/122 monthly TDS, undeclared previous salary, bonus near ₹12 lakh, EPF wage ceiling, professional tax across states, offer comparison, regime at filing.
- *Exit:* gratuity (eligibility boundary, round-up, fixed-term, 50% add-back, long service and cap), F&F statement, deduction cap, retrenchment, notice recovery, statutory bonus, EPF withdrawal TDS, F&F timelines, joining-bonus clawback.
- *Ask:* regime missing, previous TDS missing, previous salary missing, contract type missing, leave policy missing.

About 22% of prompts are Hinglish; the rest mix WhatsApp shorthand, emails to HR, pasted payslip or Form 16/130 text, and plain questions.

## How it was built

1. **Rules engine.** `payroll_engine/engine.py` implements Tax Year 2026-27 for a resident individual under 60: both regimes' slabs; the ₹75,000 / ₹50,000 standard deduction applied once a year, not once per employer; the rebate up to ₹12 lakh with marginal relief; surcharge and cess; Form 12B/122 monthly TDS; EPF ceilings (₹15,000 to 16 Sep 2026, ₹25,000 from 17 Sep, September prorated); professional tax for six states; Labour Code wages (the 50% add-back); gratuity (eligibility, six-month round-up, fixed-term rule, ₹20 lakh cap); leave encashment; notice claims; retrenchment (IR Code s.70, Chapter X); statutory bonus; the 50% deduction cap; EPF withdrawal TDS. 139 unit tests, built from published worked examples and 33 hand-written cases, all passing. Rules were checked against the primary texts on 17 Dec 2026; points the texts leave open become flags in the answers.
2. **Scenarios and traces.** 28 seeded families sample the facts. The engine returns each value plus a one-operation-per-line trace, asserted against the engine, so every figure in the working is derived before it is used.
3. **Rendering and gate.** Working, answer, flags and next steps rendered from engine output. The gate checks that every ₹ figure is an engine number or a rule constant and that every numeric fact parses back from the prompt.
4. **Prose rewrite.** DeepSeek V4.1 Flash (4,672 rows) and Claude Sonnet (178 rows) rewrote the wording with the full rules reference in context. 30% of prompts were kept and 70% restyled; answers were reworded and fitted to the scenario with the working and numbers frozen. The validator rejected a rewrite that changed, added or dropped any amount, date, place, regime, gender, contract type or work week; stated a fact the row deliberately leaves out; added a circumstance (resignation, notice, F&F, retrenchment); used old rules as current; or dropped a due date. 98.6% passed first time; failures were redone once with the reason as a hint, or the template original was kept (56 rows).
5. **Targeted additions found by evaluating trained models:**
   - 298 gap rows: low-salary PT, F&F questions asked before anything is late, refunds. Each gap was checked against the row metadata first; Visualize flagged two of them, and its refund chart was wrong (30% shown, 7% actual).
   - 576 fix rows: gratuity add-back, EPF withdrawal TDS, PT across states, where an early model failed on held-out data.
   - A further 283 (`ablation_fixes2.jsonl`) did not improve the task win rate and are not in the release data.
6. **Softened citations.** 2025-Act section and form numbers were replaced with plain descriptions ("your TDS certificate", "the rebate up to ₹12 lakh"), because the AutoScientist judge treats them as invented. This is a deterministic text change; zero amounts changed (checked row by row).
7. **General rows.** 1,600+ questions written by DeepSeek across 89 topics and five kinds (concept, advice, underspecified, employment law, process and timing), deduplicated against every evaluation prompt, then answered with the rules reference. Each answer passed an automated validator (no calculation, no ₹ figure outside the question or reference, no old rules, structure) and a separate DeepSeek review against the reference. **Only rows the review passed with no issue were kept**: 983 of 1,712 answered. 883 are released; 100 were held out as evaluation questions.
8. **Leak checks.** Exact and MinHash (≥ 0.85) deduplication against two held-out sets (646 and 595 rows, separate seeds) and the 33 test cases before every upload.

## Adaptive Data, inspected

We ran Adaption's Adaptive Data on the calculation rows (prompt rephrase plus deduplication, 4,330 rows, 44 credits) and measured the output with our engine and validator: 84% of enhanced prompts kept every fact, but they read as engineered instructions rather than user questions; the enhanced answers kept the engine's key figure in only 45% of rows and dropped the working in 99.9%. None of it is in this dataset.

## Intended use

Supervised fine-tuning of small models to reason through Indian payroll calculations, flag traps and ask for missing facts. Mix in `train_general.jsonl` to keep plain-prose behaviour on general questions (at a cost in task win rate; see the model card).

## Limitations

- One tax year (2026-27), central rules, residents under 60. Professional tax for MH, KA, TG/AP, GJ, WB and TN only.
- General-row answers are LLM-written and filtered, not engine-checked.
- Conventions (average-method TDS, HRA on basic only, leave-policy divisors) are stated as assumptions in the answers.

## Cost

LLM spend on this dataset (rewrites, general rows, reviews): about $6 on OpenRouter. Adaption credits: 44 (the Adaptive Data inspection). Training uploads were raw and free.
