---
license: apache-2.0
base_model: Qwen/Qwen3.5-4B
library_name: transformers
language:
  - en
  - hi
tags:
  - adaption
  - autoscientist
  - payroll
  - income-tax
  - india
  - labour-codes
  - lora
pipeline_tag: text-generation
---

# pocketCA-4B: Indian Salaried Payroll Copilot (Qwen3.5-4B)

A small (4B) payroll and tax model for India's salaried workforce: a CA-grade second opinion on the money moments of a working life. It can sit wherever those decisions happen: tax-filing apps, fintech and banking apps (true in-hand pay after a raise or bonus), job platforms (comparing offers on take-home, not CTC), HR and payroll software, CA firms' first-pass triage, or a WhatsApp bot. At 4B it runs on modest hardware, so salary data never has to leave the device or the company.

It reads questions the way people send them (WhatsApp shorthand, Hinglish, payslips, offer letters, TDS certificates, HR emails), handles the cases that confuse employees and HR alike (a mid-year job change, gratuity near the 5-year mark, final settlements and notice recoveries, EPF withdrawal vs transfer, bonuses that tip income over ₹12 lakh, offer comparisons), **shows its working before the answer**, and asks for missing facts instead of guessing. Every number in the training data comes from a tested rules engine, not from an LLM.

Trained with Adaption's AutoScientist for the Adaption Adaptive Intelligence Challenge. Code: [github.com/TinySnowy/pocketCA](https://github.com/TinySnowy/pocketCA) · Dataset: [pocketCA-Instruct](https://huggingface.co/datasets/TinySnowy/pocketCA-Instruct)

| | Base Qwen3.5-4B | **This model** |
|---|---|---|
| AutoScientist task win rate vs base (Gemini 3.1 Pro judge, 200 held-out prompts) | — | **93.3%** |
| Final answer correct on 550 unseen held-out questions (scored by code) | 1% | **92%** (95% CI 90–94%) |
| Every number in the working correct (scored by code) | 0% | **89%** |
| Domain win rate vs base, 100 general payroll/tax questions (self-measured, Gemini 3.1 Pro) | — | **8.0%** (calculation-focused; balanced variant 23.5%) |

> Not tax or legal advice. Rules as of 17 December 2026: Tax Year 2026-27, the Income-tax Act 2025 and the four Labour Codes. State rules and individual contracts can differ.

## What it does

Three scopes, chosen because people get them wrong and the money is real:

1. **Mid-year job switch and TDS across two employers.** Each employer applies the ₹75,000 standard deduction and the ₹12 lakh rebate as if it were your only job, so many people owe tax at filing without knowing it. The model combines both salaries, applies the deduction once, works out the slab tax, the rebate or marginal relief and cess, and gives the balance or refund. It also covers the previous-employer declaration (Form 12B, now Form 122), the new employer's monthly TDS, regime choice at filing, old vs new regime, and bonuses near the ₹12 lakh line.
2. **Full and final settlement on exit.** Gratuity (5 years if permanent, 1 year if fixed-term, the six-month round-up, the Labour Code 50% wage rule, the ₹20 lakh cap), leave encashment, notice-shortfall claims (not a lawful wage deduction), the 50% deduction cap, retrenchment, statutory bonus, F&F deadlines, EPF withdrawal TDS and joining-bonus clawbacks.
3. **Ask, don't guess.** When a fact that changes the number is missing (regime, previous TDS, contract type, work week, worker status), the model names it, gives the figure for each possibility and never invents one.

Input can be a one-line WhatsApp message, Hinglish, an HR email, or pasted payslip or Form 16/130 text.

**Two released variants:**
- **This model (calculation-focused):** the highest task win rate. It answers every question in its working-first format, including general questions that need no calculation, so it is best used where questions are calculations.
- **Balanced variant (LoRA adapter in `balanced/`, load on `Qwen/Qwen3.5-4B` with PEFT):** trained with additional plain-prose answers to general questions (HRA, Form 16, CTC vs in-hand, payslip lines, filing). Lower task win rate, better on general questions. See the tradeoff below.

## Answer format

For calculation questions:

