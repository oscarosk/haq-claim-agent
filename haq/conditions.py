"""Items the policy wording's own non-payable list makes payable under a condition.

The IRDAI list says "GLOVES"; the wording's Annexure says "GLOVES (Sterilized Gloves Payable / Unsterilized Gloves not
payable)". Haq reads those conditions from the wording, checks the ones it can from the bill and the discharge summary,
and quotes the condition as the reason. A condition it cannot check leaves the item non-payable, as before.
"""
from __future__ import annotations

import re

ITEM = re.compile(r"^\s*\d{1,3}\.?\s+([A-Z][A-Z0-9 /&,\-\[\]]+?)\s*\((.+)$")


def read(wording: str) -> dict[str, str]:
    """ITEM -> the condition in brackets after it, for items whose condition mentions 'Payable'."""
    out, lines = {}, wording.splitlines()
    for i, l in enumerate(lines):
        m = ITEM.match(l)
        if not m:
            continue
        text, j = m.group(2), i
        while ")" not in text and j + 1 < len(lines) and j - i < 4:   # the condition can run over a few lines
            j += 1
            text += " " + lines[j].strip()
        cond = re.sub(r"\s+", " ", text.split(")")[0]).strip()
        if re.search(r"\bpayable\b", cond, re.I) and not re.match(r"^\s*not payable", cond, re.I):
            out[m.group(1).strip().upper()] = cond
    return out


def _qty(desc: str) -> int | None:
    m = re.search(r"\(?\b(\d{1,3})\s*(?:nos?\.?|pcs|pieces|units|pairs|sets)\b", desc, re.I) or re.search(r"\bx\s*(\d{1,3})\b", desc, re.I)
    return int(m.group(1)) if m else None


def payable(item: str, desc: str, stay_days: int | None, summary: str) -> bool | None:
    """True if the wording's condition is met, False if it is not, None if Haq cannot tell."""
    item = item.upper()
    if item == "GLOVES":
        if re.search(r"un-?steril|non-?steril|examination", desc, re.I):
            return False
        return True if re.search(r"steril", desc, re.I) else None
    if item == "ECG ELECTRODES":
        q = _qty(desc)
        return None if q is None else q <= 5
    if item == "URINE BAG":
        q = _qty(desc)
        return None if q is None or not stay_days else q <= stay_days
    if item == "LUMBO SACRAL BELT":
        lumbar = re.search(r"lumbar|lumbo|\bL[1-5]\s*-?\s*(?:L|S)?[1-5]\b|LS spine", summary, re.I)
        surgery = re.search(r"ectomy|fusion|fixation|decompression|discectomy|surgery|operated", summary, re.I)
        return bool(lumbar and surgery)
    return None
