"""Flag medicines billed above the NPPA ceiling price, in plain Python.

Under DPCO 2013, scheduled medicines must be sold within the ceiling price NPPA notifies
(plus GST). Our price file is NPPA's 2022 compendium; ceilings are revised every year,
so a line is flagged only when the billed rate exceeds the 2022 ceiling by more than
`allowance` (rules.yaml), and the result is a question for the hospital, not a claim
against the insurer. Lines we cannot pin to one NPPA entry are reported as "not checked".
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRICES = ROOT / "data" / "reference" / "nppa_ceiling_prices.json"

FORMS = {
    "injection": re.compile(r"\b(inj|injection|infusion|vial|amp)\b", re.I),
    "tablet": re.compile(r"\b(tab|tablet)s?\b", re.I),
    "capsule": re.compile(r"\b(cap|capsule)s?\b", re.I),
    "oral liquid": re.compile(r"\b(syrup|syp|suspension|oral liquid)\b", re.I),
}


@dataclass
class PriceCheck:
    description: str
    status: str                     # "over" | "within" | "not_scheduled" | "not_checked"
    medicine: str | None = None
    nppa_entry: str | None = None
    billed_rate: float | None = None
    ceiling_per_unit: float | None = None
    qty: float | None = None
    excess: float | None = None     # (billed - ceiling) * qty, only when status == "over"
    note: str = ""


@lru_cache(maxsize=1)
def _prices() -> list[dict]:
    return json.loads(PRICES.read_text())["prices"]


def _norm_strength(s: str) -> str:
    s = s.lower().replace(" ", "")
    return s.replace("gm", "g")


def _strengths(s: str) -> set[str]:
    """Strength tokens, e.g. {"40mg/0.4ml", "40mg"} for "40 mg/0.4ml"; pack volumes ("100 ml") excluded."""
    out = set()
    for m in re.findall(r"\d+(?:\.\d+)?\s*(?:mg|g|gm|mcg|iu|%)(?:/\s*\d*(?:\.\d+)?\s*ml)?", s, re.I):
        tok = _norm_strength(m)
        out.add(tok)
        out.add(tok.split("/")[0])
    return out


def _volume_ml(s: str) -> float | None:
    m = re.search(r"\(?\s*(\d+(?:\.\d+)?)\s*ml\s*\)?", s, re.I)
    return float(m.group(1)) if m else None


def _form(s: str) -> str | None:
    for name, pat in FORMS.items():
        if pat.search(s):
            return name
    return None


def check(description: str, qty: float, rate: float, allowance: float | None = None) -> PriceCheck:
    if allowance is None:
        from haq.config import rules
        allowance = rules()["nppa"]["allowance"]
    text = description.lower()
    names = sorted({p["medicine"] for p in _prices()}, key=len, reverse=True)
    med = next((n for n in names if re.search(rf"\b{re.escape(n.lower())}\b", text)), None)
    if med is None:
        return PriceCheck(description, "not_scheduled", note="Not in NPPA's list of scheduled medicines; no ceiling price applies")
    form = _form(description)
    rows = [p for p in _prices() if p["medicine"] == med]
    if form:
        rows = [p for p in rows if form.split()[0] in p["form_strength"].lower()] or rows
    want = _strengths(description)
    if want:
        rows = [p for p in rows if want & _strengths(p["form_strength"])] or []
    if not rows:
        return PriceCheck(description, "not_checked", med, note="Medicine is scheduled, but no NPPA entry has this form and strength")
    per_unit = []
    for p in rows:
        unit = p["unit"].lower()
        ml_unit = re.match(r"^(\d+(?:\.\d+)?)\s*ml", unit)
        if ml_unit and re.search(r"glass|non", unit):
            # a priced pack size (e.g. "100ml Glass"): only the same pack size counts
            vol = _volume_ml(description)
            if vol is None or abs(vol - float(ml_unit.group(1))) > 1e-6:
                continue
            per_unit.append((p["ceiling_price_inr"], p))
        elif ml_unit:
            # price is per X ml: scale by the billed unit's volume
            vol = _volume_ml(description)
            if vol is None:
                m = re.search(r"/\s*(\d+(?:\.\d+)?)\s*ml", p["form_strength"], re.I)
                vol = float(m.group(1)) if m else None
            if vol is None:
                continue
            per_unit.append((p["ceiling_price_inr"] * vol / float(ml_unit.group(1)), p))
        else:
            per_unit.append((p["ceiling_price_inr"], p))
    if not per_unit:
        return PriceCheck(description, "not_checked", med, note="Could not work out the ceiling for the billed pack size")
    # Most generous to the hospital: the highest ceiling among the matching entries.
    ceiling, entry = max(per_unit, key=lambda t: t[0])
    label = f"{entry['medicine']} {entry['form_strength']} ({entry['unit']}): ₹{entry['ceiling_price_inr']} [{entry['so_number']} {entry['notified']}]"
    if rate > ceiling * allowance:
        return PriceCheck(description, "over", med, label, rate, round(ceiling, 2), qty, round((rate - ceiling) * qty, 2),
                          note=f"Billed ₹{rate:g} per unit against a 2022 ceiling of ₹{ceiling:.2f} "
                               f"({rate / ceiling:.1f}×), above the {allowance:.0%} allowance for yearly revisions")
    return PriceCheck(description, "within", med, label, rate, round(ceiling, 2), qty,
                      note="Within the ceiling price, allowing for yearly revisions")
