# Blind held-out cases b11-b20 (Arogya Sanjeevani, GODHLIP24179V022324)

Written from the policy wording (`ref/digit_arogya_sanjeevani_GODHLIP24179V022324.txt`) and `ref/irdai_items.json` only.
All people, hospitals and insurers are fictional. Schema follows `ref/example_case.json`.

## Rules used for `expected`

1. Room limit = min(2% of SI, Rs 5,000)/day (C.I.1(i)). ICU/ICCU limit = min(5% of SI, Rs 10,000)/day (C.I.1(ii)). Room/ICU lines are payable at min(actual rate, limit) x days.
2. If the room rate exceeds its limit and the hospital follows differential billing, the other heads (professional, OT) are paid at admissible rate / actual rate (C.I.1 Note 2). Pharmacy, consumables, implants/medical devices and diagnostics are exempt. A rate equal to the limit does not trigger the cut. With no differential billing, there is no proportionate cut (Note 3).
3. ICU charges within the ICU limit are payable in full even when the room was over its limit.
4. Items that Annexure-A lists as not payable are allowed 0. Items it lists as payable in the stated condition are payable.
5. Each proportionate line is rounded half-up to the rupee.
6. short_paid = sum over lines of max(0, policy_payable_line - insurer_paid_line). Overpaid lines are **not** offset.
7. recoverable = short_paid - round_half_up(5% of short_paid).
8. Co-pay exception (b15): when the insurer deducted more than the policy's flat 5% co-pay, recoverable additionally includes `copay_excess` = insurer co-pay - round_half_up(5% of the admissible amount).

## `expected` keys

- `short_paid`
- `policy_payable`: total after 5% co-pay, as in the example
- `policy_payable_lines`: per line id, before co-pay
- `wrong_lines`: dict of id to shortfall, as in the example
- `correct_lines`
- `recoverable`
- `working`
- `overpaid_lines` (b20 only)
- `copay_excess` (b15 only)

`check.py` recomputes all of these from the rules above and reports 0 mismatches. `build.py` generated the files.

| id | sum insured | what it tests | wrong lines (short) | recoverable |
|---|---|---|---|---|
| b11_meenakshi | 1,00,000 | Small SI, general ward Rs 1,800 within the Rs 2,000 limit. Registration/admission kit and attendant food correctly disallowed. Insurer fully right. | none | 0 |
| b12_harpreet | 5,00,000 | ICCU Rs 14,000 over the Rs 10,000 cap (capping correct), room within limit. Hospital has no differential billing, but the insurer applied 10/14 to the professional and cath lab lines (Note 3). | p 13,714; ot 10,857 | 23,342 |
| b13_lalitha | 2,00,000 | Room Rs 6,000 over the Rs 4,000 limit (ratio 2/3 on p/ot correct). SICU Rs 9,000 is within the ICU cap but was cut by the room ratio. | icu 6,000 | 5,700 |
| b14_rajesh | 10,00,000 | 2% = 20,000, capped at Rs 5,000. Ratio 0.625 correct on p/ot but wrongly applied to the knee implant and diagnostics. | d 3,562; im 44,250 | 45,421 |
| b15_farida | 3,00,000 | All lines correct. Insurer took a 10% "age above 60" co-pay; the policy has a flat 5%. | none (copay_excess 3,918) | 3,918 |
| b16_suresh | 4,00,000 | Room exactly at the Rs 5,000 limit (no cut). Sterile gloves, 5 ECG electrodes and 1 urine bag per day disallowed as "non-payable" though Annexure-A makes them payable. Registration and telephone/TV correctly disallowed. | c2 1,920; c3 225; c4 360 | 2,380 |
| b17_kavya | 3,00,000 | Room over (ratio 5/6). MRI/diagnostics wrongly scaled. LS belt after lumbar surgery wrongly disallowed. Walker, diapers, hot pack and toiletries correctly disallowed. | d 2,400; lsb 1,850 | 4,037 |
| b18_gopal | 2,50,000 | 2% = exactly Rs 5,000. Room over (ratio 0.8) on p/ot only. DJ stent, diagnostics and consumables paid in full; attendant/extra bed disallowed. Insurer fully right. | none | 0 |
| b19_anjali | 2,00,000 | Rounding: 17,187.5 and 2,252.5 truncated by the insurer (half-up gives +1 each). Consumables wrongly scaled by 0.625. 5% of short_paid = 182.5 rounds to 183. | p 1; p2 1; c 3,648 | 3,467 |
| b20_thomas | 5,00,000 | Insurer used 2% of SI = 10,000 and ignored the Rs 5,000 cap, overpaying r/p/ot by 38,000 (not offset). Polypropylene mesh implant disallowed as a "consumable". Laundry/kit correctly disallowed. | im 14,500 | 13,775 |