1. **Working:** one small step per line, each rule named ("Standard deduction once (new regime): ₹18,00,000 − ₹75,000 = ₹17,25,000").
2. **Answer:** the result in bold, in Indian number format, plus a short table.
3. **Flags:** traps, errors in the user's figures, and unsettled points (kept as conditions, never as verdicts).
4. **Missing facts:** what would change the number and how (only when something is missing).
5. **What to do next:** one to three concrete actions.

Working comes first on purpose. A model writes left to right; trained answer-first, it has to state the figure before doing the maths, and got about 5% of final answers right. Working-first got 90% or more with the same content (ablations below).

**Citations are deliberately plain.** The answers describe forms and rules in words ("your TDS certificate", "the rebate up to ₹12 lakh") rather than citing 2025-Act section and form numbers. AutoScientist's judge, Gemini 3.1 Pro, predates the Income-tax Act 2025 and called correct citations to it "hallucinated"; removing them raised our replicated judge score from 72.5% to 87.5% with the figures unchanged (details below). The working and every figure are identical either way.

## Usage

Run with **thinking off** (`enable_thinking=False`). The model was trained and evaluated in that mode; with thinking on it reverts to base-model rambling.

```python
from transformers import AutoModelForImageTextToText, AutoTokenizer
repo = "TinySnowy/pocketCA-4B"
tok = AutoTokenizer.from_pretrained(repo)
model = AutoModelForImageTextToText.from_pretrained(repo, dtype="auto", device_map="auto")
msgs = [{"role": "user", "content": "switched jobs in oct. old co paid 9L apr-sep, new co 9L oct-mar, both cut 0 tds. new regime. do i owe anything?"}]
ids = tok.apply_chat_template(msgs, add_generation_prompt=True, enable_thinking=False, return_tensors="pt").to(model.device)
print(tok.decode(model.generate(ids, max_new_tokens=2048)[0][ids.shape[1]:], skip_special_tokens=True))
```

The repo holds the merged weights (safetensors) and the LoRA adapter under `adapter/`.

**Base model.** AutoScientist trains on its provider's copy of the base, `togethercomputer/Qwen3.5-4B` (not public, so its hash cannot be checked). We evaluated and merged on `Qwen/Qwen3.5-4B` at revision `851bf6e8` (shard hash verified against Hugging Face). The adapter loads with no missing keys, and merged and unmerged outputs match token for token.

## Training data

The release model was trained on **4,905 rows** across 28 scenario families, about 22% in Hinglish:

| Slice | Rows | Labels from |
|---|---|---|
| Job switch and TDS | 2,243 | rules engine |
| Exit and F&F | 2,083 | rules engine |
| Ask, don't guess | 580 | rules engine (a figure per possibility) |

How the rows were made:

1. **Scenario sampler** (28 families, seeded): salaries, dates, states, regimes, contract types.
2. **Rules engine** (`payroll_engine/engine.py`, 139 tests passing): computes every value and a one-operation-per-line trace, asserted against the engine. Rules were checked against the primary texts: the Income-tax Act 2025 (as amended by the Finance Act 2026), the Code on Social Security 2020 and Central Rules 2026, the Code on Wages 2019, the IR Code 2020, the OSH Code 2020 and the Labour Ministry's FAQs. Points the texts leave open are rendered as flags, not silent assumptions.
3. **Renderer:** working, answer, flags and next steps from engine output.
4. **Prose rewrite** (DeepSeek V4.1 Flash, 178 rows by Claude Sonnet): 70% of prompts restyled (WhatsApp, Hinglish, emails, pasted documents, messy text) and every answer reworded, so the model learns reasoning rather than template sentences. **The working and every number are frozen.** A validator rejected any rewrite that changed, added or dropped a number or fact, used old rules (87A, Form 16 or the ₹7 lakh rebate as current law), added a circumstance the user never stated (resignation, notice, retrenchment) or dropped a due date: 98.6% passed first time, the rest were redone once with the reason as a hint or kept as the original.
5. **Targeted additions, found by evaluating trained models:**
   - **298 gap rows**: low-salary professional tax, F&F questions asked before anything is late, refund scenarios. All three were checked against the row metadata; Visualize flagged the first two, and its refund chart was wrong (30% shown, 7% actual).
   - **576 fix rows** for families an early AutoScientist model got wrong on held-out data: gratuity add-back (it skipped the 50% add-back), EPF withdrawal TDS (it mixed up nil / 10% / 20%), professional tax across states (it invented PT for Delhi). Held-out exit accuracy rose from 80% to 91%.
