# Blind held-out claim cases (Arogya Sanjeevani, UIN GODHLIP24179V022324)

These cases were written using only the policy wording and the IRDAI non-payable items list. All people, hospitals and insurers are fictional.

## Rules used from the wording
- **Room limit**, Section C.I.1(i) and the Table of Benefits: 2% of sum insured per day, capped at Rs 5,000.
- **Proportionate deduction**, Note 2: when the room rate is over the limit, all other hospital expenses are cut by the ratio of the room limit to the actual rate. Three heads are exempt: (a) pharmacy and consumables, (b) implants and medical devices, (c) diagnostics.
- **No differential billing**, Note 3: if the hospital does not charge differently by room category, no proportionate cut applies to other heads. The room itself is still capped.
- **Co-payment**, claims clause c: 5% of the admissible amount.
- **Non-payable items**: Annexure A Lists I-IV, plus List V in the wording.

## Rounding
- **Line amounts:** each proportionate line is rounded half-up to the nearest rupee.
- **Co-payment:** 5% of the total is rounded half-up.
- **`recoverable`:** equals `short_paid` minus a rounded 5% of `short_paid`.
- **Overpaid lines:** not offset against short-paid lines.

## The cases

| id | Sum insured | What it tests | Wrong lines (short) | Recoverable (Rs) |
|---|---|---|---|---|
| b01_anita | 3,00,000 | Room Rs 6,500 is over the Rs 5,000 limit, so the 10/13 proportionate cut applies. The insurer also wrongly cut the exempt diagnostics, pharmacy and consumables. | d 1,800; ph 2,100; c 1,200 | **4,845** |
| b02_ramesh | 5,00,000 | Room Rs 4,500 is within the limit. The insurer used a made-up "1% of SI = Rs 3,000" limit and cut room, professional and OT by 2/3. The admission kit and toiletries were rightly disallowed. | r 6,000; p 8,000; ot 5,000 | **18,050** |
| b03_kamala | 1,00,000 | General ward Rs 1,800 against a Rs 2,000 limit. Attendant food and registration/file charges were rightly disallowed. The insurer was completely right. | none | **0** |
| b04_suresh | 2,00,000 | The hospital does not follow differential billing (Note 3). The room is rightly capped at Rs 4,000/day, but the insurer still applied the 0.8 cut to professional and OT. | p 4,000; ot 2,400 | **6,080** |
| b05_farida | 10,00,000 | At high sum insured the Rs 5,000 cap applies, not 2% (Rs 20,000). The 0.625 cut was right on professional and OT but wrongly applied to the exempt implant (plate). | im 13,500 | **12,825** |
| b06_gopal | 2,50,000 | 5/6 cut, wrongly applied to exempt diagnostics. The insurer also overpaid Rs 600 on attendant diet (List I item 9). That overpayment is not offset; net of it the family is only Rs 950 under the correct payout. | d 1,600 | **1,520** |
| b07_joseph | 2,00,000 | Room Rs 5,000 against a Rs 4,000 limit, so a 0.8 cut applies. The insurer applied it correctly: room, professional and OT cut, exempt heads paid in full, non-medical items disallowed. A large but correct cut, so nothing to claim. | none | **0** |
| b08_meera | 1,00,000 | A general ward (Rs 2,500) can still exceed the Rs 2,000 limit. The insurer capped the room and then applied the 0.8 ratio to the capped room again (double cut). | r 2,000 | **1,900** |
| b09_harish | 5,00,000 | Room within the limit. The insurer disallowed the whole consumables line, citing List III; that is wrong. Toiletries and attendant food were rightly disallowed. | c 6,800 | **6,460** |
| b10_vikram | 7,50,000 | Rs 5,000 cap; the 5/6 cut was right. The insurer paid room for only 3 of 4 billed days, saying the "day of discharge is not payable"; the wording has no such rule. | r 5,000 | **4,750** |

Each `case.json` holds `expected.short_paid`, `expected.policy_payable`, `expected.wrong_lines`, `expected.correct_lines` and a step-by-step `expected.working` that quotes the clauses used.
