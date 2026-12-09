# Other layouts: a TPA-style bill and letter

Real hospital bills and TPA letters rarely use the column names of our samples. This test rebuilds case 4 (synthetic) the way a TPA often lays it out, and runs it live on SIE.

| | Our samples | This test |
|---|---|---|
| Bill columns | Particulars · Amount | S.No · Service Description · Net Amount (Rs) |
| Letter columns | Head · Claimed · Approved | Bill Head · Bill Amount · Deduction Amount · Reason |
| Approved amount | a column | not shown: worked out as Bill Amount − Deduction Amount, "-" read as no deduction |
| Sum insured | "Sum Insured Rs 2,50,000" | "S.I. (Rs.) 2,50,000", next to "Balance S.I. 1,56,781", which is skipped |

**Result (9 Dec 2026, live):** bill read by GLM-OCR, rows add up to the Total; sum insured 2,50,000, room limit ₹5,000 a day; the same four lines found wrongly cut; **₹18,881 recoverable, the same as case 4**. 65 credits.

Before this change, both documents were rejected ("no bill table with Particulars / Amount columns"). When a letter shows no sum insured at all, Haq now asks for it instead of auditing against an unknown room limit. Column names are matched in [`haq/pipeline.py`](../../haq/pipeline.py) (`BILL_COLS`, `SETTLE_COLS`, `PHARM_COLS`); tests in [`tests/test_layouts.py`](../../tests/test_layouts.py).

Files: `hospital_bill_photo.jpg`, `settlement_letter.pdf` (synthetic test documents).