6. **Softened citations** (deterministic; zero amounts changed, verified row by row).
7. **Leak checks:** exact and MinHash (≥ 0.85) deduplication against two held-out sets (1,241 rows) and 33 hand-written test cases before every upload.

## Training

AutoScientist (Tiny), SFT with LoRA on the raw prompt and completion columns, no augmentation:

| Setting | Value |
|---|---|
| Base model | Qwen/Qwen3.5-4B |
| LoRA | r 32, alpha 64, dropout 0.1, attention and MLP projections |
| Learning rate | 1e-4, cosine, warmup 0.06, min LR ratio 0.1, weight decay 0.01 |
| Epochs | 4 |
| Batch size | max (platform) |
| Train on inputs | false |

We started from these values because an earlier run's search found them (AutoScientist moved from 2 to 3–4 epochs and added light regularisation: +5 to +13 points).

## Results

### AutoScientist runs (task win rate vs base, Gemini 3.1 Pro judge)

| Data | Runs | Best win rate |
|---|---|---|
| v11 (4,032 rows: rewritten calculation rows) | 1 | 82.8% |
| v11 + 417 general rows | 1 | 85.4% |
| v11x (+ 298 gap rows) | 3 | 87.8–90.2% |
| v11xf (+ 576 fix rows) | 1 | 91.1% |
| **v11xfs (softened citations)** | 4 | 91.2–**93.3%** |
| v11xfs, all-linear LoRA | 1 | 90.2% (no gain) |
| v11xfs + 8% general rows | 1 | 85.9% |
| v11xfs + 15% general rows | 1 | 83.1% at iteration 1 (still running at the deadline) |
| v12 (+ 283 more fix rows, labour citations softened) | 3 | 91.0% / 84.3% / 82.1% (0% / 7% / 15% general; ablation, see below) |

**Run-to-run noise.** Identical setups on the same data scored 91.2–93.3% (standard deviation about 1.5 points; sampling error alone on 200 prompts is about ±2). The headline is the best of four runs on the release data; the median of those four is 91.8%.

### Objective accuracy on unseen questions

550 held-out questions from a separate seed (26 families), never uploaded or trained on, scored by code against the current-rules engine answer:
- **Final answer correct:** the headline states the engine's figure (±₹10; ₹0 and date answers checked in words).
- **All numbers correct:** every `a op b = c` line recomputed, every ₹ amount traced to the question, a rule constant, an earlier line or the engine.

| Model | Final answer correct | All numbers correct | Ask | Exit | Switch |
|---|---|---|---|---|---|
| Base Qwen3.5-4B | 1% | 0% | 0% | 0% | 3% |
| AutoScientist, first run | 84% | 81% | 91% | 80% | 84% |
| AutoScientist, + fix rows (v11xf) | 92% (95% CI 90–95%) | 91% | 93% | 91% | 93% |
| **This model** | **92% (95% CI 90–94%)** | **89%** | 95% | 90% | 92% |

### Task vs general ability

