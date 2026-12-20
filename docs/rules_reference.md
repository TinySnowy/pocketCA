# Rules reference for answers (primary-source verified, 17 Dec 2026)

Source: docs/Payroll Claims Verification TY 2026-27 and Labour Codes.md (checked against the primary texts listed below), plus the house conventions in the appendix. Where this conflicts with older rules you may remember, this wins.


Checked 17 December 2026 against the primary texts:

- [Income-tax Act 2025, as amended by the Finance Act 2026](https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf) (CBDT)
- [Code on Social Security 2020](https://apps.labour.gov.in/cgit/sites/default/files/Social%20Security%20Code,%202020.pdf), as on 21 Nov 2025
- [Social Security (Central) Rules 2026, G.S.R. 344(E)](https://labour.tn.gov.in/pdf/codes/central_social_security.pdf)
- [Code on Wages 2019](https://www.meglc.gov.in/labour_codes/THE%20CODE%20ON%20WAGES,%202019.pdf)
- [Industrial Relations Code 2020](https://www.indiacode.nic.in/indiacode/bitstream/123456789/22040/1/A2020-35.pdf), as on 2 Apr 2026
- [OSH Code 2020](https://www.indiacode.nic.in/bitstream/123456789/22041/1/2020-37.pdf)
- [MoLE compilation of FAQs on the Labour Codes, as on 25.10.2026](https://www.labour.gov.in/static/uploads/2026/11/da640b1558a315e81e22ce5ac12f463f.pdf) ("MoLE FAQ")

"Inference" means the rule follows from the text but no official source states it in those words.

## Corrections needed (summary)

| # | Claim in training data | Finding | Change |
|---|---|---|---|
| 7 | Fixed-term gratuity "pro rata": unclear whether months are counted strictly | Rule 33(1)(a) needs at least 1 year; after that, a part year of 6 months or more rounds up to a full year | Use the rounding rule, not strict months |
| 10 | Interest on late gratuity | s.56(4): the rate is notified and capped at the long-term deposit rate. The general 12% notification (S.O. 2698(E), s.127) may not cover gratuity | Flag the rate as unsettled; don't state a fixed rate |
| 13 | No-PAN EPF TDS at 20% or the maximum marginal rate | s.397(2)(b)(i): the higher of 10% or 20%, so 20%. No maximum marginal rate | Say 20% |
| 17 | Retrenchment: one month's notice or pay in lieu | Correct only under s.70. Under Chapter X (300+ workers; factories, mines and plantations only), s.79 requires **3 months'** notice plus prior permission. Both need at least 1 year's continuous service | Add the 1-year condition and the 3-month rule |
| 19 | Notice-pay recovery from wages "debatable" | Not among the permitted deductions in s.18(2)(a)–(o); s.18(1) bars any deduction not authorised | Say it is **not an authorised wage deduction**; the employer's remedy is a contract claim |
| 22 | Whether EPF uses the 50% add-back yet: "unsettled" | MoLE FAQ Q5 answers "Yes"; FAQ Q131 says PF uses the SS Code s.2(88) definition, which has the same proviso | Treat as settled per the official FAQ |
| 28 | Two-month full PF withdrawal after job loss | Approved by the EPFO trustee board (CBT) on 19 Nov 2026, **not notified**; EPF Scheme 2026 para 49(2) still says 12 months | Say it's approved but not yet in force; 12 months applies |
| 27 | No-PT list | Odisha repealed PT from 1 Apr 2026 (secondary source; the ordinance itself not seen) | Keep Odisha in the list, but date it from 1 Apr 2026 |

Everything else is confirmed, sometimes with extra detail, as set out below.

## High priority: income tax

**1. Standard deduction**

- Confirmed: s.19(1), Table Sl. No. 2. It is "₹75000 or the salary, whichever is less, where income-tax is computed under section 202(1)", and ₹50,000 in any other case ([ITA 2025](https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf)).
- **Once per year (inference):** the deduction applies when computing the single head "Salaries", which covers all employers, and is capped at the salary. Nothing in the text allows it per employer.

**2. Rebate, s.156**

- s.156(1), old regime: up to ₹12,500 if total income does not exceed ₹5,00,000.
- s.156(2)(a), new regime: up to ₹60,000 if income does not exceed ₹12 lakh.
- s.156(2)(b), marginal relief: the rebate equals the amount by which the tax exceeds the income above ₹12 lakh.
- s.156(3): the rebate can't exceed the tax at s.202(1) rates.
- Source: [ITA 2025](https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf).

**3. Slabs for TY 2026-27 (confirmed unchanged)**

| Regime | Slabs |
|---|---|
| New, s.202(1) | 0–4L nil; 4–8L 5%; 8–12L 10%; 12–16L 15%; 16–20L 20%; 20–24L 25%; above 24L 30% |
| Old, Finance Act 2026 First Schedule Part III (under 60) | 0–2.5L nil; 2.5–5L 5%; 5–10L 20%; above 10L 30% |

- The [Finance Bill 2026 memorandum](https://www.indiabudget.gov.in/doc/memo.pdf) says the s.202 rates are the default, and that Part III applies if the option under s.202(4) is used.

**4. Advance tax when TDS falls short**

- s.404: advance tax is payable if the year's tax is ₹10,000 or more.
- s.405: advance tax = tax on the estimated income minus tax that is **deductible** at source.
- s.403(3): exempts residents aged 60+ with no business income.
- Interest:
  - s.424 (the old s.234B): 1% a month if advance tax paid is under 90% of the assessed tax.
  - s.425 (the old s.234C): for deferring instalments.
- Source: [ITA 2025](https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf).
- **Two employers (inference):** each employer is only required to deduct on its own salary unless Form 122 is filed. The extra tax is therefore not "deductible" by anyone, so advance tax and interest apply.

**5. Choosing the regime when filing**

- The new regime is the default: s.202(1) applies "unless the person exercises the option" ([ITA 2025](https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf)).
- s.202(4)(b): someone with no business income opts "along with the return of income to be furnished under section 263(1)", year by year, whatever the employer used.
- Not checked: the Rules on how an employee tells the employer their regime for TDS.

**6. Form numbers (confirmed)**

| Form | Replaces | Purpose |
|---|---|---|
| 130 | Form 16 | Salary TDS certificate |
| 124 | 12BB | Proof of claims |
| 122 | 12B and 12BAA | Details of income under s.392(4)(a) |
| 39 | 10E | Arrears relief |
| 121 | 15G/15H | Declaration for no TDS |
| 138 | 24Q | Quarterly salary TDS return |
| 123 | 12BA | Perquisites statement |

- Source: [CBDT Forms Navigator](https://www.incometaxindia.gov.in/documents/20117/15818071/navigator-Income-tax-Forms-2026.pdf/9e05997f-48ca-67b7-e333-77e1365d6a4e?version).

## High priority: gratuity (Code on Social Security)

**7. Eligibility**

- s.53(1): 5 years' continuous service, for superannuation, retirement, resignation, death, disablement, or "termination of his contract period under fixed term employment".
- The second proviso waives the 5 years for death, disablement and "expiration of fixed term employment".
- s.53(2), third proviso: fixed-term employees are paid "on *pro rata* basis" ([SS Code](https://apps.labour.gov.in/cgit/sites/default/files/Social%20Security%20Code,%202020.pdf)).
- **Rule 33(1)(a), second proviso, of the 2026 Central Rules:**
  - A fixed-term employee qualifies after "service under the contract for a period of at least one year".
  - Any later period of "six months and more, but less than one year, shall be rounded off to one additional year" ([G.S.R. 344(E)](https://labour.tn.gov.in/pdf/codes/central_social_security.pdf)).
- The MoLE FAQ (Q76, Q99) says an 11-month fixed-term employee does not qualify.
- **Open question:** a fixed-term employee who resigns before the term ends isn't covered by the "expiration" waiver. The 5-year rule may then apply. Flag it rather than state it.

**8. Continuous service, s.54(B)**

- Confirmed: 190 days for staff below ground in a mine "or in an establishment which works for less than six days in a week"; 240 days otherwise.
- For six-month periods: 95 or 120 days.
- Source: [SS Code](https://apps.labour.gov.in/cgit/sites/default/files/Social%20Security%20Code,%202020.pdf).

**9. Formula (confirmed)**

- s.53(2): 15 days' wages "for every completed year of service or part thereof in excess of six months".
- Explanation 3: monthly rate ÷ 26 × 15.
- s.53(3): the ceiling is notified; the MoLE FAQ Q71 says it is "currently ₹ 20 lakhs" ([MoLE FAQ](https://www.labour.gov.in/static/uploads/2026/11/da640b1558a315e81e22ce5ac12f463f.pdf)).

**10. Payment deadline and interest**

- s.56(3): pay within 30 days of the gratuity becoming payable.
- s.56(4): simple interest at the notified rate, "not exceeding the rate notified … for repayment of long term deposits" ([SS Code](https://apps.labour.gov.in/cgit/sites/default/files/Social%20Security%20Code,%202020.pdf)).
- S.O. 2698(E) (29 May 2026, under s.127) sets 12% on "any amount due" under the Code ([MoLE](https://www.labour.gov.in/static/uploads/2026/06/730db9e9a2b244dba77b741b37fd842d.pdf)).
- But s.127 applies "except where expressly provided otherwise", and s.56(4) does provide otherwise. I found no rate notified under s.56(4) itself.
- The old Payment of Gratuity Act rate was 10% (S.O. 874(E), 1987) ([India Code](https://upload.indiacode.nic.in/showfile?actid=AC_CEN_6_6_00038_195219_1517807328217&type=notification&filename=important_notifications_under_pg_act,_1972.pdf)).
- **Treat the rate as unsettled.**

**11. Tax exemption for gratuity**

- s.19(1), Table Sl. No. 5 covers staff under the Payment of Gratuity Act; Sl. No. 6 covers other non-government staff.
- s.19(2)(a): the limit is a lifetime aggregate across employers.
- The limit is ₹20,00,000 ([CBDT, Employees: benefits](https://wm.incometaxindia.gov.in/w/employees-benefits-allowable-1)).
- **Caveat:** Sl. No. 5 still refers to the Payment of Gratuity Act 1972, which the SS Code has replaced. The Act's cross-references haven't been updated.

## High priority: EPF

**12. Wage ceiling**

- S.O. 5109(E), 17 Sep 2026, notifies ₹25,000 a month for Chapter III, effective on publication. It supersedes S.O. 2702(E) of 29 May 2026 ([Gazette](https://www.labour.gov.in/static/uploads/2026/09/2b0f1dbbd3769fc388416186ec145328.pdf)).
- **The September split is prescribed, not your own convention.** The EPFO FAQs on the revision say:
  - September goes in a single ECR (the monthly contribution return).
  - 1–16 Sep is computed at the ₹15,000 ceiling and 17–30 Sep at ₹25,000.
  - Their worked examples use 16/30 and 14/30.
  - Existing EPF members not in EPS, earning ₹15,000–25,000, join EPS from 17 Sep 2026.
  - Source: [EPFO FAQ copy](https://kexcon.in/images/2026/epf.pdf); [Deloitte summary](https://www.deloitte.com/content/dam/assets-zone1/in/en/docs/services/tax/2026/in-tax-ges-epfo-issues-faqs-on-revision-of-statutory-wage-ceiling-to-inr-25000-pm-final.pdf).
- The FAQ copy I read doesn't show a circular number.

**13. TDS on EPF withdrawal**

- s.392(7): 10% when the payment is ₹50,000 or more and the balance is taxable because Schedule XI Part A para 8 doesn't apply.
- Without a PAN, s.397(2)(b)(i) applies: the higher of the specified rate or 20%, so **20%, with no maximum marginal rate**.
- Form 121 (no-TDS declaration) is available under s.393(6).
- **Tax-free cases, para 8(1):**
  - 5 or more years' continuous service;
  - termination for ill-health, closure or other causes beyond the employee's control;
  - transfer to a new employer's fund;
  - transfer to NPS.
- Para 8(2): service with earlier employers counts when their balance was transferred.
- Source: [ITA 2025](https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf).

**14. Tax on a withdrawal before 5 years**

- Schedule XI Part A para 9: the tax officer recomputes each past year's tax as if the fund had never been recognised, and the difference is payable in the year of withdrawal.
- The usual split (employer share and interest taxed as salary, employee share taxed only if a deduction was claimed) is the standard way of applying that recomputation. **The Act text does not spell it out (inference).**
- TDS is a prepayment, credited against the final tax.

**15. Transfer**

- EPF Scheme 2026 (G.S.R. 525(E), 29 Jun 2026), para 43:
  - the member applies on the designated portal;
  - the Commissioner "may provide for facilities for the transfer of funds in an automated manner" ([TaxGuru text of the Scheme](https://taxguru.in/corporate-law/employees-provident-funds-scheme-2026.html); [e-Gazette](https://egazette.gov.in/WriteReadData/2026/273957.pdf), not read in full).
- The Scheme doesn't name Form 13.
- In practice, an Aadhaar-linked UAN transfers automatically, and online Form 13 is the fallback ([secondary guide](https://peid.in/blog/how-to-transfer-pf-after-job-change)). Not confirmed with an EPFO circular.

## Medium priority: exit and wages

**16. Statutory bonus**

- Code on Wages s.26(1):
  - 30 days' work in the year;
  - minimum 8.33% of wages or ₹100, whichever is higher;
  - s.26(3): maximum 20%.
- S.O. 4711(E), 25 Aug 2026: eligible if wages are ₹21,000 a month or less ([MoLE](https://www.labour.gov.in/static/uploads/2026/09/1f92b29d09af1539e8cbe0c8acb7a52b.pdf)).
- S.O. 4710(E): wages above ₹7,000 are counted as ₹7,000 or the minimum wage, whichever is higher ([MoLE](https://www.labour.gov.in/static/uploads/2026/09/3977906b27b1b53b9b98c245091b0726.pdf)).
- s.39(1): paid into the bank account within 8 months of the year's end.
- s.29: disqualification for fraud, violence, theft or sexual harassment.
- Source: [Code on Wages](https://www.meglc.gov.in/labour_codes/THE%20CODE%20ON%20WAGES,%202019.pdf).

**17. Retrenchment (IR Code)**

- s.70 applies only to a worker with at least 1 year's continuous service:
  - one month's notice in writing, or wages in lieu;
  - 15 days' average pay per completed year or part over 6 months;
  - notice to the government.
- s.83: Re-Skilling Fund contribution of 15 days' last-drawn wages, credited to the worker within 45 days. This is in addition to compensation (MoLE FAQ Q176).
- Chapter X:
  - s.77: 300 or more workers, but only factories, mines and plantations.
  - s.79: **3 months'** notice plus prior permission.
- s.2(zr) excludes managerial and administrative staff, and supervisors on more than ₹18,000 a month.
- Sources: [IR Code](https://www.indiacode.nic.in/indiacode/bitstream/123456789/22040/1/A2020-35.pdf); [MoLE FAQ](https://www.labour.gov.in/static/uploads/2026/11/da640b1558a315e81e22ce5ac12f463f.pdf).

**18. Tax on retrenchment compensation**

- s.19(1), Table Sl. Nos. 10–11: the lowest of the amount received, the Industrial Disputes Act s.25F(b) amount, or the notified amount ([ITA 2025](https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf)).
- The notified amount is ₹5,00,000 ([CBDT](https://wm.incometaxindia.gov.in/w/employees-benefits-allowable-1)).
- The Act still cites the Industrial Disputes Act.

**19. Notice-pay recovery**

- Code on Wages s.18(1): "there shall be no deductions from the wages … except those as are authorised under this Code".
- s.18(2)(a)–(o) is the closed list. It has no item for a notice shortfall; (f) covers only advances and overpaid wages ([Code on Wages](https://www.meglc.gov.in/labour_codes/THE%20CODE%20ON%20WAGES,%202019.pdf)).
- So it is **not an authorised deduction**, and the employer's remedy is a contract claim, limited by Contract Act s.74.
- Grey area: netting it against amounts that aren't wages, such as one-off leave encashment (MoLE FAQ Q7), isn't addressed.

**20. Gratuity set-off**

- Confirmed: *Fertilizers and Chemicals Travancore Ltd v. Sebastian K. John*, Kerala HC, W.A. No. 1311 of 2013, decided 29 Aug 2013. Notice pay and leave salary cannot be recovered from gratuity; only the s.4(6) forfeiture grounds apply ([CaseMine](https://www.casemine.com/judgement/in/56e66b15607dba6b534379c5)).
- Under the Code, the forfeiture grounds are in s.53(6). The closest protection clause is s.151, which is worded differently from the old Payment of Gratuity Act s.13. **The case's reasoning probably still applies, but no court has ruled on it under the Code.**

**21. Leave encashment**

- OSH Code s.32(1) covers "every worker":
  - eligible after 180 days' work;
  - 1 day of leave per 20 days worked;
  - carry-forward of up to 30 days;
  - encashment at year end on demand, and of any excess over 30 days;
  - on quitting or dismissal, pay in lieu within 2 working days ([OSH Code](https://www.indiacode.nic.in/bitstream/123456789/22041/1/2020-37.pdf)).
- "Worker" excludes managerial staff and supervisors on more than ₹18,000 (MoLE FAQ Q189). For them, company policy governs.
- Tax:
  - s.19(1), Table Sl. No. 14 covers encashment at retirement "whether on superannuation or otherwise", capped at ₹25,00,000 ([CBDT](https://wm.incometaxindia.gov.in/w/%E2%80%8B%E2%80%8Bretirement-benefits)).
  - Encashment received while still in service is fully taxable.
- **Unverified:** whether resignation counts as "otherwise". No CBDT page I read says so. Flag it in the answers.

**22. 50% add-back**

- Code on Wages s.2(y) proviso: allowances above one-half of total pay are added back to wages ([Code on Wages](https://www.meglc.gov.in/labour_codes/THE%20CODE%20ON%20WAGES,%202019.pdf)).
- The MoLE FAQ settles that it applies to PF:
  - Q5: social security wages follow "the same 50% ceiling rule". Answer: "Yes".
  - Q131: PF uses SS Code s.2(88).
  - Q7–8: leave encashment is excluded.
  - Source: [MoLE FAQ](https://www.labour.gov.in/static/uploads/2026/11/da640b1558a315e81e22ce5ac12f463f.pdf).

## Medium priority: other income tax

**23. Arrears relief**

- s.157(1) covers arrears or advance salary, profits in lieu of salary, and family-pension arrears ([ITA 2025](https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf)).
- The claim form is **Form 39**, which replaces 10E ([CBDT Forms Navigator](https://www.incometaxindia.gov.in/documents/20117/15818071/navigator-Income-tax-Forms-2026.pdf/9e05997f-48ca-67b7-e333-77e1365d6a4e?version)).
- s.157(2): no relief on an amount already deducted under Table Sl. No. 12 (VRS).

**24. Professional tax deduction**

- Confirmed: s.19(1), Table Sl. No. 1 allows the "entire amount".
- s.202(2)(a)(iv) denies it in the new regime.
- Source: [ITA 2025](https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf).

**25. Repaid joining bonus**

- Confirmed: *S.S.N. Ravi v. ACIT*, ITA No. 933/Mds/2015, ITAT Chennai, 6 May 2016. A refunded ₹25 lakh sign-on bonus was not deductible from salary; the appeal was dismissed ([CaseMine](https://www.casemine.com/judgement/in/5cb0f9e54a9326509cff16d7)).
- The ruling was under the 1961 Act.

**26. Contract Act s.74**

- Confirmed: the injured party gets "reasonable compensation not exceeding the amount so named", whether or not actual loss is proved ([Contract Act](https://lddashboard.legislative.gov.in/sites/default/files/A1872-09.pdf)).

## Low priority: professional tax and the rest

**27. Professional tax slabs**

| State | Salaried slabs | Source quality |
|---|---|---|
| Maharashtra | Men: up to ₹7,500 nil; ₹7,501–10,000 ₹175; above ₹10,000 ₹200 (₹300 in Feb). Women: up to ₹25,000 nil, then ₹200 (₹300 in Feb) | Secondary only ([CalcGuru](https://calcguru.in/wp-content/uploads/2026/11/Maharashtra-Professional-Tax-Slab-FY-2026-27.pdf)) |
| Karnataka | ₹25,000 and above: ₹200 a month, ₹300 in February (Act 33 of 2025); nil below | Primary ([Karnataka Act](https://www.indiacode.nic.in/bitstream/123456789/6864/1/35_of_1976_(e).pdf)) |
| Telangana | Up to ₹15,000 nil; ₹15,001–20,000 ₹150; above ₹20,000 ₹200 | Primary ([Telangana Act](https://law.telangana.gov.in/fileShow?fileName=/Uploads/LawDepartment/pdf/Act+22+of+1987_13012023_143044.pdf)) |
| Andhra Pradesh | Same as Telangana | Primary, but the text is dated July 2020 ([AP Act](https://aptransco.gov.in/documents/885/profession-tax-act.pdf)) |
| Gujarat | Up to ₹12,000 nil; above ₹12,000 ₹200, from 1 Apr 2022 | Primary ([Gujarat CTD](https://commercialtax.gujarat.gov.in/vatwebsite/download/schedule/Rate_of_Profession_Tax.pdf)) |
| West Bengal, from 1 Oct 2026 | Up to ₹20,000 nil; ₹20,001–30,000 ₹100; ₹30,001–50,000 ₹140; ₹50,001–1,00,000 ₹170; above ₹1,00,000 ₹208 | Primary ([Notification 1407-F.T., 18 Aug 2026](https://comtax.wb.gov.in/pdf/SAR-470_Finance%20Dept(Rev)_1407-FT.pdf)). Others cite 1607-F.T. of 16 Sep 2026 ([Kolkata Customs](https://kolkatacustoms.gov.in/storage/uploads/custom_notice_order/20261014141858.pdf)); the slabs are the same |
| West Bengal, before Oct 2026 | Up to ₹10,000 nil; ₹10,001–15,000 ₹110; ₹15,001–25,000 ₹130; ₹25,001–40,000 ₹150; above ₹40,000 ₹200 | Secondary ([WBHM News](https://www.wbhmnews.com/2026/11/professional-tax.html)) |
| Greater Chennai (half-yearly income), from II/2024-25 | Up to ₹21,000 nil; ₹21,001–30,000 ₹180; ₹30,001–45,000 ₹425; ₹45,001–60,000 ₹930; ₹60,001–75,000 ₹1,025; above ₹75,000 ₹1,250 | Primary ([GCC press release, 4 Aug 2026](https://chennaicorporation.gov.in/gcc/pdf/PT_Press_Release.pdf)) |
| No PT | Delhi, Haryana, UP, Rajasthan, Uttarakhand, HP, J&K, Arunachal; Odisha since 1 Apr 2026 (repeal ordinance); also Chhattisgarh. Punjab charges a ₹200-a-month development tax | Secondary ([TaxAJ](https://www.taxaj.com/professional-tax-state-finder)) |

**28. Two-month full withdrawal after job loss**

- The CBT approved it at its 240th meeting on 19 Nov 2026 ([Legal 500](https://www.legal500.com/intelligence/india/employment-and-hr/epfos-240th-board-meeting-what-the-new-pf-withdrawal-rules-mean-for-employers-and-exempted-pf-trusts)).
- It was reported as "awaiting notification" ([RightHorizons](https://www.righthorizons.com/blogs/epfo-new-rules-2026/)).
- EPF Scheme 2026 para 49(2) still requires 12 months without employment ([TaxGuru](https://taxguru.in/corporate-law/employees-provident-funds-scheme-2026.html)).
- I found no amending notification as of 17 Dec 2026.

**29. Other open items**

- **Employer NPS contribution:**
  - s.124(1): 14% of salary for government employers, 10% for others.
  - s.124(2): 14% for everyone in the new regime.
  - Allowed in the new regime under s.202(2)(a)(xii).
  - s.17(1)(h): combined employer contributions to PF, NPS and superannuation above ₹7,50,000 are a taxable perquisite.
- **Health insurance (the old 80D, now s.126):**
  - ₹25,000 for self and family, plus ₹25,000 for parents;
  - ₹50,000 for a senior citizen;
  - a ₹5,000 sub-limit for preventive check-ups;
  - medical expenses up to ₹50,000 for an uninsured senior.
- **Rounding:** s.516 rounds to the nearest ₹10; a last digit of 5 or more goes up.
- Source for the three items above: [ITA 2025](https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf).
- **HRA:** Rule 279 exempts the lowest of:
  - the HRA received;
  - rent minus 10% of salary;
  - 50% of salary in Mumbai, Kolkata, Delhi, Chennai, Hyderabad, Pune, Ahmedabad and Bengaluru, and 40% elsewhere.
  - Here "salary" is basic pay plus DA where the terms include it.
  - Source: [Rule 279](https://wm.incometaxindia.gov.in/w/rule-279-1).
  - The new regime denies the HRA exemption via s.202(2)(a)(i) (Schedule III Sl. No. 11).

**30. Filing the return (added 18 Dec 2026)**

- **Who must file:** s.263(1). A return is compulsory when total income exceeds the maximum amount not chargeable to tax: **₹4,00,000 in the new regime**, ₹2,50,000 in the old regime for a resident under 60. The test is on income, not on tax payable, so **someone with ₹6 lakh of income must file even though the s.156 rebate brings their tax to nil**. Other conditions (large deposits, foreign travel, high electricity bills) can also make filing compulsory; point the user to the e-filing portal for those rather than stating thresholds.
- **Due date for salaried people:** for individuals not liable to audit (salary-only filers), **31 July** after the end of the tax year, so **31 July 2027 for Tax Year 2026-27**. (The 31 August date applies to non-audit *business* cases, not salaried people.)
- **Belated return:** s.263(4), within 9 months from the end of the tax year (31 December 2027 for TY 2026-27) or before assessment, whichever is earlier.
- **Revised return:** s.263(5), within 12 months from the end of the tax year (31 March 2028 for TY 2026-27) or before assessment, whichever is earlier.
- Late filing attracts a fee under s.428; don't state the amount.
- Sources: [e-filing FAQ on the Income-tax Act 2025](https://www.incometax.gov.in/iec/foportal/help/all-topics/e-filing-services/%20income%20tax%20returns-faq) (s.263, belated and revised limits); the 31 July date for individuals filing ITR-1/ITR-2 and the ₹4,00,000 new-regime threshold are from secondary summaries of s.263 ([Business Standard](https://www.business-standard.com/finance/personal-finance/i-t-bill-2025-deductions-under-80c-moves-to-section-123-see-changes-125021700699_1.html), [eztax](https://eztax.in/income-tax-act-2025/section-263)).

**31. Standard deduction vs exemptions vs deductions (concept)**

- **Standard deduction** (s.202(1) new, old-regime equivalent): a flat amount off salary income with no proof needed, **once a year** however many employers: ₹75,000 in the new regime, ₹50,000 in the old.
- **Exemptions** reduce the salary itself before it is counted, e.g. HRA (Rule 279) and leave travel. HRA is **old regime only**.
- **Deductions** come off gross total income after all heads are added: the investment deduction **s.123 (earlier 80C), up to ₹1,50,000, old regime only** (Schedule XV: PF, PPF, life insurance, ELSS and similar); health insurance s.126 (earlier 80D), old regime only. The **employer's NPS contribution** (s.124) is the main deduction still allowed in the new regime.
- Source: [ITA 2025 as amended](https://www.incometaxindia.gov.in/documents/d/guest/income_tax_act_2025_as_amended_by_fa_act_2026-pdf); s.123 limit and old-regime-only status also in [Business Standard](https://www.business-standard.com/finance/personal-finance/i-t-bill-2025-deductions-under-80c-moves-to-section-123-see-changes-125021700699_1.html).

**32. Scope of the two-working-day rule**

- Code on Wages s.17(2) (two working days after resignation, removal, dismissal or retrenchment) covers **final wages only**. Gratuity has its own 30-day deadline (item 10); a PF withdrawal or transfer follows EPFO processing, not the wage rule. Never apply the two-day rule to PF, gratuity or a refund.

## What remains unverified

- **Maharashtra PT** and the **pre-October West Bengal** slabs: secondary sources only.
- **Odisha repeal:** the ordinance itself not seen.
- **Gratuity:** the late-payment interest rate, and whether a fixed-term employee who resigns before the term ends must meet the 5-year rule.
- **Leave encashment on resignation:** whether the exemption applies.
- **EPF transfer:** the EPFO circular that makes it automatic.
- **EPF FAQs:** the circular number for the wage-ceiling FAQs.
- **Regime choice:** how an employee tells the employer their regime for TDS under the 2026 Rules.


---

# Appendix: house conventions used in the answers

These are deliberate modelling choices, not legal rules. An answer may state them as assumptions; they are not errors.

**Scope**
- Tax Year 2026-27 (1 Apr 2026 – 31 Mar 2027); a resident individual under 60.
- Central rules; states differ only where noted (PT).

**Old names, used only alongside the new ones**
- s.156 (earlier 87A); Form 130 (earlier Form 16); Form 122 (earlier 12B); Form 124 (earlier 12BB); Form 39 (earlier 10E); s.123 (earlier 80C).
- Never state the old rule as current: not the ₹7 lakh rebate, not the 3/7 lakh slabs, not 10(10AA) or 192A as the governing section, not the Payment of Gratuity Act as in force.

**TDS (s.392)**
- The employer spreads the year's projected tax over the remaining months (the average method). It can raise or cut later deductions to fix an earlier excess or shortfall (s.392(5)(c)).
- A mid-year leaver's old employer often projects a full year and over-deducts.

**Rounding**
- Intermediate amounts go to the nearest rupee.
- The final amount payable at filing, or refunded, goes to the nearest ₹10 (s.516).

**Leave encashment**
- Per day = basic (or gross, per company policy) ÷ 30. Policy may use 26.
- When the policy isn't given, show both bases.

**Notice shortfall**
- The claim is gross (or basic, per the contract) ÷ 30 × shortfall days.
- It is a contract claim, not a wage deduction (Code on Wages s.18).

**Retrenchment compensation**
- Shown on both the ÷26 and ÷30 divisors; standing orders decide.
- Average pay is used for both compensation and notice.

**Gratuity**
- Gratuity wages = basic + DA, plus the Labour Code add-back when allowances are more than half of total pay.
- Last drawn wages × 15/26 × counted years.

**EPF**
- Employee share = 12% of the PF wage. PF wage = the lower of basic and the ceiling (₹15,000 to 16 Sep 2026, ₹25,000 from 17 Sep).
- September is split 16/30 + 14/30. Higher contributions on full basic are by option.

**PT**
- Monthly state tables, with West Bengal's revised slabs from 1 Oct 2026. Tamil Nadu (Greater Chennai) is half-yearly.

**Must stay a flag or condition, never a flat statement**
- Leave-encashment exemption on resignation.
- Interest rate on late gratuity.
- A fixed-term employee resigning before the term ends.
- Gratuity set-off under the Code (no ruling yet).
- Netting a notice claim against leave encashment.
- Automatic EPF transfer (practice, not circular).
- Maharashtra and pre-October West Bengal PT slabs (secondary sources).
- Whether a person is a "worker" under the IR Code (managers, and supervisors over ₹18,000, aren't).


---

# Also verified (17 Dec 2026, primary texts): keep these, they are correct

- **Code on Wages s.17(2):** wages are paid within **two working days** of removal, dismissal, retrenchment **or resignation**. This applies to "wages" as defined in s.2(y), not to every item in an F&F statement.
- **Code on Wages s.18(3):** total deductions in a wage period can't exceed 50% of wages. **s.18(4):** any excess is recovered "in such manner as may be prescribed".
- **Income-tax Act 2025 s.392(4)(a):** Form 122 declaration of salary from other employers. **s.392(5)(c):** the employer may increase or reduce later deductions to adjust an earlier excess or shortfall within the year.
- **s.123:** the deduction that replaces s.80C (₹1.5 lakh limit) from TY 2026-27.
- **s.15:** salary is chargeable to tax. **s.16:** the meaning of salary, which includes bonus. **s.17:** perquisites.
- **EPS 1995 (paras 12 and 14):** a monthly pension needs 10 years' eligible service. With less than 10 years, the member takes a withdrawal benefit or a scheme certificate.
- **Statutory bonus deadline:** within 8 months of the accounting year's end (Code on Wages s.39(1)). For a year ending 31 March 2027, that is 30 November 2027.

- **EPS and the new ceiling:** existing EPF members earning ₹15,000–25,000 who weren't in EPS join EPS from 17 Sep 2026 (EPFO FAQs on the ceiling revision). Don't say the EPS ceiling stayed unchanged.
