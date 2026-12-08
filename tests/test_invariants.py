"""Random claims (fixed seed) against properties the money rules must always keep.

No model is involved: this is the arithmetic in haq/rules.py, which decides every rupee. Each property is something
a family or an insurer could rely on, whatever the bill looks like.
"""
import random

from haq.rules import BillLine, Head, Policy, Verdict, audit_deductions

N = 2000
HEADS = [Head.PROFESSIONAL, Head.OT, Head.NURSING, Head.DIAGNOSTICS, Head.PHARMACY, Head.CONSUMABLES,
         Head.IMPLANTS, Head.NON_MEDICAL, Head.OTHER]


def claim(rng: random.Random):
    si = rng.choice([100000, 200000, 250000, 300000, 500000, 1000000])
    pol = Policy.arogya_sanjeevani(si)
    pol = Policy(**{**pol.__dict__, "copay_pct": rng.choice([0, 5, 10]),
                    "hospital_has_differential_billing": rng.random() < 0.8})
    days = rng.randint(1, 10)
    bill = [BillLine("R", "Room rent", Head.ROOM, rng.choice([1500, 2500, 4000, 5000, 6000, 8000, 12000]) * days, days=days)]
    if rng.random() < 0.3:
        d = rng.randint(1, 4)
        bill.append(BillLine("I", "ICU", Head.ICU, rng.choice([6000, 9000, 12000, 15000]) * d, days=d))
    for k in range(rng.randint(1, 8)):
        bill.append(BillLine(f"L{k}", f"line {k}", rng.choice(HEADS), rng.randint(1, 600) * 100 + rng.choice([0, 50])))
    # The insurer pays anything from nothing to more than billed, on each line; sometimes a line is not shown.
    paid = {l.id: (None if rng.random() < 0.05 else int(l.amount * rng.choice([0, 0.5, 0.625, 0.8, 1, 1, 1.1]))) for l in bill}
    return pol, bill, paid


def test_invariants_hold_on_random_claims():
    rng = random.Random(20261209)
    for _ in range(N):
        pol, bill, paid = claim(rng)
        a = audit_deductions(bill, pol, paid)
        by = {l.line_id: l for l in a.lines}

        # 1. Never negative, and never more than the short payment before co-pay.
        assert 0 <= a.recoverable <= a.short_paid
        # 2. Only lines the insurer underpaid carry money, and exactly the gap.
        for l in a.lines:
            p = paid[l.line_id]
            if l.verdict == Verdict.WRONG:
                assert l.at_stake == l.policy_payable - p > 1
            else:
                assert l.at_stake == 0
        assert a.short_paid == sum(l.at_stake for l in a.lines)
        # 3. The policy never pays more than was billed on a line.
        assert all(0 <= l.policy_payable <= l.billed for l in a.lines)
        # 4. A line not shown in the letter is never claimed; it becomes a question.
        for lid, p in paid.items():
            if p is None:
                assert by[lid].verdict == Verdict.UNVERIFIABLE and any(by[lid].description in q for q in a.questions)
        # 5. If the insurer pays exactly what the policy allows, nothing is due.
        exact = {l.line_id: (None if paid[l.line_id] is None else l.policy_payable) for l in a.lines}
        assert audit_deductions(bill, pol, exact).recoverable == 0
        # 6. Paying more on any line never increases what is due (and overpaying one line does not offset another).
        lid = rng.choice([l.id for l in bill])
        if paid[lid] is not None:
            more = dict(paid, **{lid: paid[lid] + rng.randint(1, 5000)})
            b = audit_deductions(bill, pol, more)
            assert b.recoverable <= a.recoverable
            others = sum(l.at_stake for l in b.lines if l.line_id != lid)
            assert others == sum(l.at_stake for l in a.lines if l.line_id != lid)
        # 7. The order of the bill lines does not matter.
        shuffled = bill[:]
        rng.shuffle(shuffled)
        assert audit_deductions(shuffled, pol, paid).recoverable == a.recoverable


def test_non_payable_items_are_never_claimed():
    rng = random.Random(7)
    for _ in range(500):
        pol, bill, paid = claim(rng)
        a = audit_deductions(bill, pol, paid)
        for line, l in zip(bill, a.lines):
            if line.head == Head.NON_MEDICAL:
                assert l.policy_payable == 0 and l.at_stake == 0
