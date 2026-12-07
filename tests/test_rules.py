import pytest
"""Rule engine tests. The worked numbers are written out so a reviewer can check them by hand."""

from haq.rules import BillLine, Head, Policy, Verdict, audit_deductions, expected_settlement


def kavita_bill():
    # Demo case 1: ₹2 lakh Arogya Sanjeevani, 5 days in a ₹6,000/day room (limit ₹4,000/day).
    return [
        BillLine("r", "Room rent single AC", Head.ROOM, 30000, days=5),
        BillLine("p", "Surgeon and consultant fees", Head.PROFESSIONAL, 40000),
        BillLine("o", "OT charges", Head.OT, 20000),
        BillLine("d", "Lab and imaging", Head.DIAGNOSTICS, 18000),
        BillLine("m", "Medicines", Head.PHARMACY, 25000),
        BillLine("c", "Consumables", Head.CONSUMABLES, 10000),
        BillLine("i", "Implant", Head.IMPLANTS, 12600),
        BillLine("f", "Attendant food 3 days", Head.NON_MEDICAL, 2400, irdai_item="FOOD CHARGES (OTHER THAN PATIENT'S DIET)"),
    ]


def test_arogya_limits():
    p = Policy.arogya_sanjeevani(200000)
    assert p.room_limit_per_day == 4000      # 2% of 2,00,000
    assert p.icu_limit_per_day == 10000      # 5% would be 10,000; cap is 10,000
    assert Policy.arogya_sanjeevani(500000).room_limit_per_day == 5000  # 2% = 10,000, capped at 5,000


def test_proportionate_deduction_spares_excluded_heads():
    s = expected_settlement(kavita_bill(), Policy.arogya_sanjeevani(200000))
    by = {r.line_id: r for r in s.lines}
    assert abs(s.ratio - 4000 / 6000) < 1e-9
    assert by["r"].payable == 20000                      # 4,000 × 5 days
    assert by["p"].payable == round(40000 * 4000 / 6000)  # 26,667: proportionate
    assert by["o"].payable == round(20000 * 4000 / 6000)  # 13,333: proportionate
    for k in ("d", "m", "c", "i"):                       # diagnostics, pharmacy, consumables, implants untouched
        assert by[k].payable == by[k].billed
    assert by["f"].payable == 0                          # IRDAI non-payable
    assert s.total_billed == 158000
    assert s.total_payable == 20000 + 26667 + 13333 + 18000 + 25000 + 10000 + 12600  # 125,600


def test_insurer_applying_ratio_to_medicines_is_flagged():
    # The insurer applied the ratio to everything, medicines and diagnostics included.
    bill = kavita_bill()
    ratio = 4000 / 6000
    insurer = {l.id: (0 if l.head == Head.NON_MEDICAL else round(l.amount * ratio)) for l in bill}
    insurer["r"] = 20000
    a = audit_deductions(bill, Policy.arogya_sanjeevani(200000), insurer)
    by = {l.line_id: l for l in a.lines}
    assert by["m"].verdict == Verdict.WRONG and by["m"].at_stake == 25000 - round(25000 * ratio)
    assert by["d"].verdict == Verdict.WRONG
    assert by["p"].verdict == Verdict.CORRECT
    assert by["f"].verdict == Verdict.CORRECT          # attendant food is rightly not paid
    assert a.recoverable == sum(l.at_stake for l in a.lines) > 0


def test_no_proportionate_without_differential_billing():
    p = Policy.arogya_sanjeevani(200000)
    p.hospital_has_differential_billing = False
    s = expected_settlement(kavita_bill(), p)
    assert s.ratio is None
    assert {r.line_id: r.payable for r in s.lines}["p"] == 40000


def test_missing_insurer_line_is_unverifiable_not_guessed():
    bill = kavita_bill()
    insurer = {l.id: l.amount for l in bill}
    insurer.pop("m")
    a = audit_deductions(bill, Policy.arogya_sanjeevani(200000), insurer)
    assert {l.line_id: l.verdict for l in a.lines}["m"] == Verdict.UNVERIFIABLE
    assert a.questions


def test_copay_comes_off_the_recoverable_amount():
    from haq.rules import BillLine, Head, Policy, audit_deductions
    p = Policy.arogya_sanjeevani(500000)
    p.copay_pct = 5
    bill = [BillLine("r", "Room", Head.ROOM, 18000, days=4), BillLine("p", "Fees", Head.PROFESSIONAL, 30000)]
    a = audit_deductions(bill, p, {"r": 16000, "p": 26667})
    assert a.short_paid == 5333
    assert a.recoverable == 5066          # 5,333 x 0.95
    assert a.settlement.total_payable == 45600


def test_copay_clause_is_read_from_the_wording():
    from pathlib import Path
    import pytest
    from haq.policy_text import read_policy, verify_quote
    w = Path(__file__).resolve().parents[1] / "data" / "reference" / "policy_wordings" / "digit_arogya_sanjeevani_GODHLIP24179V022324.txt"
    if not w.exists():
        pytest.skip("policy wording not downloaded")
    f = read_policy(w.read_text())
    assert f.copay_pct == 5.0 and verify_quote(f.copay_quote, w.read_text())


def test_pipe_tables_without_outer_pipes():
    from haq.tables import pipe_tables
    md = "Item | Qty | Rate | Amount\n------- | ----- | ----- | -----\nInj X 1 g | 10 | 185 | 1,850\nTotal | | | 1,850\n"
    t = pipe_tables(md)[0]
    assert t[0] == ["Item", "Qty", "Rate", "Amount"] and t[1][3] == "1,850"


@pytest.mark.parametrize("md,want", [("| **Total** | | | **11,000** |", 11000), ("Total | | | 18,300", 18300),
                                      ("<tr><td></td><td>Total</td><td>1,58,000</td></tr>", 158000), ("Total 1,58,000", 158000)])
def test_bill_total(md, want):
    from haq.pipeline import bill_total
    assert bill_total(md) == want


@pytest.mark.parametrize("line", ["Investigations (CBC, RFT, ECG, USG inguinal)", "Lab tests", "X-rays (2 views)", "Diagnostics"])
def test_plural_diagnostic_lines_are_diagnostics(line):
    # found by the blind held-out set: "Investigations" did not match "investigation\b" and went to the IRDAI matcher
    from haq.heads import KEYWORDS
    from haq.rules import Head
    assert next(h for h, pat in KEYWORDS if pat.search(line)) == Head.DIAGNOSTICS
