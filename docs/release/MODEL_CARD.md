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

<video controls autoplay muted loop playsinline width="100%" src="https://huggingface.co/TinySnowy/pocketCA-4B/resolve/main/demo/pocketCA-demo.mp4"></video>

A small (4B) payroll and tax model for India's salaried workforce: a CA-grade second opinion on the money moments of a working life. It can sit wherever those decisions happen: tax-filing apps, fintech and banking apps (true in-hand pay after a raise or bonus), job platforms (comparing offers on take-home, not CTC), HR and payroll software, CA firms' first-pass triage, or a WhatsApp bot. At 4B it runs on modest hardware, so salary data never has to leave the device or the company.

**Why it matters.** For India's salaried workforce, the gap between what an offer letter promises and what reaches the bank account is governed by layers of tax, payroll and labour rules that almost no one can check. Every payslip, bonus, job offer, regime choice and exit involves multi-step calculations where one wrong assumption costs real money: a routine mid-year job switch can leave ₹1.5 lakh owed at filing that neither employer flagged. A CA is expensive and out of reach for most, HR is often wrong or conflicted, and general AI models fail at exactly this: they guess instead of calculating, can't chain the steps, and answer with rules the Income-tax Act 2025 and the Labour Codes have just rewritten. Base Qwen3.5-4B gets these questions fully right 1% of the time; pocketCA-4B gets 96%.

It reads questions the way people send them (WhatsApp shorthand, Hinglish, payslips, offer letters, TDS certificates, HR emails), handles the cases that confuse employees and HR alike (a mid-year job change, gratuity near the 5-year mark, final settlements and notice recoveries, EPF withdrawal vs transfer, bonuses that tip income over ₹12 lakh, offer comparisons), **shows its working before the answer**, and asks for missing facts instead of guessing. Every number in the training data comes from a tested rules engine, not from an LLM.

Trained with Adaption's AutoScientist for the Adaption Adaptive Intelligence Challenge. Code: [github.com/TinySnowy/pocketCA](https://github.com/TinySnowy/pocketCA) · Dataset: [pocketCA-Instruct](https://huggingface.co/datasets/TinySnowy/pocketCA-Instruct)

