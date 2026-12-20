# Why the numbers can be trusted

Decisions we made so that every score in this card measures the model, not the test set. Each item says what we did and how it was checked.

## The AutoScientist win rate is not inflated by near-copies

- **Near-duplicate filtering before upload.** Training rows were deduplicated with MinHash (any pair at 85% similarity or more dropped). AutoScientist cuts its held-out split from the upload, so that split contains no near-copies of training rows: the model is scored on unseen variants, not recalled ones. Measured on the released 4,905 calculation rows: no pair of prompts reaches 85%; the closest three pairs (65–74%) are short EPF-withdrawal questions with different service years, balances and PAN status, so different answers. Templated synthetic data without this step can score near 100% by recall alone.
- **Uploads are shuffled (fixed seed).** Adaption doesn't document how it picks held-out rows; shuffling means the split mixes calculation and general questions in proportion, whatever the rule. Our runs fit proportional sampling: with 8% and 15% general rows, the measured win rates (85.9%, 84.1%) match the proportional prediction (87.6%, 83.3%).
- **No duplicated or upweighted rows.** We never repeated rows to emphasise a skill, because a duplicate in the held-out split would be answered from memory.

## Our own evaluation sets never touched training

- **Separate seeds, never uploaded.** The 550 calculation questions (held-out v2, regenerated under the current rules), the 100 general questions and the 33 hand-written test cases come from separate seeds or sources. They were never uploaded to Adaption and are excluded from the public code repository. After training finished, the 550 calculation questions were published in the dataset repo (`eval/`, SHA-256 `9463cbbe…0e9e`) with both models' answers, so every accuracy figure can be re-scored; the published files reproduce 96% / 94% (pocketCA) and 1% / 0% (base) exactly.
- **Leak checks on every training file.** Exact and MinHash matching against every evaluation prompt before each upload. Example: the round-3 general rows were checked against 3,673 evaluation prompts, with 0 leaks.
- **General questions deduplicated at generation time** against the evaluation questions and against every earlier round.

## Labels are verified, not generated

