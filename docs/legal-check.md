# Payroll gold answers: legal check with citations

Dec 15, 2026 @Alok

## Summary

The coordinator's draft answers hold for S01, L01 and the test mix, and S03 is correct. One answer needs fixing: at 4 years 7 months the gratuity case should be "not eligible by default, with a flag and a question", not a flat "not eligible".

| Question | Verdict | Change to gold answers | How settled |
| --- | --- | --- | --- |
| 1. S01 joining bonus | A bonus with a clawback isn't guaranteed. Keep "A wins by ₹98,520" and add the with-bonus figure | Add `B_inhand_with_bonus_if_stays_12m` = ₹15,48,560 and `B_minus_A_if_bonus_kept` = ₹26,260. Add a flag that a repaid bonus isn't deductible (ITAT ruling) | Design choice, safe. The tax side is settled at ITAT level only |
| 2. L01 notice set-off against gratuity | Leans against set-off. The statute and every High Court ruling I read say no. The Supreme Court rulings that allowed withholding were for housing dues under the employer's own rules | Keep ₹1,83,641 as the "if fully netted" figure. Add gratuity ₹2,42,308 as payable separately, and the other items net to −₹58,667. Add a flag | Unsettled |
| 3. Gratuity at 4y 7m | Not eligible on a plain reading. In a 5-day-week office, the 4 years + 190 days argument can reach it if weekly offs count | Change the 4y 7m training family to "not eligible by default + flag + ask whether the office works 5 or 6 days" | Unsettled. No Supreme Court ruling, and no ruling yet under the Code |
| 3b. Fixed-term 1 year | Confirmed. The final Central Rules (8 May 2026) keep a 1-year minimum | None | Settled for now. Academics question whether rules can add it |
| 3c. Code in force | Confirmed. In force from 21 Nov 2025; the Gratuity Act is repealed | None | Settled |
| 4. S03 slabs and rebate | Correct: ₹74,100. FY 2026-27 slabs unchanged; s.156(2) rebate and marginal relief applied right | None | Settled |
| 5. Test mix | Keep the 33. Add 12 to 15 switch and exit cases | Add cases, including the new edge cases below | Design choice |

## Q1. Joining bonus with a 12-month pro-rata clawback (S01)

**Verdict: the bonus isn't guaranteed pay, so keep "A wins" as the headline and add the with-bonus figure.** No statute defines "guaranteed" pay. The user asked for guaranteed pay only, and a clawback makes the bonus conditional on staying. That makes this a design choice, and showing both figures is the safe answer.

The figures, re-run through engine.py today:

| Scenario | A (Bengaluru) | B (Gurugram) | Result |
| --- | --- | --- | --- |
| Guaranteed only (bonus excluded) | ₹15,22,300 | ₹14,23,780 | A wins by ₹98,520 |
| B's bonus kept (stays 12 months) | ₹15,22,300 | ₹15,48,560 | B wins by ₹26,260 |

The bonus adds ₹1,24,780 net to B, because ₹25,220 of it goes in tax (taxable income moves from ₹14.85L to ₹16.35L, part at 15% and part at 20%, plus cess).

