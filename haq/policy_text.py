"""Read the rules out of the family's own policy wording, and quote them word for word.

The proportionate-deduction clause differs between Arogya Sanjeevani versions:
- 2020 wording (UIN ...V011920): "with the exception of cost of medicines"
- current wording (e.g. GODHLIP24179V022324): "with the exception of (a) cost of pharmacy and
  consumables, (b) cost of implants and medical devices, (c) cost of diagnostics"
So the excluded heads are taken from the policy text itself, never assumed.

Every quote we put in a letter must appear in the policy text (whitespace-normalised);
`verify_quote` enforces that.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from haq.rules import Head

_WS = re.compile(r"\s+")


def normalise(text: str) -> str:
    return _WS.sub(" ", text).strip()


def verify_quote(quote: str, policy_text: str) -> bool:
    return normalise(quote).lower() in normalise(policy_text).lower()


@dataclass
class PolicyFacts:
    uin: str | None
    room_pct: float | None
    room_max: int | None
    icu_pct: float | None
    icu_max: int | None
    proportionate_quote: str | None
    proportionate_excluded: tuple[Head, ...]
    room_quote: str | None
    notes: list[str]
    copay_pct: float = 0.0
    copay_quote: str | None = None
    cataract_pct: float | None = None       # sub-limit per eye: pct of sum insured, or cataract_max, whichever is lower
    cataract_max: int | None = None
    cataract_quote: str | None = None


_EXCLUSION_WORDS = [
    (Head.PHARMACY, re.compile(r"\b(medicines?|pharmacy|drugs)\b", re.I)),
    (Head.CONSUMABLES, re.compile(r"\bconsumables?\b", re.I)),
    (Head.IMPLANTS, re.compile(r"\bimplants?\b|\bmedical devices?\b", re.I)),
    (Head.DIAGNOSTICS, re.compile(r"\bdiagnostics?\b", re.I)),
]


def _money(s: str) -> int:
    return int(re.sub(r"[^\d]", "", s))


def read_policy(text: str) -> PolicyFacts:
    flat = normalise(text)
    notes: list[str] = []
    uin = next(iter(re.findall(r"\b[A-Z]{6,8}\d{5}V\d{6}\b", flat)), None)

    room = re.search(r"(Room Rent, Boarding, Nursing Expenses[^.]{0,160}?up to (\d+)% of (?:the )?sum insured subject to (?:a )?maximum of Rs\.? ?([\d,]+)[^.]{0,20}per day)", flat, re.I)
    icu = re.search(r"(Intensive Care Unit[^.]{0,120}?up to (\d+)% of (?:the )?sum insured subject to (?:a )?maximum of Rs\.? ?([\d,]+)[^.]{0,20}per day)", flat, re.I)
    prop = re.search(r"(In case (?:of )?admission to a room/ ?ICU/ ?ICCU at rates exceeding the aforesaid limits,.*?Room Rent ?/ ?ICU ?/ ?ICCU charges\.)", flat, re.I)

    excluded: tuple[Head, ...] = ()
    if prop:
        m = re.search(r"with the exception of(.*?),? shall be effected", prop.group(1), re.I)
        if m:
            part = m.group(1)
            excluded = tuple(h for h, pat in _EXCLUSION_WORDS if pat.search(part))
        else:
            notes.append("Proportionate clause found, but no 'with the exception of' list")
    else:
        notes.append("No proportionate-deduction clause found in this policy text")

    copay = re.search(r"(Each and every claim under the Policy shall be subject to a Co-?payment of (\d+(?:\.\d+)?)%.*?deduction of the co-?payment\.)", flat, re.I) \
        or re.search(r"([^.]{0,120}subject to (?:a )?co-?payment of (\d+(?:\.\d+)?)%[^.]*\.)", flat, re.I)
    if not copay:
        notes.append("No co-payment clause found in this policy text")

    cat = re.search(r"(The Company shall indemnify medical expenses incurred for treatment of Cataract,? subject to a limit of\s*"
                    r"(\d+(?:\.\d+)?)% of Sum Insured or\s*Rs\.?\s?([\d,]+)/?-?,? whichever is lower,? per each eye in one policy year\.)", flat, re.I)
    return PolicyFacts(
        cataract_pct=float(cat.group(2)) if cat else None, cataract_max=_money(cat.group(3)) if cat else None,
        cataract_quote=cat.group(1) if cat else None,
        copay_pct=float(copay.group(2)) if copay else 0.0,
        copay_quote=copay.group(1).strip() if copay else None,
        uin=uin,
        room_pct=float(room.group(2)) if room else None,
        room_max=_money(room.group(3)) if room else None,
        icu_pct=float(icu.group(2)) if icu else None,
        icu_max=_money(icu.group(3)) if icu else None,
        proportionate_quote=prop.group(1) if prop else None,
        proportionate_excluded=excluded,
        room_quote=room.group(1) if room else None,
        notes=notes,
    )
