"""Policy rules in plain Python: what should the insurer have paid, line by line, and why.

No model touches money. Models read the documents and match bill lines to bill heads
and to the IRDAI list; this module does every rupee of arithmetic, cites the clause
it used, and says where it cannot decide.

Main entry points
- expected_settlement(bill, policy) -> Settlement: what the policy says is payable
- audit_deductions(bill, policy, insurer) -> Audit: each insurer deduction marked
  correct, wrong, partly wrong, or unverifiable, with the amount at stake
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Head(str, Enum):
    """Bill heads the rules treat differently."""

    ROOM = "room"                    # room rent, boarding, nursing in the room charge
    ICU = "icu"
    NURSING = "nursing"
    PROFESSIONAL = "professional"    # surgeon, anaesthetist, consultant fees
    OT = "ot"                        # operation theatre / procedure charges
    DIAGNOSTICS = "diagnostics"      # lab, imaging
    PHARMACY = "pharmacy"            # medicines
    CONSUMABLES = "consumables"      # medical consumables used in treatment
    IMPLANTS = "implants"            # implants and medical devices
    NON_MEDICAL = "non_medical"      # IRDAI non-payable items (food for attendant, toiletries...)
    OTHER = "other"                  # anything else the hospital bills


def half_up(x: float) -> int:
    """Round half up, as claim computations do (Python's round() sends 2,252.5 to 2,252)."""
    return int(x + 0.5) if x >= 0 else -int(-x + 0.5)


@dataclass
class BillLine:
    id: str
    description: str
    head: Head
    amount: int                       # rupees, as billed
    days: int | None = None           # for room / ICU lines
    irdai_item: str | None = None     # matched IRDAI non-payable item, if any
    match_confidence: float | None = None
    note: str | None = None           # why the head was set, when it is not the plain reading (e.g. a wording condition)


@dataclass
class Policy:
    """The rules that apply to one claim. Values come from the policy wording or the award."""

    name: str
    sum_insured: int
    room_limit_per_day: int | None = None      # absolute ₹/day; None = no cap
    icu_limit_per_day: int | None = None
    proportionate: bool = True                 # apply proportionate deduction when room cap exceeded
    proportionate_excluded: tuple[Head, ...] = (Head.PHARMACY, Head.CONSUMABLES, Head.IMPLANTS, Head.DIAGNOSTICS)
    hospital_has_differential_billing: bool = True
    copay_pct: float = 0.0
    clause_refs: dict[str, str] = field(default_factory=dict)  # rule name -> clause text or number

    @staticmethod
    def arogya_sanjeevani(sum_insured: int) -> "Policy":
        """IRDAI's standard product: room 2% of SI (max ₹5,000/day), ICU 5% (max ₹10,000/day)."""
        return Policy(
            name="Arogya Sanjeevani",
            sum_insured=sum_insured,
            room_limit_per_day=min(sum_insured * 2 // 100, 5000),
            icu_limit_per_day=min(sum_insured * 5 // 100, 10000),
            clause_refs={
                "room_cap": "Room rent, boarding, nursing up to 2% of sum insured, max ₹5,000 per day",
                "icu_cap": "ICU/ICCU up to 5% of sum insured, max ₹10,000 per day",
                "proportionate": (
                    "If room/ICU rent exceeds the limit, other expenses are paid in the same proportion as the "
                    "admissible rate bears to the actual rate, except pharmacy and consumables, implants and "
                    "medical devices, and diagnostics"
                ),
                "non_medical": "IRDAI list of non-medical (non-payable) items",
            },
        )


@dataclass
class LineResult:
    line_id: str
    description: str
    head: Head
    billed: int
    payable: int
    reasons: list[str]
    clauses: list[str]

    @property
    def deducted(self) -> int:
        return self.billed - self.payable


@dataclass
class Settlement:
    lines: list[LineResult]
    ratio: float | None               # proportionate ratio applied, if any
    total_billed: int
    total_payable: int
    notes: list[str]


def _room_line(line: BillLine, limit: int | None, label: str, clause: str) -> tuple[int, float | None, list[str]]:
    """Payable room charge and the proportion actual:admissible, if the cap is exceeded."""
    if limit is None or not line.days:
        return line.amount, None, []
    rate = line.amount / line.days
    if rate <= limit:
        return line.amount, None, [f"{label} billed ₹{rate:,.0f}/day is within the policy limit of ₹{limit:,}/day", clause]
    payable = limit * line.days
    ratio = limit / rate
    reason = (
        f"{label} billed ₹{rate:,.0f}/day for {line.days} days; policy allows ₹{limit:,}/day, "
        f"so ₹{payable:,} is payable"
    )
    return payable, ratio, [reason, clause]


def expected_settlement(bill: list[BillLine], policy: Policy) -> Settlement:
    notes: list[str] = []
    results: dict[str, LineResult] = {}
    ratio: float | None = None

    # 1. Room and ICU caps, and the proportion they set.
    for line in bill:
        if line.head in (Head.ROOM, Head.ICU):
            limit = policy.room_limit_per_day if line.head == Head.ROOM else policy.icu_limit_per_day
            clause = policy.clause_refs.get("room_cap" if line.head == Head.ROOM else "icu_cap", "room/ICU cap")
            payable, r, why = _room_line(line, limit, "Room" if line.head == Head.ROOM else "ICU", clause)
            results[line.id] = LineResult(line.id, line.description, line.head, line.amount, payable,
                                          why[:1] or ["within the room/ICU limit"], why[1:])
            if r is not None and line.head == Head.ROOM:
                ratio = r if ratio is None else min(ratio, r)

    apply_ratio = (
        ratio is not None and policy.proportionate and policy.hospital_has_differential_billing
    )
    if ratio is not None and not policy.hospital_has_differential_billing:
        notes.append("Room cap exceeded, but the hospital does not bill by room category, so no proportionate deduction")

    # 2. Every other line.
    for line in bill:
        if line.id in results:
            continue
        reasons: list[str] = []
        clauses: list[str] = []
        payable = line.amount
        if line.head == Head.NON_MEDICAL:
            payable = 0
            reasons.append(f"Non-payable: matches IRDAI item '{line.irdai_item or line.description}'")
            clauses.append(policy.clause_refs.get("non_medical", "IRDAI non-medical items list"))
        elif apply_ratio and line.head not in policy.proportionate_excluded:
            payable = half_up(line.amount * ratio)
            reasons.append(f"Proportionate deduction at {ratio:.4f} because the room cap was exceeded")
            clauses.append(policy.clause_refs.get("proportionate", "proportionate deduction clause"))
        elif apply_ratio and line.head in policy.proportionate_excluded:
            reasons.append(f"Not reduced: {line.head.value} is excluded from proportionate deduction")
            clauses.append(policy.clause_refs.get("proportionate", "proportionate deduction clause"))
        else:
            reasons.append("Payable in full")
        if line.note:
            reasons.insert(0, line.note)
        results[line.id] = LineResult(line.id, line.description, line.head, line.amount, payable, reasons, clauses)

    ordered = [results[l.id] for l in bill]
    total_billed = sum(r.billed for r in ordered)
    total_payable = sum(r.payable for r in ordered)
    if policy.copay_pct:
        cut = half_up(total_payable * policy.copay_pct / 100)
        notes.append(f"Co-pay {policy.copay_pct}% deducted: ₹{cut:,}")
        total_payable -= cut
    if total_payable > policy.sum_insured:
        notes.append(f"Capped at sum insured ₹{policy.sum_insured:,}")
        total_payable = policy.sum_insured
    return Settlement(ordered, ratio if apply_ratio else None, total_billed, total_payable, notes)


class Verdict(str, Enum):
    CORRECT = "correct"               # insurer's deduction matches the policy
    WRONG = "wrong"                   # insurer deducted more than the policy allows
    OVERPAID = "overpaid"             # insurer paid more than the policy requires (we say so honestly)
    UNVERIFIABLE = "unverifiable"     # we cannot decide from the documents: ask


@dataclass
class LineAudit:
    line_id: str
    description: str
    billed: int
    insurer_paid: int | None
    policy_payable: int
    verdict: Verdict
    at_stake: int                     # rupees the family can ask back (0 unless WRONG)
    reasons: list[str]
    clauses: list[str]


@dataclass
class Audit:
    lines: list[LineAudit]
    settlement: Settlement
    insurer_total: int
    recoverable: int                  # what the family can ask back: short-paid lines, less the policy's co-pay
    questions: list[str]              # what we must ask before drafting anything
    short_paid: int = 0               # sum of at_stake on WRONG lines, before co-pay


def audit_deductions(
    bill: list[BillLine], policy: Policy, insurer_paid: dict[str, int | None], tolerance: int = 1
) -> Audit:
    """Compare the insurer's per-line payment with what the policy says is payable."""
    s = expected_settlement(bill, policy)
    out: list[LineAudit] = []
    questions: list[str] = []
    for r in s.lines:
        paid = insurer_paid.get(r.line_id)
        if paid is None:
            verdict, stake = Verdict.UNVERIFIABLE, 0
            questions.append(f"The settlement letter does not show what was paid for '{r.description}'")
        elif paid + tolerance < r.payable:
            verdict, stake = Verdict.WRONG, r.payable - paid
        elif paid > r.payable + tolerance:
            verdict, stake = Verdict.OVERPAID, 0
        else:
            verdict, stake = Verdict.CORRECT, 0
        out.append(LineAudit(r.line_id, r.description, r.billed, paid, r.payable, verdict, stake, r.reasons, r.clauses))
    insurer_total = sum(v for v in insurer_paid.values() if v is not None)
    short = sum(l.at_stake for l in out)
    # Line amounts in a settlement letter are admitted amounts; the co-pay comes off the total.
    recoverable = short - half_up(short * policy.copay_pct / 100)
    return Audit(out, s, insurer_total, recoverable, questions, short)