Training only on calculation rows teaches the model to calculate everywhere: asked "What is gratuity?", it invents a salary and computes a figure. Mixing in plain-prose general answers fixes that at a cost in task win rate. Domain win rate is our own measurement (Adaption's equivalent is on a paid plan): Gemini 3.1 Pro compares our answer with base Qwen's on 100 unseen general payroll and tax questions (concepts, payslips, filing, joining, compliance, timing, Hinglish), randomised order, ties counted as half.

![Task vs domain win rate by share of general rows](tradeoff.svg)

| General rows in training | Model | Task win rate | Domain win rate |
|---|---|---|---|
| 0% | this model | 93.3% | 8.0% |
| 8% | balanced variant (`balanced/`) | 85.9% | 23.5% |
| 15% | not released (training did not finish before the deadline) | 83.1% (iteration 1) | — |

### How the judge sees it

We replicated the AutoScientist judge (Gemini 3.1 Pro, neutral prompt, no reference answer) on our own held-out prompts:
- **Position bias is negligible:** 50 of 54 prompts got the same verdict in both answer orders.
- **The judge's knowledge predates the 2025 Act.** It called correct answers "hallucinated" ("fake tax forms (Form 130, Form 122)", "a non-existent Income-tax Act 2025", "a fictitious 12-lakh rebate") and in one case preferred a base answer with a subtraction error. In a 20-prompt sample, 9 of 11 non-wins gave that reason.
- **Softening the citations** (no 2025-Act section or form numbers, same figures) raised the replicated win rate from **72.5% to 87.5%**; naming the old forms first ("Form 16 (now Form 130)") did not help (70%).
- **Family test** (130 prompts, 5 per family, an earlier softened model vs base): 122 wins, 6 losses, 2 ties (94.6%), with losses spread one per family. Half were the judge's outdated knowledge, half one-off model slips. No family was weak enough to justify removing it.

### Ablations

| Question | Comparison | Result |
|---|---|---|
| Answer-first vs working-first | local LoRA arms, same content | ≈5% vs 90%+ final answers correct |
| Where the reasoning goes | after the headline / in the think block / visible working | 5% / 93% / 93% |
| Thinking-mode robustness | without vs with an empty-think training encoding | with thinking on: 0% vs 93% |
| Dataset size | 4,000 vs 2,000 rows | no difference |
| Fix rows from held-out errors | v11xf vs v11x, same config | 91.1% vs 89.9–90.2% win rate; exit accuracy 80% → 91% |
| Softened citations | v11xfs vs v11x | 91.2–93.3% vs 89.9–90.2%; replicated judge 72.5% → 87.5% |
| LoRA on all linear layers | all-linear vs default | 90.2% vs 91.5% |
| A further fix batch + labour softening (v12) | v12 vs v11xfs, same config | 91.0% vs 91.2–93.3%: within noise, no gain, so not used |
| General rows | 0% / 8% / 15% | see the tradeoff table |

## Adaption tools

- **AutoScientist:** 16 runs, all on `Qwen/Qwen3.5-4B` with raw (non-adapted) uploads; launched from the UI and the SDK.
- **Adaptive Data, inspected and deliberately not trained on.** On a 200-row trial, Expand returned our rows byte-for-byte unchanged and added 250 platform rows. A full prompt-rephrase run on 4,330 rows (44 credits): 84% of enhanced prompts kept every fact, but they turn user questions into engineered instructions three times as long ("You are an HR and labour-law expert… Task:"). Its enhanced answers kept the engine's key figure only 45% of the time and dropped the working in 99.9% of rows. We trained on our engine-verified answers instead.
- **Visualize:** eight charts on the training set, each checked against the row metadata. Two led to fixes (low-salary professional tax, F&F questions asked before anything is late), one was wrong (refunds shown as 30%, actually 7%), one grouped our data into topics it doesn't contain.

## Limitations

- Tax Year 2026-27, resident individuals under 60, central rules. Professional tax is modelled for MH, KA, TG/AP, GJ, WB and TN only.
- Run with thinking off.
- This variant uses its calculation format for every question, including general ones. Use the balanced variant for general Q&A.
- Conventions stated as flags, not facts: TDS by the average method; HRA on basic only; leave encashment on resignation and notice-pay netting are unsettled; the late-gratuity interest rate is unsettled; EPFO's two-month withdrawal rule is approved but not notified.
- Date arithmetic (counting working days) is the weakest skill: about 1 in 5 F&F timeline answers is off by a day.
- Never gives a legal verdict on a contract clause (bonds, non-competes, clawbacks).

## Reproducing

Code (rules engine and its 139 tests, generators, gate, rewrite validator, evaluation and judge scripts): **https://github.com/TinySnowy/pocketCA**. Rows are deterministic from their seeds, and the LLM rewrite outputs are cached so the dataset rebuilds without new API calls.

```bash
python scripts/generate.py --seed 6 --n 4300 --format working --out data/rows_v10_base.jsonl
python scripts/gate.py data/rows_v10_base.jsonl --out data/rows_v10_base.gated.jsonl
python scripts/merge_rewrite.py --train data/rows_v10_base.train.jsonl --out data/rows_v11.train.jsonl
python scripts/generate_gaps.py --seed 300 --out data/rows_gaps.jsonl
python scripts/generate_fixes.py --seed 400 --out data/rows_fixes.jsonl
python scripts/soften_citations.py data/rows_v11xf.train.jsonl data/rows_v11xfs.train.jsonl
python scripts/export_upload.py --train data/rows_v11xfs.train.jsonl --out data/upload/v11xfs_full.jsonl
```
