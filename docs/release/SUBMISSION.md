# Submission: pocketCA-4B, Indian Salaried Payroll Copilot

## Idea

A 4B model that answers the payroll questions Indian salaried employees actually ask, in WhatsApp shorthand, Hinglish, HR emails or pasted payslips, and gets the number right. It shows each step before the answer, and it was trained only on numbers a tested rules engine verified.

## Problem

Two common situations cost salaried employees real money, and general chat models get them wrong:

- **Changing jobs mid-year.** Each employer applies the ₹75,000 standard deduction and the ₹12 lakh rebate as if it were your only job, so both deduct little or no tax. At filing the deduction applies once and the rebate is lost on the combined income: a ₹9 lakh + ₹9 lakh switch leaves about ₹1.5 lakh to pay, plus interest. Base Qwen3.5-4B got 0–3% of these right on our held-out set.
- **Leaving a job.** Gratuity eligibility (5 years, or 1 year for fixed-term staff), the six-month round-up, the Labour Code 50% wage rule, whether a notice shortfall can be deducted from wages (it can't), deadlines for final pay. HR often states these wrongly and employees can't check.

The Income-tax Act 2025 and the Labour Codes renamed forms and sections and changed rules, so models trained on older text answer with outdated law.

## Approach

1. **A rules engine is the only source of numbers.** A tested Python engine (139 tests, checked against the primary texts) computes every value and a one-operation-per-line trace. Points the law leaves open become flags, never silent assumptions.
2. **Working before the answer.** We measured that answer-first training makes a model guess (about 5% of final answers right) while working-first gets 90%+ with the same content.
3. **Ask, don't guess.** 12% of rows deliberately drop a fact that changes the number; the answer names it and gives a figure for each possibility.
4. **Realistic prompts, frozen numbers.** An LLM rewrite (DeepSeek, Claude Sonnet) restyled prompts and reworded answers with a primary-source rules reference in context; a validator rejected any rewrite that touched a number, fact or rule.
5. **Fixing what evaluation found.** We trained, scored each model on unseen held-out questions by family, and added engine-generated rows exactly where it failed (gratuity add-back, EPF withdrawal TDS, professional tax across states). Held-out exit accuracy rose from 80% to 91%.
6. **Understanding the judge.** We replicated AutoScientist's judge (Gemini 3.1 Pro). It predates the 2025 Act and called correct citations "hallucinated", so we wrote the answers with plain descriptions instead of new section numbers. Same figures; replicated win rate 72.5% → 87.5%.
7. **Task vs general ability, measured.** Calculation-only training makes the model calculate everywhere; mixing in reviewed plain-prose answers restores general behaviour at a measured cost in task win rate. We release both variants.

## Adaption tools

- **AutoScientist:** 16 runs on Qwen3.5-4B, each changing one thing (data version, config, citation style, LoRA modules, share of general rows), with best win rates from 82.8% to 93.3%.
- **Adaptive Data:** Expand on a trial set and a full prompt-rephrase run (4,330 rows), both inspected with our engine. Its rewritten answers kept the correct figure only 45% of the time and dropped the working in 99.9%, so we trained on engine-verified answers and report why.
- **Visualize:** eight charts checked against the data. Two led to fixes, one was wrong (refunds shown as 30%, actually 7%). Charts are in the dataset repo under `visualize/`.

## Research done

- Every rule verified against the primary texts (Income-tax Act 2025 as amended by the Finance Act 2026; Code on Social Security and Central Rules 2026; Code on Wages; IR Code; OSH Code; the Labour Ministry's FAQs). This changed several first assumptions, including notice pay as a wage deduction, the fixed-term round-up, retrenchment notice and Gujarat professional tax.
- Local LoRA experiments on held-out data from separate seeds: answer-first vs working-first, where the reasoning goes, a training encoding that makes the model behave the same with thinking on or off, dataset size.
- Code scoring (final answer against the engine's figure, every arithmetic line recomputed) next to the LLM judge, so improvements are checked by something other than a model's preference.

## Results

| | Base Qwen3.5-4B | Released model |
|---|---|---|
| AutoScientist task win rate vs base | — | **93.3%** (best of 4 runs on the release data; range 91.2–93.3%, median 91.8%) |
| Final answer correct, 550 unseen held-out questions (code-scored) | 1% | **92%** (95% CI 90–94%) |
| All numbers in the working correct | 0% | **89%** |
| Domain win rate, 100 general questions (self-measured, Gemini 3.1 Pro) | — | 8.0% (balanced variant: 23.5%) |

## Links

- Hugging Face model: https://huggingface.co/TinySnowy/pocketCA-4B
- Kaggle model: https://www.kaggle.com/models/alokvernekar/pocketca-4b
- Dataset: https://huggingface.co/datasets/TinySnowy/pocketCA-Instruct / https://www.kaggle.com/datasets/alokvernekar/pocketca-instruct
- GitHub: https://github.com/TinySnowy/pocketCA