**Videos:** [Quick solution walkthrough](https://youtu.be/1_G7MMd2UUc) · [Live demo of the chat](https://youtu.be/RjR39Ke4Lfk)

| | Base Qwen3.5-4B | **This model** |
|---|---|---|
| AutoScientist task win rate vs base (Gemini 3.1 Pro judge, 200 held-out prompts) | 7% (its share of the same head-to-head) | **93.3%** (best run of the same configuration and data: **95.1%**; range 90.2–95.1% over 9 runs) |
| Final answer correct on 550 unseen held-out questions (scored by code) | 1% | **96%** (95% CI 94–97%) |
| Every number in the working correct (scored by code) | 0% | **94%** |
| Adaption domain win rate ("Personal Finance", official chart) | 100% (its share of the same head-to-head) | 0% (calculation-focused; see *Task vs general ability*) |

> Not tax or legal advice. Rules as of 17 December 2026: Tax Year 2026-27, the Income-tax Act 2025 and the four Labour Codes. State rules and individual contracts can differ.

## What it does

Three scopes, chosen because people get them wrong and the money is real:

1. **Mid-year job switch and TDS across two employers.** Each employer applies the ₹75,000 standard deduction and the ₹12 lakh rebate as if it were your only job, so many people owe tax at filing without knowing it. The model combines both salaries, applies the deduction once, works out the slab tax, the rebate or marginal relief and cess, and gives the balance or refund. It also covers the previous-employer declaration (Form 12B, now Form 122), the new employer's monthly TDS, regime choice at filing, old vs new regime, and bonuses near the ₹12 lakh line.
2. **Full and final settlement on exit.** Gratuity (5 years if permanent, 1 year if fixed-term, the six-month round-up, the Labour Code 50% wage rule, the ₹20 lakh cap), leave encashment, notice-shortfall claims (not a lawful wage deduction), the 50% deduction cap, retrenchment, statutory bonus, F&F deadlines, EPF withdrawal TDS and joining-bonus clawbacks.
3. **Ask, don't guess.** When a fact that changes the number is missing (regime, previous TDS, contract type, work week, worker status), the model names it, gives the figure for each possibility and never invents one.

Input can be a one-line WhatsApp message, Hinglish, an HR email, or pasted payslip or Form 16/130 text.

**Scope of use:** the model answers every question in its working-first calculation format, including general questions that need no calculation, so it is best used where questions involve a number. Adding general-domain rows trades task accuracy for general answers; we measured that tradeoff (below) and release the calculation model.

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

The release model was trained on **4,905 rows** across 28 scenario families, about one in five in Hinglish:

| Slice | Rows | Labels from |
|---|---|---|
| Job switch and TDS | 2,243 | rules engine |
| Exit and F&F | 2,083 | rules engine |
| Ask, don't guess | 580 | rules engine (a figure per possibility) |

![28 scenario families](charts/families.png)

![Input styles](charts/input_styles.png)

How the rows were made:

1. **Scenario sampler** (28 families, seeded): salaries, dates, states, regimes, contract types.
2. **Rules engine** (`payroll_engine/engine.py`, 139 tests passing): computes every value and a one-operation-per-line trace, asserted against the engine. Rules were checked against the primary texts: the Income-tax Act 2025 (as amended by the Finance Act 2026), the Code on Social Security 2020 and Central Rules 2026, the Code on Wages 2019, the IR Code 2020, the OSH Code 2020 and the Labour Ministry's FAQs. Points the texts leave open are rendered as flags, not silent assumptions.
3. **Renderer:** working, answer, flags and next steps from engine output.
4. **Prose rewrite** (DeepSeek V4.1 Flash, 178 rows by Claude Sonnet): 70% of prompts restyled (WhatsApp, Hinglish, emails, pasted documents, messy text) and every answer reworded, so the model learns reasoning rather than template sentences. **The working and every number are frozen.** A validator rejected any rewrite that changed, added or dropped a number or fact, used old rules (87A, Form 16 or the ₹7 lakh rebate as current law), added a circumstance the user never stated (resignation, notice, retrenchment) or dropped a due date: 98.6% passed first time, the rest were redone once with the reason as a hint or kept as the original.
5. **Targeted additions, found by evaluating trained models:**
   - **298 gap rows**: low-salary professional tax, F&F questions asked before anything is late, refund scenarios. All three were checked against the row metadata; Visualize flagged the first two, and its refund chart was wrong (30% shown, 7% actual).
   - **576 fix rows** for families an early AutoScientist model got wrong on held-out data: gratuity add-back (it skipped the 50% add-back), EPF withdrawal TDS (it mixed up nil / 10% / 20%), professional tax across states (it invented PT for Delhi). Held-out exit accuracy rose from 80% to 91%.
6. **Softened citations** (deterministic; zero amounts changed, verified row by row).
7. **Trace fixes, found by evaluating trained models.** Where a family failed because its Working skipped a decision, the trace now writes it out: EPF withdrawal's three tests (service, amount, PAN), the gratuity cap comparison, the fifth-year 240-day test, Tamil Nadu half-year month labels, and weekdays and working days in F&F deadlines ("Jun has 30 days: 30 − 22 = 8 days left"). The rows were regenerated from their stored seeds: the replay first reproduced all 1,569 stored Working blocks character for character, and facts and engine values were asserted equal after the change. Calculation accuracy rose from 92% to 96% (McNemar p = 0.0003); EPF withdrawal 71% → 94%, gratuity at the 5-year boundary 80% → 93%.
8. **Provenance for recent rules.** Short source notes on lines whose rule changed in 2025–26, so a reader with older knowledge can see why ("New-regime slabs (Finance Act 2025, unchanged for 2026-27)", "₹12 lakh limit since the Finance Act 2025", "from 17 Sep 2026, S.O. 5109(E)" on the ₹25,000 PF ceiling, "Code on Social Security s.53(1), in force since 21 Nov 2025"). No figure changed.
9. **Leak checks:** exact and MinHash (≥ 0.85) deduplication against two held-out sets (1,241 rows) and 33 hand-written test cases before every upload.

### How Visualize shaped the data

We used Adaption Visualize as a second pair of eyes on each data version, and checked every chart against the row metadata before acting on it.

**Round 1 (17 Dec, an earlier data version): two gaps found, one chart wrong.**

![Visualize: professional tax by salary and state](charts/visualize_pt.png)

Nearly every professional-tax example sat at the ₹200 top slab, whatever the salary. A model trained on that would learn "PT is ₹200" rather than the slab table, and low earners pay less or nothing. **Action:** gap rows with salaries in the lower slabs of each state.

![Visualize: F&F questions by days waited](charts/visualize_fnf_wait.png)

Every full-and-final question was asked after 15 to 104 days of waiting, so the model only ever saw "is this late?" and never "when is it due?". **Action:** F&F rows asked before anything is late (the deadline is computed from the last working day).

![Visualize: filing outcomes](charts/visualize_refunds.png)

This chart showed 29.6% of switch rows ending in a refund; the row metadata says 7%. **No action**, and the reason we check every chart before acting on it.

Together these became the 298 gap rows (with refund scenarios added to fix the real 7%, not Visualize's 30%).

**Round 2 (19 Dec, the release data): a quality read.** Every prompt is uniquely worded and includes an amount, 98.5% are phrased as questions, 70% are first-person, and all but one answer has the Working, Answer, Flags and next-step sections (each figure rechecked against the files, except first-person framing). It also flagged 240 rows as computing gratuity for an unstated permanent employee; checked, the F&F rows all state that assumption and the rest are retrenchment calculations, where it doesn't matter.

![Visualize: coverage, realism and answer format](charts/visualize_quality.png)

## Training

AutoScientist (Tiny), SFT with LoRA on the raw prompt and completion columns, no augmentation (run `97d9b35b`, best of 3 iterations):

| Setting | Value |
|---|---|
| Base model | Qwen/Qwen3.5-4B |
| LoRA | r 64, alpha 128, dropout 0.05, attention and MLP projections |
| Learning rate | 1.5e-4, cosine, warmup 0.06, min LR ratio 0.1, weight decay 0.01 |
| Epochs | 4 |
| Batch size | max (platform) |
| Train on inputs | false |

We started from an earlier run's search result (AutoScientist moved from 2 to 3–4 epochs and added light regularisation: +5 to +13 points) and raised the LoRA rank and learning rate. Same data with r 32 / lr 1e-4 scored 90.2–93.8% task win rate (7 runs) but 93% calculation accuracy vs 96% for this configuration (25 vs 11 questions only one model got right; McNemar p = 0.03), so we release the r 64 model.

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
| v11xfs + 15% general rows | 1 | 84.1% |
| v12 (+ 283 more fix rows, labour citations softened) | 3 | 91.0% / 84.3% / 82.1% (0% / 7% / 15% general; ablation, see below) |
| v11xfs + trace fixes | 1 | 92.3% |
| v11xfs + trace fixes, batch size 8 (≈17× more optimiser steps) | 1 | 92.8% |
| w4 (trace fixes + provenance; release data), r 32 | 7 | 90.2–93.8% (90.2, 90.5, 91.4, 91.8, 91.9, 93.4, 93.8) |
| **w4, LoRA r 64, lr 1.5e-4, dropout 0.05** | 2 | 93.3% (**this model**) / **95.1%** (best run, `a2988efd`) |
| trace fixes + 15% payroll-general rows (G2) | 1 | 84.8% |
| trace fixes + 1,500 Adaption domain rows | 1 | 80.0% |
| trace fixes + 4,000 Adaption domain rows | 1 | 72.8% |
| trace fixes + 6,000 Adaption domain rows | 1 | 65.2% |
| trace fixes + 1,500 domain rows with answers rewritten by us | 2 | 78.3% / 79.0% |
| scaled to 20,008 rows (16,009 calculation + 3,999 rewritten domain) | 1 | 78.3% |

**Run-to-run noise.** Identical setups on the same data scored 91.2–93.3% (v11xfs) and 90.2–95.1% (w4); sampling error alone on 200 prompts is about ±2 points, and each fresh upload gets a new random held-out split. The challenge ranks the best run (95.1%, the same r 64 configuration and data as this model, on a different held-out split); we release the run whose accuracy we measured (93.3%, 96% calculation accuracy), because the best run finished too close to the deadline to evaluate and release responsibly, and show the full range. Neither real improvements to the model (the trace fixes raised calculation accuracy from 92% to 96%) nor very different settings (batch 8, r 64) moved the win rate outside that band: at about 93% this judge's noise is larger than the remaining gains (see *How the judge sees it*).

### Objective accuracy on unseen questions

550 held-out questions from a separate seed (26 families), never uploaded or trained on, scored by code against the current-rules engine answer:
- **Final answer correct:** the headline states the engine's figure (±₹10; ₹0 and date answers checked in words).
- **All numbers correct:** every `a op b = c` line recomputed, every ₹ amount traced to the question, a rule constant, an earlier line or the engine.

| Model | Final answer correct | All numbers correct | Ask | Exit | Switch |
|---|---|---|---|---|---|
| Base Qwen3.5-4B | 1% | 0% | 0% | 0% | 3% |


| AutoScientist, first run | 84% | 81% | 91% | 80% | 84% |
| AutoScientist, + fix rows (v11xf) | 92% (95% CI 90–95%) | 91% | 93% | 91% | 93% |
| AutoScientist, softened citations (v11xfs) | 92% (95% CI 90–94%) | 89% | 95% | 90% | 92% |
| AutoScientist, + trace fixes | 96% (95% CI 94–97%) | 94% | 96% | 96% | 96% |
| AutoScientist, w4, r 32 (93.4% win rate) | 93% (95% CI 91–95%) | 92% | 94% | 97% | 90% |
| **This model** (w4, r 64) | **96% (95% CI 94–97%)** | **94%** | 97% | 98% | 93% |
| + 1,500 Adaption domain rows (not released) | 97% (95% CI 95–98%) | 95% | 99% | 98% | 95% |

![Accuracy on 550 unseen questions](charts/accuracy.png)

![Accuracy by input style](charts/robustness_by_style.png)

### Task vs general ability

Training only on calculation rows teaches the model to calculate everywhere: asked "What is gratuity?", it invents a salary and computes a figure. Adaption scores this as the **domain win rate**: the tuned model vs base on Adaption's own fixed prompt set for the domain. Our domain is "Personal Finance"; a 1,500-row sample of Adaption's pool for it was mostly US consumer complaints, Reddit personal finance, Kenyan M-Pesa labels, US and Quebec labour law and US job postings, with 285 one-word label answers. Indian payroll is a small part of it.

Official charts (task win rate on our held-out split, domain win rate on Adaption's set):

![Task vs domain win rate](charts/task_vs_domain.png)

| Training mix (all with the same 4,905 calculation rows) | Task win rate | Domain win rate | Calculation accuracy (our 550) |
|---|---|---|---|
| Calculation rows only (trace-fix run) | 92.3% | 3% | 96% |
| Calculation rows only (**this model**, r 64) | 93.3% | 0% | 96% |
| + 883 of our own payroll-general prose rows (15%) | 84.8% | 3% | — |
| + 1,500 Adaption domain rows (23%) | 80.0% | **29%** | **97%** |
| + 4,000 Adaption domain rows (45%) | 72.8% | 37% | — |
| + ~1,500 domain rows, answers rewritten and fact-reviewed by us | 78.3% / 79.0% | 11% (second run; the first showed no chart) | — |
| Scaled: 16,009 calculation rows + 3,999 rewritten domain rows (20%) | 78.3% | 6% | — |

What it shows:
- **Domain rows do not hurt the core skill.** The 1,500-domain-row model answers 97% of our calculation questions correctly (96% without domain rows). Its lower task win rate comes from Adaption's domain questions entering the 200-prompt held-out split, which is cut from the whole upload: task win rate ≈ calculation share × ~93% + domain share × the domain win rate.
- **The first 1,500 rows do most of the work:** +26 domain points for about −12 task points; the next 2,500 add 8 domain points for another 7 task points.
- **More rows did not help:** scaling to 20,008 rows with rewritten domain answers scored 78.3% task and 6% domain.
- **Our own payroll-general rows did not move Adaption's domain score** (3%): its prompt set is broad personal finance, not Indian payroll.
- **Rewriting Adaption's domain answers backfired** (29% → 11%); we did not isolate why.

### How the judge sees it

We replicated the AutoScientist judge (Gemini 3.1 Pro, neutral prompt, no reference answer) on our own held-out prompts:


- **Position bias is negligible:** 50 of 54 prompts got the same verdict in both answer orders.
- **The judge's knowledge predates the 2025 Act.** It called correct answers "hallucinated" ("fake tax forms (Form 130, Form 122)", "a non-existent Income-tax Act 2025", "a fictitious 12-lakh rebate") and in one case preferred a base answer with a subtraction error. In a 20-prompt sample, 9 of 11 non-wins gave that reason.
- **Softening the citations** (no 2025-Act section or form numbers, same figures) raised the replicated win rate from **72.5% to 87.5%**; naming the old forms first ("Form 16 (now Form 130)") did not help (70%).
- **Family test** (130 prompts, 5 per family, an earlier softened model vs base): 122 wins, 6 losses, 2 ties (94.6%), with losses spread one per family. Half were the judge's outdated knowledge, half one-off model slips. No family was weak enough to justify removing it.
- **What the remaining losses are.** Trace-fix model vs base, 200 held-out questions: 93.0% wins in our replica (official runs on comparable data: 92–93%). Of the 14 non-wins, 8 were the judge's outdated knowledge ("hallucinated" 2025/2026 rules), 4 preferred HR practice or company policy over the law, 1 was a language mismatch and 1 a genuine model error. **Our final answer was correct in 13 of the 14.**
- **Provenance notes help.** On 19 such answers (same base answers, same order), adding short source notes for recent rules cut non-wins from 9 to 5, and all 10 earlier wins held. The judge's reasons changed from "hallucinates non-existent tax slabs" to "correctly applies the latest tax slabs introduced in Budget 2025".
- **Judge instructions alone move the score.** Adaption's custom-rubric evaluation, rescoring the same 200 held-out generations with the same judge model and Adaption's own auto-generated rubric (unchanged), gave **98%** vs 93.3% official for the v11xfs model.
- **Correct, current law is kept even where the judge penalises it.** We did not remove the tax year, the 2026 Labour Code rules or the dates to win those comparisons; the lost points are reported as a judge limitation.

![Why the remaining comparisons were lost](charts/judge_losses.png)

### Ablations

| Question | Comparison | Result |
|---|---|---|
| Answer-first vs working-first | local LoRA arms, same content | ≈5% vs 90%+ final answers correct |
| Where the reasoning goes | after the headline / in the think block / visible working | 5% / 93% / 93% |
| Thinking-mode robustness | without vs with an empty-think training encoding | with thinking on: 0% vs 93% |
| Dataset size | 4,000 vs 2,000 rows | no difference |
| Fix rows from held-out errors | v11xf vs v11x, same config | 91.1% vs 89.9–90.2% win rate; exit accuracy 80% → 91% |
| Softened citations | v11xfs vs v11x | 91.2–93.3% vs 89.9–90.2%; replicated judge 72.5% → 87.5% |
| Trace fixes (decisions written out) | same scenarios, new Working | accuracy 92% → 96% (McNemar p = 0.0003); win rate 92.3–95.1% (within noise) |
| Provenance notes | replicated judge, 19 answers | non-wins 9 → 5 |
| Batch size 8 vs "max" | same data | 92.8% vs 92.3%; accuracy 93% vs 96% |
| LoRA r 64, lr 1.5e-4 vs r 32, lr 1e-4 | w4 data | win rate 93.3% / 95.1% vs 90.2–93.8%; accuracy 96% vs 93% (McNemar p = 0.03) |
| Domain rows | 0 / 1,500 / 4,000 Adaption rows | task 92.3 / 80.0 / 72.8%; domain 3 / 29 / 37%; accuracy unchanged |
| LoRA on all linear layers | all-linear vs default | 90.2% vs 91.5% |
| A further fix batch + labour softening (v12) | v12 vs v11xfs, same config | 91.0% vs 91.2–93.3%: within noise, no gain, so not used |
| Our own general prose rows | 0% / 8% / 15% | task 91.2–93.3 / 85.9 / 84.1%; official domain unchanged at 3% |

## Adaption tools

- **AutoScientist:** 40 runs, all on `Qwen/Qwen3.5-4B` with raw (non-adapted) uploads, launched from the UI and the SDK; the domain-tradeoff runs used its domain augmentation (1,500 to 6,000 of Adaption's own rows).
- **Adaptive Data, inspected and deliberately not trained on.** On a 200-row trial, Expand returned our rows byte-for-byte unchanged and added 250 platform rows. A full prompt-rephrase run on 4,330 rows (44 credits): 84% of enhanced prompts kept every fact, but they turn user questions into engineered instructions three times as long ("You are an HR and labour-law expert… Task:"). Its enhanced answers kept the engine's key figure only 45% of the time and dropped the working in 99.9% of rows. We trained on our engine-verified answers instead.
- **Visualize:** eight charts on an earlier data version and a quality read of the release data (see *How Visualize shaped the data*), each checked against the row metadata. Two led to fixes (low-salary professional tax, F&F questions asked before anything is late), one was wrong (refunds shown as 30%, actually 7%), one grouped our data into topics it doesn't contain.

## Limitations

- Tax Year 2026-27, resident individuals under 60, central rules. Professional tax is modelled for MH, KA, TG/AP, GJ, WB and TN only.
- Run with thinking off.
- It uses its calculation format for every question, including general ones (official domain win rate 0%); it is not a general Q&A model.
- Conventions stated as flags, not facts: TDS by the average method; HRA on basic only; leave encashment on resignation and notice-pay netting are unsettled; the late-gratuity interest rate is unsettled; EPFO's two-month withdrawal rule is approved but not notified.
- Never gives a legal verdict on a contract clause (bonds, non-competes, clawbacks).

## Reproducing

### Reproduce our evaluation

The 550 held-out questions, with the engine's correct answers in `meta`, are published in the dataset repo under `eval/`, together with both models' answers. They were never uploaded to Adaption or trained on (0 exact overlaps with the training rows; MinHash-deduplicated before every upload), and were published only after training finished.

| File | SHA-256 |
|---|---|
| `eval/heldout_550.jsonl` | `9463cbbeb0a521d9a2b15ff772b1ff66393992f55ee12d2a9a43f491ee870e9e` |
| `eval/answers_pocketca-4b.jsonl` | `69f681fa359bd67d86218bdec028f0d8a9481f8bf835b08db1c1b349e37d7d17` |
| `eval/answers_base_qwen3.5-4b.jsonl` | `95342c55e5675052f49d5a09762ab12dd7b7fb2161b0404007a99141dcf27d3d` |

Re-score the published answers (no GPU needed), or generate fresh ones (greedy, thinking off):

```bash
python scripts/score_eval.py   --heldout eval/heldout_550.jsonl eval/answers_pocketca-4b.jsonl   # final answer: 96%
python scripts/check_numbers.py --heldout eval/heldout_550.jsonl eval/answers_pocketca-4b.jsonl  # all numbers: 94%
echo '[]' > no_cases.json
python scripts/eval_hf.py --model Qwen/Qwen3.5-4B --lora <adapter/> --heldout eval/heldout_550.jsonl \
    --cases no_cases.json --out answers.jsonl --bs 24 --max-new 4096
```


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
