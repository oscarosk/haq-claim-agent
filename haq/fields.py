"""Typed fields from the discharge summary, read a second time by a small extraction model.

Code already reads the discharge date and the diagnosis with regular expressions. GLiNER2 on SIE reads the
same summary independently, and Haq compares the two readings. When they agree, the fact is used. When
they disagree, Haq asks instead of picking one: a wrong discharge date moves the filing deadline, and a
wrong diagnosis decides whether a sub-limit applies.
"""
from __future__ import annotations

import re
from datetime import date, datetime

from sie_sdk.types import Item

from haq import sie

NER = "fastino/gliner2-base-v1"
LABELS = ["date of admission", "date of discharge", "diagnosis", "procedure", "implant"]
_DATE = re.compile(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})")


def _date(s: str | None) -> date | None:
    m = _DATE.search(s or "")
    if not m:
        return None
    try:
        return datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).date()
    except ValueError:
        return None


def read(text: str, case_id: str = "summary") -> dict:
    """The model's best span for each label: {label: {"text", "score"}}. The first span wins for dates,
    because a summary mentions the admission date first and the operation date later."""
    if not text.strip():
        return {}
    r = sie.call("extract", NER, Item(id=f"ner/{case_id}", text=text[:4000]), labels=LABELS)
    out: dict[str, dict] = {}
    for e in r.get("entities") or []:
        lab, sc = e.get("label"), float(e.get("score") or 0)
        if lab not in out or (not lab.startswith("date") and sc > out[lab]["score"]):
            out[lab] = {"text": e.get("text", ""), "score": round(sc, 3)}
    return out


def discharge_date(model: dict) -> date | None:
    return _date((model.get("date of discharge") or {}).get("text"))


def stay_nights(model: dict) -> int | None:
    a, d = _date((model.get("date of admission") or {}).get("text")), discharge_date(model)
    return (d - a).days if a and d and d >= a else None


def mentions(model: dict, pattern: str) -> bool:
    return any(re.search(pattern, (model.get(k) or {}).get("text", ""), re.I) for k in ("diagnosis", "procedure", "implant"))


def check(field: str, by_code, by_model) -> dict:
    """One row of the two-reader comparison. A field only one reader found counts as unconfirmed, not as a disagreement."""
    show = lambda v: v.isoformat() if isinstance(v, date) else v
    agree = None if by_code is None or by_model is None else by_code == by_model
    return {"field": field, "code": show(by_code), "model": show(by_model), "model_name": NER, "agree": agree}
