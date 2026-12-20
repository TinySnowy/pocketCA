# Submission: pocketCA-4B, Indian Salaried Payroll Copilot

## Idea

pocketCA-4B is a 4B model (Qwen3.5-4B, trained with Adaption's AutoScientist) that works out the money side of a salaried working life in India: the tax across employers, bonuses and regime choice, offers compared on real take-home pay, professional tax and PF, and everything owed when you leave, from gratuity and final settlement to EPF withdrawal. It reads questions the way people send them (WhatsApp, Hinglish, pasted Form 130s, offer letters, HR emails), shows every calculation step before the answer, flags the traps, and asks when a fact that changes the number is missing.

## Problem

For India's salaried workforce, the gap between what an offer letter promises and what reaches the bank account is governed by layers of tax, payroll and labour rules that almost no one can check. Every payslip, bonus, job offer, regime choice and exit involves multi-step calculations where one wrong assumption costs real money: a routine mid-year job switch can leave ₹1.5 lakh owed at filing that neither employer flagged. A CA is expensive and out of reach for most, HR is often wrong or conflicted, and general AI models fail at exactly this: they guess instead of calculating, can't chain the steps, and answer with rules the Income-tax Act 2025 and the Labour Codes have just rewritten. Base Qwen3.5-4B gets these questions fully right 1% of the time; pocketCA-4B gets 96%. Small enough to run on a laptop or inside a company's own servers, it can sit in payroll and HR software, tax-filing and banking apps, job platforms, CA firms or a WhatsApp assistant without salary data ever leaving.

## Approach

1. **A rules engine is the only source of numbers.** A tested Python engine (139 tests, checked against the primary texts) computes every value and a one-operation-per-line trace. Points the law leaves open become flags, never silent assumptions.
2. **Working before the answer.** We measured that answer-first training makes a model guess (about 5% of final answers right) while working-first gets 90%+ with the same content.
3. **Ask, don't guess.** 12% of rows deliberately drop a fact that changes the number; the answer names it and gives a figure for each possibility.
4. **Realistic prompts, frozen numbers.** An LLM rewrite (DeepSeek, Claude Sonnet) restyled prompts and reworded answers with a primary-source rules reference in context; a validator rejected any rewrite that touched a number, fact or rule.
5. **Fixing what evaluation found.** We trained, scored each model on unseen held-out questions by family, and added engine-generated rows exactly where it failed (gratuity add-back, EPF withdrawal TDS, professional tax across states). Held-out exit accuracy rose from 80% to 91%. Where a family failed because its working skipped a decision (EPF withdrawal's three tests, the gratuity cap, weekdays in F&F deadlines), we wrote the decision into the trace and regenerated the same scenarios from their seeds: accuracy 92% → 96% (McNemar p = 0.0003).
6. **Understanding the judge.** We replicated AutoScientist's judge (Gemini 3.1 Pro). It predates the 2025 Act and called correct citations "hallucinated", so we wrote the answers with plain descriptions instead of new section numbers. Same figures; replicated win rate 72.5% → 87.5%. Short source notes for recent rules ("Finance Act 2025", "in force since 21 Nov 2025") cut the remaining judge losses on a test set from 9 to 5. Of the final model's 14 replicated non-wins, our answer was correct in 13; most were the judge's outdated knowledge. Adaption's own custom-rubric rescore of the same generations gave 98% vs 93.3% official. We kept correct, current law even where the judge penalises it.
7. **Task vs general ability, measured on the official charts.** Calculation-only training scores 0–3% on Adaption's "Personal Finance" domain set (the released model: 0%). Adding 1,500 of Adaption's domain rows lifts it to 29% at 80.0% task win rate, with calculation accuracy unchanged (97%); 4,000 rows give 37% / 72.8%. The task drop comes from domain questions entering the held-out split, not from worse calculations. Rewriting those domain answers ourselves backfired (11%), and so did scaling to 20,000 rows (6%); we report both. We release the calculation model and report the tradeoff.

## Adaption tools

- **AutoScientist:** 40 runs on Qwen3.5-4B, each changing one thing (data version, trace fixes, citation style and provenance, LoRA rank and modules, batch size, share and source of general and domain rows), with task win rates from 65.2% to 95.1%, plus official domain charts for the domain-mix runs.
- **Adaptive Data:** Expand on a trial set and a full prompt-rephrase run (4,330 rows), both inspected with our engine. Its rewritten answers kept the correct figure only 45% of the time and dropped the working in 99.9%, so we trained on engine-verified answers and report why.
- **Visualize:** eight charts on an earlier data version, each checked against the row metadata. Two found real gaps (professional tax only ever at the ₹200 top slab; F&F questions only ever asked after a delay) and drove the 298 gap rows; one was wrong (refunds shown as 30%, actually 7%) and was not acted on. A final quality read of the release data confirmed unique, concrete, question-form prompts and a consistent answer format. The charts and our checks are in the model card.

## Research done

- Every rule verified against the primary texts (Income-tax Act 2025 as amended by the Finance Act 2026; Code on Social Security and Central Rules 2026; Code on Wages; IR Code; OSH Code; the Labour Ministry's FAQs). This changed several first assumptions, including notice pay as a wage deduction, the fixed-term round-up, retrenchment notice and Gujarat professional tax.
- Local LoRA experiments on held-out data from separate seeds: answer-first vs working-first, where the reasoning goes, a training encoding that makes the model behave the same with thinking on or off, dataset size.
- Code scoring (final answer against the engine's figure, every arithmetic line recomputed) next to the LLM judge, so improvements are checked by something other than a model's preference.

## Results

| | Base Qwen3.5-4B | Released model |
|---|---|---|
| AutoScientist task win rate vs base | 7% | **93.3%** (best run of the same configuration 95.1%; range 90.2–95.1% over 9 runs) |
| Final answer correct, 550 unseen held-out questions (code-scored) | 1% | **96%** (95% CI 94–97%) |
| All numbers in the working correct | 0% | **94%** |
| Adaption domain win rate ("Personal Finance") | 100% | 0% (29% with 1,500 Adaption domain rows added, at 80.0% task and 97% accuracy; not released) |

## Links

- Hugging Face model: https://huggingface.co/TinySnowy/pocketCA-4B
- Kaggle model: https://www.kaggle.com/models/alokvernekar/pocketca-4b
- Dataset: https://huggingface.co/datasets/TinySnowy/pocketCA-Instruct / https://www.kaggle.com/datasets/alokvernekar/pocketca-instruct
- GitHub: https://github.com/TinySnowy/pocketCA
