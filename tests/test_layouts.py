"""Bills and settlement letters laid out the way real hospitals and TPAs lay them out, not only like our samples."""
from haq.pipeline import parse_bill, parse_pharmacy, parse_settlement

BILL = """
| S.No | Service Description | Qty | Rate | Net Amount |
|---|---|---|---|---|
| 1 | Room Rent - Twin sharing (4 days) | 4 | 4,500 | 18,000 |
| 2 | Surgeon Charges | 1 | 35,000 | 35,000 |
| 3 | Pharmacy | 1 | 9,400 | 9,400 |
| | Total | | | 62,400 |
"""

TPA = """
| Bill Head | Bill Amount | Deduction Amount | Reason |
|---|---|---|---|
| Room Rent | 18,000 | 2,000 | Room eligibility Rs 4,000 per day |
| Surgeon Charges | 35,000 | 3,889 | Proportionate deduction |
| Pharmacy | 9,400 | - | |
| Total | 62,400 | 5,889 | |
"""

TPA_PAYABLE = """
| Particulars | Claimed Amount | Payable Amount | Remarks |
|---|---|---|---|
| Room Rent | 18,000 | 16,000 | as per eligibility |
| Pharmacy | 9,400 | 9,400 | |
"""

PHARM = """
| Medicine Name | Quantity | MRP | Amount |
|---|---|---|---|
| Inj Ceftriaxone 1g | 6 | 62.50 | 375.00 |
| Tab Pan 40 | 10 | 12.00 | 120.00 |
"""


def test_bill_with_description_and_net_amount():
    rows = parse_bill(BILL)
    assert [r["amount"] for r in rows] == [18000, 35000, 9400] and rows[0]["days"] == 4


def test_tpa_letter_with_deductions_only():
    rows = parse_settlement(TPA)
    assert [(r["claimed"], r["approved"]) for r in rows] == [(18000, 16000), (35000, 31111), (9400, 9400)]


def test_tpa_letter_with_payable_column():
    assert [(r["claimed"], r["approved"]) for r in parse_settlement(TPA_PAYABLE)] == [(18000, 16000), (9400, 9400)]


def test_pharmacy_with_mrp_and_quantity():
    assert [(r["qty"], r["rate"], r["amount"]) for r in parse_pharmacy(PHARM)] == [(6, 62.5, 375.0), (10, 12.0, 120.0)]


def test_sum_insured_in_other_wordings():
    from haq.pipeline import sum_insured
    assert sum_insured("Sum Insured: Rs 2,00,000") == 200000
    assert sum_insured("| S.I. (Rs.) | 3,00,000 |") == 300000
    assert sum_insured("Balance Sum Insured: Rs 40,000\nSum Insured: Rs 5,00,000") == 500000
    assert sum_insured("Balance Sum Insured: Rs 40,000") is None
    assert sum_insured("Claim amount Rs 62,000") is None