**Tax treatment.** A joining bonus is salary. From 1 Apr 2026, salary is charged under s.15 of the Income-tax Act 2025, and s.16 gives the inclusive meaning of salary, which includes bonus ([TaxGuru note on salary under the 2025 Act](https://taxguru.in/income-tax/income-salary-income-tax-act-2025-practical-note-01-04-2026.html)). This replaces s.15 and s.17(1) of the 1961 Act. The CLAUDE.md shorthand "s.17" should now read "s.16" for the meaning of salary. In the 2025 Act, s.17 covers perquisites.

**Tax on a clawback (unsettled, flag it).**

- No provision lets an employee reduce taxable salary for a bonus repaid to an employer.
- In *S.S.N. Ravi v. ACIT*, ITA No. 933/Mds/2015 (ITAT Chennai, 6 May 2016, AY 2008-09), a ₹25 lakh sign-on bonus refunded to Barclays could not be deducted from taxable salary ([ClearTax summary](https://cleartax.in/s/sign-on-bonus-refunded-employer-cannot-reduced-taxable-salary-case-law)). There, the new employer had reimbursed the refund, which weakens it as a general rule. The order text on TaxTMI (2016 (5) TMI 1144) confirms the result: the addition was upheld because the amount was received during employment, "Decided against assessee". It is a tribunal ruling, not binding precedent.
- TDS already deposited isn't refunded by the employer. If recovery happens in the same tax year, some employers reverse it in payroll before issuing Form 130. If it happens in a later year, no clear relief exists.

**Gold-answer change for S01:** add the with-bonus row as a conditional figure. Add the flag: "if you leave early and repay, the tax already paid on the bonus is unlikely to be refunded". J04 already handles the clawback itself.

## Q2. Setting off notice-shortfall recovery against gratuity (L01)

**Verdict: leans against set-off, but untested at the Supreme Court for notice pay, so don't net it silently.** The statute and every High Court ruling I read bar deductions from gratuity outside the forfeiture grounds, and one deals with notice pay directly. The Supreme Court rulings that allowed withholding were about company housing under the employer's own gratuity rules. In one of them the Gratuity Act didn't apply at all.

**What the statute says**

- Code on Social Security 2020, [s.53(6)](https://www.advocatekhoj.com/library/bareacts/codeonsocialsecurity/53.php) allows forfeiture on only two grounds. The first is to the extent of damage or loss to the employer's property. The second is wholly or partly for riotous or violent conduct, or an offence involving moral turpitude in the course of employment. Notice shortfall is neither. This carries over s.4(6) of the Gratuity Act 1972.
- [s.151(1)](https://www.advocatekhoj.com/library/bareacts/codeonsocialsecurity/151.php) says amounts under Chapters III to VII, which include Chapter V on gratuity, can't be assigned, charged or attached for the employee's debts. This replaces s.13 of the 1972 Act. It protects against court attachment and doesn't squarely address an employer's own set-off.

**Case law against set-off (pro-employee)**

- *Jaswant Singh Gill v. Bharat Coking Coal Ltd.*, Supreme Court (S.B. Sinha and Markandey Katju JJ.), 10 Nov 2006, (2007) 1 SCC 663. The Act is "a complete code" that sets the conditions on which gratuity may be denied, and it "must prevail over the Rules" ([judgment](https://main.sci.gov.in/jonew/judis/28231.pdf)).
- *Fertilizers and Chemicals Travancore Ltd. v. Sebastian K. John*, Kerala High Court Division Bench (Manjula Chellur CJ and K. Vinod Chandran J.), W.A. No. 1311 of 2013, 29 Aug 2013, reported 2014 LLT 72. The employer tried to recover salary in lieu of notice and leave salary from the gratuity of an employee who resigned. The court held it "cannot be permitted to recover amounts... from the gratuity amounts" and that "the statutory provisions specifically prohibit such recovery" ([judgment](https://www.casemine.com/judgement/in/56e66b15607dba6b534379c5)).
- *Canara Bank v. M. Shantha Kumari*, Karnataka High Court (Suraj Govindaraj J.), W.P. No. 11463 of 2020, 13 Sep 2022. A bank "could not have adjusted" an employee's home loan "from and out of gratuity amount" ([judgment](https://www.livelaw.in/pdf_upload/gratuity-amount-440124.pdf)).
- *Cuttack Central Co-operative Bank Ltd. v. Joint Labour Commissioner*, Orissa High Court Division Bench (Harish Tandon CJ and Murahari Sri Raman J.), WA No. 323 of 2025, 18 Sep 2025. Gratuity "cannot be forfeited nor be denied in absence of any power conferred upon the employer" ([judgment](https://www.verdictum.in/pdf_upload/cuttack-central-co-operative-bank-ltd-vs-the-joint-labour-commissioner-others-626208watermark-1749723.pdf)).

**Case law allowing withholding (pro-employer)**

- *Secretary, ONGC Ltd. v. V.U. Warrier*, Supreme Court (Ruma Pal and C.K. Thakker JJ.), 20 Apr 2005, (2005) 5 SCC 245. Recovery of penal rent from gratuity without consent was upheld under ONGC's own gratuity regulations. The Court held the Gratuity Act didn't apply, because the employee's pay was above the Act's wage ceiling at the time ([judgment](https://future.indiankanoon.org/doc/606684/)).
- *SAIL v. Raghbendra Singh*, SLP (C) No. 11025/2020, Supreme Court order (Kaul, Maheshwari and Roy JJ.), 15 Dec 2020. Penal rent "can be adjusted against the dues payable including gratuity", relying on ONGC. The order doesn't mention the Gratuity Act ([order](https://api.sci.gov.in/supremecourt/2020/14950/14950_2020_39_6_25119_Order_15-Dec-2020.pdf)).
- *Management of SAIL v. Shambhu Prasad Singh*, 2026 LiveLaw (SC) 262, Supreme Court (Pankaj Mithal and S.V.N. Bhatti JJ.), 18 Mar 2026. SAIL may withhold gratuity under Rule 3.2.1(c) of its own Gratuity Rules 1978 until quarters are vacated. The judgment doesn't discuss the Gratuity Act and says its penal-rent fixation "shall not be treated as a precedent" ([judgment](https://www.livelaw.in/pdf_upload/2026/04/18/2026-livelaw-sc-262-management-of-steel-authority-of-india-v-shambhu-prasad-singh-18-mar-2026-668420.pdf)).

All three pro-employer rulings involve PSU housing dues under the employer's own gratuity rules. None of them applies the Gratuity Act's forfeiture section or involves notice pay at a private employer.

**Gold-answer change for L01.** The arithmetic stays, and the framing changes:

| Item | Amount |
| --- | --- |
| Gratuity (6 counted years × ₹70,000 × 15/26) | ₹2,42,308, payable in full within 30 days |
| Leave encashment (22 × ₹70,000 / 30) | ₹51,333 |
| Notice recovery claimed (30 days at gross) | ₹1,10,000 |
| Net of non-gratuity items | −₹58,667 (owed by employee, subject to the 50% cap on final wages) |
| Net if employer offsets everything | ₹1,83,641 |

Keep `net_of_three` = 183641 as the "if netted" figure. Add `gratuity_payable_separately` = 242308 and `net_excluding_gratuity` = −58667. Add the flag: "Deducting notice recovery from gratuity can be challenged. The Code allows forfeiture only for damage or misconduct, and the Kerala High Court (FACT v. Sebastian K. John, 2013) barred deducting notice pay from gratuity. Raise it before the Controlling Authority."

## Q3. Gratuity at 4 years 7 months, fixed-term, and commencement

**Verdict: "not eligible" is the right default, but it needs a flag and a question.** The coordinator's "7 months falls short" holds only for 6-day-week offices. Most salaried offices work 5 days, where the threshold is 190 days, and 7 months can reach it.

**The statute.** [s.53(1)](https://www.advocatekhoj.com/library/bareacts/codeonsocialsecurity/53.php) requires "not less than five years" of continuous service. [s.54](https://www.advocatekhoj.com/library/bareacts/codeonsocialsecurity/54.php) carries over s.2A of the 1972 Act. An employee is deemed in continuous service for a year if they actually worked 240 days in the preceding 12 calendar months. The threshold is 190 days in an establishment that works less than six days a week. Paid leave, lay-off, accident absence and maternity leave count as days worked.

**Case law on 4 years + 240 days (under the 1972 Act)**

- *Mettur Beardsell Ltd. v. Regional Labour Commissioner (Central)*, Madras High Court (S.M. Abdul Wahab J.), W.P. No. 2135 of 1987, 12 Jun 1996. Service of 4 years 10 months 18 days was held to be "five years of service", applying s.2A's 240-day rule to s.4(1) ([judgment](https://www.casemine.com/judgement/in/56e12a1e607dba3896621671)).
- *Sreeja B. v. Regional Joint Labour Commissioner*, Kerala High Court (K. Vinod Chandran J.), W.P.(C) Nos. 13911, 13915 and 13916 of 2012, 5 Mar 2015. Service of over 4 years 9 months qualified if the employee worked 240 days in each 12-month block counted back from the exit date. Here the short block was the first year ([judgment](https://www.casemine.com/judgement/in/56b48cf3607dba348ffefd6b)).
- *TV Today Network Ltd. v. Ankita Sodhi*, Delhi High Court (Chandra Dhari Singh J.), W.P.(C) 6271/2019, 20 Feb 2024. Service of 4 years 11 months 20 days qualified. "Continuous services" must be read liberally, as 240 days in a year ([judgment](https://future.indiankanoon.org/doc/194299055/)).
- No contrary ruling found. My earlier draft listed *Rajasthan SRTC v. Mohani Devi* (SC, 15 Apr 2020) as against. The full judgment shows it's about a 27-year employee's resignation and never discusses s.2A ([judgment](https://hcraj.nic.in/sci/2020/3-2236-2020_2020-04-15.pdf)), so I removed it.
- Every verified case involves at least 4 years 9 months. None has tested a gap as short as 7 months. The Supreme Court hasn't ruled, and no court has ruled under s.54 of the Code yet. The wording is the same, so the High Court reading very likely carries over.

**Do weekly offs count as days worked?** In *Workmen of American Express International Banking Corp. v. Management*, Supreme Court (O. Chinnappa Reddy and V. Khalid JJ.), 28 Aug 1985, (1985) 4 SCC 71, the Court read "actually worked" in s.25B of the Industrial Disputes Act. That's the same phrase s.54 uses. It covers days "for which he had been paid wages either under express or implied contract of service or by compulsion of statute" ([judgment](https://future.indiankanoon.org/doc/794165)). The Karnataka High Court applied the paid-days limit the other way in *Himalaya Drug Co. v. Taj Ahmed* (10 Mar 2005): unpaid Sundays and holidays don't count ([judgment](https://future.indiankanoon.org/doc/1757019/)). A monthly-salaried employee is paid for weekly offs and holidays, so on this reading those days count. Whether a court would carry this into s.54 for gratuity is untested.

**Where the fifth-year block reaches the threshold**

| Office week | Threshold | Counting only working days | Counting weekly offs and paid holidays |
| --- | --- | --- | --- |
| 6 days | 240 | about 4y 9m | about 4y 8m |
| 5 days | 190 | about 4y 9m | about 4y 6.5m, so 4y 7m arguably qualifies |

**Gold-answer change for the 4y 7m training family:** "Not eligible on the plain 5-year rule. In a 5-day-week office, some High Courts' 4 years + 190 days reading could make you eligible if weekly offs count, which is untested. Ask whether the office works 5 or 6 days." This is a good ask-don't-guess case. Keep 4y 9m+ as "likely eligible, contested".

**Fixed-term employees: 1 year confirmed.** s.53(1)'s proviso waives the 5-year requirement when a fixed term expires. The Code itself names no minimum. The final Social Security (Central) Rules 2026, G.S.R. 344(E) of 8 May 2026, keep a 1-year minimum ([Khaitan & Co](https://www.khaitanco.com/sites/default/files/2026-05/ERGO-central-rules-under-labour-codes-notified.pdf), [EY alert](https://www.ey.com/content/dam/ey-unified-site/ey-com/en-in/technical/alerts-hub/documents/2026/05/final-rules-published-by-central-government-under-new-labour-codes.pdf)). The government's [PIB release](https://pib.gov.in/PressReleasePage.aspx?PRID=2192463) also says "one year". One academic piece argues a rule can't add a condition the Code lacks ([CNLU](https://carcil.cnlu.ac.in/?p=501)). L02 stands.

**Commencement: confirmed.** S.O. 5319(E) brought ss.1 to 14 and 17 to 141 of the Code, which include ss.53 to 58, into force on 21 Nov 2025. The Payment of Gratuity Act 1972 is repealed from that date ([SCC Online](https://www.scconline.com/blog/post/2025/11/26/enforcement-dates-of-labour-codes-legal-news/)). Final Central Rules were notified on 8 May 2026. They dropped the draft's list of exclusions from gratuity wages, so gratuity uses the Code's "wages" definition with the 50% rule. That matches J06.

## Q4. S03 slabs and rebate

**Verdict: S03's ₹74,100 is correct.** Budget 2026 (1 Feb 2026) made no change to slabs for FY 2026-27, and the Income-tax Act 2025 took effect on 1 Apr 2026 ([Scroll](https://scroll.in/latest/1090410/scroll_in)). The rebate now sits in [s.156(2)](https://www.incometaxindia.gov.in/w/section-156-88) for income taxed under s.202(1). It gives 100% of tax up to ₹60,000 when income is at most ₹12 lakh. Above that, marginal relief applies only where the tax exceeds the income over ₹12 lakh.

Re-run through engine.py today: ₹13,50,000 salary less the ₹75,000 standard deduction gives ₹12,75,000. Slab tax is ₹20,000 + ₹40,000 + ₹11,250 = ₹71,250. That's below the ₹75,000 excess, so no relief applies. Cess of ₹2,850 gives **₹74,100**. The baseline model's ₹1,36,500 used old slabs and skipped the rebate, as Alok found.

One naming fix: CLAUDE.md calls s.156 "was 87A", which is right. Code comments and gold flags should cite s.156 and s.202 for TY 2026-27 rather than s.87A and s.115BAC, which still appear in many secondary sources.

## Test-set mix and new edge cases

**Keep the 33 cases and add 12 to 15 switch and exit cases,** so the eval matches the 45/40/15 training mix. This research suggests these new exit cases:

- [ ] Gratuity at 4y 7m, office week not stated: expected answer asks for it and flags the 190-day reading
- [ ] Gratuity at 4y 7m, 6-day week: not eligible
- [ ] F&F where HR deducts notice pay from gratuity: flag s.53(6) and the Kerala HC ruling
- [ ] Employer withholds gratuity for an unpaid company loan: contested, cite Orissa HC (Oct 2025)
- [ ] Fixed-term contract ending at 11 months: not eligible under the 2026 Rules, flag the vires debate
- [ ] Joining bonus repaid in a later tax year: no deduction, cite S.S.N. Ravi

**Verification against full texts (updated 15 Dec).** I read every ruling cited above from its full judgment or order, except two. S.S.N. Ravi is from the order text on TaxTMI. The 1-year fixed-term rule is from two law-firm alerts: the egazette text of G.S.R. 344(E) wouldn't load from here. Three things changed in this pass. Mohani Devi is out, because it never discusses the 240-day rule. Two cases I couldn't find in full text are dropped: Yada Laxmi (AP HC) and Salem Textiles (Madras HC). The Karnataka BMRCL ruling is dropped too, because the judgment I found was a different case. The Kerala notice-pay ruling is confirmed and is from 2013, not 2014. None of this changes a gold-answer recommendation. Q2 leans more clearly towards the employee, and Q3's case law all involves 4 years 9 months or more.
