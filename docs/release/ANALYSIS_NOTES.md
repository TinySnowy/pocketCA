# Analysis notes (19 Dec 2026), raw results for the report

All accuracy figures: 550 unseen held-out calculation questions (held-out v2 regenerated under current rules), scored by code against the engine (headline-strict). Win rates: Gemini 3.1 Pro head-to-head vs base Qwen3.5-4B.

## Paired significance (McNemar exact, same 550 questions)

| Comparison | Only first right | Only second right | p |
|---|---|---|---|
| Draw F vs trace fix | 6 | 27 | 0.0003 |
| Draw F vs draw G (15% general rows) | 9 | 24 | 0.014 |
| Run 1 vs draw F | 15 | 59 | 2.6e-7 |
| Base vs draw F | 0 | 498 | ~1e-150 |

## Accuracy by input style

| Style | n | Base | Run 1 | Draw F | Trace fix | Draw G |
|---|---|---|---|---|---|---|
| Casual / WhatsApp | 329 | 2% | 81% | 91% | 95% | 95% |
| Hinglish | 81 | 0% | 85% | 91% | 95% | 91% |
| Email to HR | 78 | 0% | 90% | 94% | 99% | 94% |
| Form 130 Part B text | 20 | 0% | 90% | 95% | 100% | 100% |
| HR letter | 15 | 0% | 93% | 93% | 100% | 100% |
| Offer letter | 12 | 0% | 83% | 92% | 100% | 100% |
| AIS extract | 10 | 0% | 100% | 100% | 90% | 100% |
| Relieving letter | 5 | 0% | 60% | 100% | 100% | 100% |

## Why base fails (pattern counts on base answers; approximate)

Switch / TDS questions (330): never considers the rebate 91%; uses pre-2025 rules (old slabs, ₹7 lakh rebate, 87A) 66%; omits the 4% cess 56%; standard deduction per employer 11%; runs out of tokens 2%.
Exit questions (220): cites the replaced pre-Code laws 26%; no 15/26 gratuity formula 25%; runs out of tokens 3%.

## Judge analysis (replica: Gemini 3.1 Pro, neutral prompt, one order randomised)

- Trace-fix model vs base, 200 held-out questions: 93.0% win (93.8% ties as half); official task WR of comparable runs 92–93%.
- 14 non-wins: knowledge gap ("hallucinated" 2025/2026 rules) 8, preference for HR practice / company policy over the law 4, language match 1, genuine model error 1. Our final answer was correct in 13 of 14.
- Provenance test (19 answers, same base answers and order): non-wins 9 → 5; all 10 prior wins held. Reasons changed from "hallucinates non-existent tax slabs" to "correctly applies the latest tax slabs introduced in Budget 2025".
- Custom-rubric rescore in Adaption (same 200 generations, same judge model, Adaption's auto-generated rubric unchanged): draw F 98% vs official 93.3%.

## Domain (official "Personal Finance" chart)

| Run | Domain rows | Calc rows | Task WR | Domain WR |
|---|---|---|---|---|
| G2 | 0 (883 payroll-general) | 4,905 | 84.8% | 3% |
| 1,500 Adaption domain rows | 1,500 | 4,905 | 80.0% | 29% |
| 4,000 Adaption domain rows | 4,000 | 4,905 | 73% | 37% |
| Rewritten + reviewed domain rows | 1,479 | 4,905 | 78.3% (rerun pending) | no chart shown |

Content of Adaption's "Personal Finance" augmentation pool (1,500-row sample): US consumer complaints, Kenyan M-Pesa credit labels, Reddit personal finance, US/Quebec labour law, US job postings; personal-finance 937, HR 355, legal 208; 285 one-word label answers; 19 duplicate questions.

## Our domain proxy (100 unseen general payroll/tax questions, Gemini)

| Model | Overall | 45 independently written | 55 same-generator |
|---|---|---|---|
| Draw F (0%) | 8.0% | 4.4% | 10.9% |
| Draw D (8%) | 23.5% | 22.2% | 24.5% |
| Draw G (15%) | 41.0% | 33.3% | 47.3% |
| Local control (15%) | 50.5% | 42.2% | 57.3% |
| Local treatment (33%) | 59.5% | 50.0% | 67.3% |