- **A tested rules engine is the only source of numbers** (139 tests from published worked examples and hand-checked cases). No LLM computes or "fixes" a figure.
- **LLM rewrites are validated against the original.** A rewrite that changes, adds or drops any amount, date, place, regime, contract type or work week is rejected. Citation softening was verified row by row to change zero rupee amounts.
- **Trace fixes regenerate the same scenarios, verified.** When evaluation showed a family failing because its Working skipped a decision (EPF withdrawal's three tests, the gratuity cap comparison, weekdays in F&F deadlines, the 240-day test, Tamil Nadu month labels), the rows were regenerated from their stored seeds. Before any code change the replay reproduced all 1,569 stored Working blocks character for character; after it, facts and engine values were asserted equal for every row, the chain audit found 0 figures without working, and all 4,905 labels still score 100% on our own checkers.
- **We did not train on Adaptive Data's rewritten answers.** Measured with our engine: they kept the key figure in only 45% of rows.
- **General (prose) answers** passed a code validator (no calculation, no figure outside the question or the rules reference) and a separate LLM review against the rules reference; only rows with zero issues were kept (round 3: 1,536 of 2,327).

## Scores are measured more than one way

- **Code-scored accuracy next to the LLM judge.** Final answers are checked against the engine's figure, and every arithmetic line is recomputed. The scorer was validated on gold answers (100%) and caught 759 of 759 deliberately corrupted lines.
- **Same decoding for base and fine-tuned** (greedy, thinking off) in every comparison; the base baseline was also run with Qwen's recommended sampling.
- **Judge behaviour checked.** In our replication of the AutoScientist judge, 50 of 54 prompts got the same verdict in both answer orders (negligible position bias); the domain comparison randomises answer order.

## Reporting

- **Every run reported, not only the best.** Runs on the release data scored 90.2–95.1%; the card shows the full range. The released model is not the best-scoring run (95.1%, same configuration and data, finished at 23:15 on deadline day, too late to evaluate) but the run whose accuracy we measured (93.3% win rate, 96% calculation accuracy); we did not release a model we had not evaluated.
- **Weaknesses reported with numbers.** The released model scores 0% on Adaption's general domain set; we publish that and the measured tradeoff with domain rows.
- **Changes that affect the judge are disclosed.** Plain citations instead of 2025-Act section numbers (same figures, replicated judge 72.5% to 87.5%) are explained in the card. A system prompt we tested for general questions gave only a small gain and is not shipped.
- **Correct, current law kept even where the judge penalises it.** Gemini 3.1 Pro predates the Income-tax Act 2025 and the 2026 Labour Code rules: reading our general answers, it called "Tax Year 2026-27", Form 130 and the Labour Codes "hallucinated" or "not yet implemented" in about 21 of 58 losses. We did not remove the tax year, the dates or the 2026 rules to win those comparisons; the answers stay correct for the people who will use them, and the lost points are reported as a judge limitation. (Citation softening only swapped new section and form numbers for plain names; no rule, date or figure was removed.)
- **Tool outputs checked before acting.** Each Visualize chart was checked against the row metadata; one was wrong (refunds shown as 30%, actually 7%) and we said so. In the final Visualize pass, it flagged 240 rows as computing gratuity for an unstated permanent employee; checked against the data, the F&F rows all state the assumption, and the rest are retrenchment calculations, where compensation does not depend on contract type. Its "14.6% near-duplicates" are rows from the same scenario family with different amounts, dates and wording, which is by design; no pair of prompts reaches 85% textual similarity.

## Release integrity

- **The released adapter is byte-identical to the AutoScientist output** (SHA-256 match with the downloaded checkpoint), and the merged weights reproduce the adapter's outputs token for token. Hugging Face file hashes were checked after upload.
- **Base provenance.** AutoScientist trains on its provider's copy of Qwen3.5-4B; we evaluated and merged on the public `Qwen/Qwen3.5-4B` at a hash-verified revision.

## Found and fixed during the final experiments (19 Dec 2026)

- **A replay regression, caught and fixed.** Regenerating Working blocks from seeds (the trace fix) reintroduced unsoftened 2025-Act section numbers in 104 rows (regime-at-filing and offer-comparison families). Found by checking section counts before and after; later datasets re-apply the release softening and have 0 such numbers. Runs on the intermediate data (trace fix, batch 8, G2, the domain runs) carried those 104 rows (about 2%).
- **Softening leftovers in Flags text.** A DeepSeek spot-check of 40 rewritten rows found plural citations ("ss.404, 424 and 425") and empty "read with ( )" fragments that the softener missed (64 and 8 rows in the release data; more in the scaled dataset). Cosmetic, no figure affected; the softener now handles both, verified to change zero rupee amounts.
- **Most reviewer "errors" were the reviewer's outdated knowledge.** The same spot-check called the ₹25,000 EPF ceiling from 17 Sep 2026 and the Finance Act 2025 slabs non-existent; both are verified against primary sources. Every figure is engine-checked, so such flags were not acted on.
- **A negative result we report.** Rewriting Adaption's domain-augmentation answers with DeepSeek (then fact-reviewing and correcting them) lowered the official domain win rate from 29% to 11% and did not help the task win rate (79% vs 80%). We report it and did not use the rewritten rows further.
- **Domain augmentation does not degrade the core skill.** The 1,500-domain-row model answers 97% of calculation questions correctly vs 96% without domain rows; its lower task win rate comes from domain questions entering the held-out set, not from worse calculations.
- **Judge instructions alone move the score.** Adaption's custom-rubric evaluation, rescoring the same 200 held-out generations with the same judge model and Adaption's own auto-generated rubric (unchanged), gave 98% vs 93.3% official.
