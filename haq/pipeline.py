"""The workflow for one claim: read everything, audit every deduction, draft what to send.

Steps (SIE model in brackets; everything else is plain Python):
 1. read      bill photos [LightOnOCR-3-4B], letters and summaries [docling], voice [Whisper]
 2. parse     tables -> bill lines, insurer's approved amounts, pharmacy items
 3. classify  each line: IRDAI item [bge-m3 + Qwen3-Reranker-4B], else bill head (keywords / reranker)
 4. policy    room/ICU limits and the proportionate clause, read from the policy wording itself
 5. audit     every insurer deduction: correct / wrong / overpaid / unverifiable (haq.rules)
 6. prices    pharmacy lines vs NPPA ceiling prices (haq.nppa)
 7. voice     amounts the family mentions are checked against the documents (haq.hindi_numbers)
 8. draft     explanation in the family's language [Hy-MT2 + Qwen3Guard] and a grievance letter
Outputs go to runs/<timestamp>/<case>/ and every message waits for approval.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import replace
import time
from dataclasses import asdict, is_dataclass
from datetime import date, timedelta
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from haq.config import rules
from haq.rules import half_up
from haq import conditions, fields, heads, match, nppa, sie
from haq.hindi_numbers import parse_amounts
from haq.messages import compose, inr
from haq.policy_text import read_policy, verify_quote
from haq.read import is_landscape, OCR_FALLBACK, Reading, read_any, read_photo
from haq.rules import BillLine, Head, Policy, Verdict, audit_deductions, half_up
from haq.tables import amount, find_columns, find_header, tables

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]


def _jsonable(x: Any) -> Any:
    from enum import Enum
    if isinstance(x, Enum):
        return x.value
    if is_dataclass(x):
        return {k: _jsonable(v) for k, v in asdict(x).items()}
    if isinstance(x, dict):
        return {k: _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if hasattr(x, "value") and not isinstance(x, (int, float, str)):
        return x.value
    return x


# --- parse ---------------------------------------------------------------------------------

# Column names seen on Indian hospital bills and TPA settlement letters, most specific first.
BILL_COLS = {"particulars": ("particulars", "description", "service", "details", "item", "head", "charges for"),
             "amount": ("net amount", "total amount", "amount", "amt", "total", "value")}
SETTLE_COLS = {"head": ("head", "particulars", "description", "category", "item", "service", "bill head", "details"),
               "claimed": ("claimed", "claim amount", "amount claimed", "bill amount", "billed", "gross", "requested"),
               "approved": ("approved", "payable", "admitted", "allowed", "sanctioned", "settled", "paid", "admissible"),
               "deducted": ("deduct", "disallow", "non-payable", "not payable", "rejected")}


PHARM_COLS = {"item": ("item", "medicine", "drug", "product", "description", "particulars", "name"),
              "qty": ("qty", "quantity", "units", "nos"),
              "rate": ("rate", "mrp", "unit price", "price"),
              "amount": ("net amount", "amount", "amt", "total", "value")}


def parse_bill(md: str) -> list[dict]:
    for t in tables(md):
        h = find_header(t, "particulars", "amount") or find_columns(t, BILL_COLS, ("particulars", "amount"))
        if not h:
            continue
        i, cols = h
        rows = []
        for r in t[i + 1:]:
            desc = r[cols["particulars"]] if len(r) > cols["particulars"] else ""
            amt = amount(r[cols["amount"]]) if len(r) > cols["amount"] else None
            if not desc or desc.lower().startswith("total") or amt is None:
                continue
            days = re.search(r"(\d+)\s*days?", desc, re.I)
            rows.append({"description": desc, "amount": int(amt), "days": int(days.group(1)) if days else None})
        return rows
    rows = _plain_rows(md, r"^\s*\d{1,2}\s+(?P<desc>.+?)\s+(?P<amt>\d[\d,]*(?:\.\d+)?)\s*$")
    if rows:   # OCR models that return plain lines, not tables ("1 Room rent - ... 30,000")
        return [{"description": d, "amount": int(amount(a)), "days": int(m.group(1)) if (m := re.search(r"(\d+)\s*days?", d, re.I)) else None}
                for d, a in rows]
    raise ValueError("No bill table with Particulars / Amount columns")


_NUM = r"\d[\d,]*(?:\.\d+)?"


def _plain_rows(md: str, pattern: str) -> list[tuple]:
    """Rows from plain text lines, stopping at the Total line."""
    out = []
    for line in md.splitlines():
        if re.match(r"^\s*total\b", line, re.I):
            break
        m = re.match(pattern, line)
        if m:
            out.append(tuple(m.groupdict().values()))
    return out


def bill_total(md: str) -> int | None:
    """The bill's own Total line, used to check that the rows read add up."""
    # The Total row: "Total 3,23,040", "| | **Total** | | **11,000** |", "<td>Total</td><td>1,58,000". Only a row whose first
    # word is Total counts, so an item such as "Implant - Total knee prosthesis 1,18,000" is not taken for the bill's Total.
    if "<td" in md.lower() or "<th" in md.lower():   # HTML tables (LightOnOCR): one line per row, cells joined by |
        md = re.sub(r"<tr[^>]*>(.*?)</tr>", lambda m: "| " + " | ".join(re.sub(r"<[^>]+>", "", c).strip()
                    for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", m.group(1), re.S)) + " |", md, flags=re.S | re.I)
    rows = re.findall(rf"^[\s|*#\d.]*(?:<t[dh][^>]*>\s*)?\**(?:(?:grand|net|bill)\s+)?Total\**\b[^\d\n]*?({_NUM})", md, re.I | re.M)
    if rows:
        return int(amount(rows[-1]))
    m = re.search(rf"<t[dh][^>]*>\s*\**Total\**\s*</t[dh]>[^\d]*?({_NUM})", md, re.I)
    return int(amount(m.group(1))) if m else None


def parse_settlement(md: str) -> list[dict]:
    for t in tables(md):
        h = find_header(t, "head", "claimed", "approved")
        if not h:   # other layouts; a letter may give the deduction instead of the approved amount
            h = (find_columns(t, SETTLE_COLS, ("head", "claimed", "approved"))
                 or find_columns(t, SETTLE_COLS, ("head", "claimed", "deducted")))
        if not h:
            continue
        i, cols = h
        cell = lambda r, k: r[cols[k]] if k in cols and len(r) > cols[k] else ""
        out = []
        for r in t[i + 1:]:
            desc = cell(r, "head")
            if not desc or desc.lower().startswith("total"):
                continue
            claimed = amount(cell(r, "claimed"))
            approved = amount(cell(r, "approved")) if "approved" in cols else None
            if approved is None and "deducted" in cols and claimed is not None:
                ded = amount(cell(r, "deducted"))
                approved = claimed - (ded or 0) if ded is not None or not cell(r, "deducted").strip(" -–") else None
            out.append({"description": desc, "claimed": claimed, "approved": approved})
        return out
    raise ValueError("No settlement table with Head / Claimed / Approved (or Deducted) columns")


def parse_pharmacy(md: str) -> list[dict]:
    for t in tables(md):
        h = find_header(t, "item", "qty", "rate", "amount") or find_columns(t, PHARM_COLS, ("item", "qty", "rate", "amount"))
        if not h:
            continue
        i, cols = h
        out = []
        for r in t[i + 1:]:
            desc = r[cols["item"]]
            if not desc or desc.lower().startswith("total"):
                continue
            out.append({"description": desc, "qty": amount(r[cols["qty"]]), "rate": amount(r[cols["rate"]]),
                        "amount": amount(r[cols["amount"]])})
        return out
    rows = _plain_rows(md, rf"^\s*(?P<desc>[A-Za-z].+?)\s+(?P<qty>{_NUM})\s+(?P<rate>{_NUM})\s+(?P<amt>{_NUM})\s*$")
    return [{"description": d, "qty": amount(q), "rate": amount(r), "amount": amount(a)} for d, q, r, a in rows]


def checked_photo(path: Path, reading: Reading, parse) -> tuple[Reading, dict]:
    """Keep the first OCR reading only if its rows add up to the document's own Total; else re-read with the fallback."""
    def adds_up(r: Reading) -> tuple[bool, int | None, int | None]:
        try:
            rows = parse(r.text)
        except ValueError:
            return False, None, None
        got = round(sum((x.get("amount") or 0) for x in rows))
        want = bill_total(r.text)
        return bool(rows) and want is not None and abs(got - want) <= 1, got, want
    ok, got, want = adds_up(reading)
    route = {"first": reading.model, "rows_sum": got, "total": want, "ok": ok}
    if ok:
        return reading, route
    # Bills are portrait pages. A landscape photo that does not add up was most likely taken sideways (WhatsApp
    # drops the phone's rotation flag), so turn it each way and read again.
    if is_landscape(path):
        for turn in (270, 90):
            turned = read_photo(path, turn=turn)
            ok_t, got_t, _ = adds_up(turned)
            route.setdefault("turned_tried", []).append(turn)
            if ok_t:
                route.update({"turned": turn, "ok": True, "rows_sum": got_t})
                return turned, route
    second = read_photo(path, OCR_FALLBACK)
    ok2, got2, want2 = adds_up(second)
    route.update({"fallback": OCR_FALLBACK, "fallback_ok": ok2, "fallback_rows_sum": got2, "ok": ok2,
                  "used": OCR_FALLBACK if ok2 else reading.model})
    return (second if ok2 else reading), route


def claim_details(md: str) -> dict:
    """Policy number, claim number, insured name, insurer, letter date and stay dates, as the settlement letter gives them."""
    def g(pat):
        m = re.search(pat, md, re.I)
        return m.group(1).strip() if m else None
    stay = re.search(r"from\s+(\d{2}/\d{2}/\d{4})\s+to\s+(\d{2}/\d{2}/\d{4})", md, re.I)
    return {"policy_no": g(r"Policy No\.?:?\s*([A-Z0-9/\-]+)"), "claim_no": g(r"Claim No\.?:?\s*([A-Z0-9/\-]+)"),
            "insured": g(r"\bTo:?\s*([A-Z][A-Za-z .]+?)\s*(?:\n|$|Policy)"), "letter_date": g(r"\bDate:?\s*(\d{2}/\d{2}/\d{4})"),
            "insurer": g(r"^\W*([^\n]*?(?:Insurance|Assurance)[^\n]*?Ltd\.?(?: \(fictional\))?)"),
            "admitted": stay.group(1) if stay else None, "discharged": stay.group(2) if stay else None}


def sum_insured(md: str) -> int | None:
    """The policy's sum insured as the letter states it ("Sum Insured: Rs 2,00,000", "S.I. (Rs.) 3,00,000",
    "Sum Insured | ₹ 5,00,000"). A balance or available sum insured is not the sum insured, so it is skipped."""
    for m in re.finditer(r"(balance|available|remaining|utili[sz]ed)?[^\n]{0,12}?\b(?:sum insured|s\.\s?i\.?|sum assured)\b"
                         r"[^\n\d]{0,30}?(\d[\d,]{4,})", md, re.I):
        if not m.group(1):
            v = int(m.group(2).replace(",", ""))
            if 10_000 <= v <= 10_00_00_000:
                return v
    return None


def ask_for_sum_insured(case_dir: Path, family_lang: str, today: date, t0: float, readings) -> dict:
    """The room limit is a share of the sum insured. Without it no deduction can be checked, so Haq asks."""
    english = ("The insurer's letter does not show your policy's sum insured, and the room-rent limit is worked out from it. "
               "Please tell me the sum insured (it is on the policy schedule or your health card). I have not worked out any amount yet.")
    asked = next((x.text for x in readings.values() if x.kind == "voice"), "Please check my health insurance claim.")
    msg = compose("family", english, family_lang, context=asked)
    return {"case": case_dir.name, "today": today.isoformat(), "status": "needs_sum_insured", "audit": None,
            "messages": _jsonable([msg]), "grievance_draft": None, "ombudsman_draft": None,
            "approval": {"status": "waiting_for_family", "items": ["message_1"]},
            "sie": sie.LEDGER.summary(), "seconds": round(time.time() - t0, 1)}


def _joins(desc: str) -> bool:
    return bool(re.search(r"\s(?:and|&|\+)\s", desc, re.I))


def _pair(bill: list[dict], settlement: list[dict]) -> dict[int, dict]:
    """Pair settlement rows to bill rows. The claimed amount must equal the billed amount; among those, the
    closest description wins. A row whose amount matches no bill line is never paired by name alone:
    "Pharmacy and consumables" (Rs 15,000) is not "Medical consumables" (Rs 6,000)."""
    out, used = {}, set()
    for bi, b in enumerate(bill):
        best, score = None, 0.0
        for si, s in enumerate(settlement):
            if si in used or s["claimed"] is None or abs(s["claimed"] - b["amount"]) > 1:
                continue
            if _joins(s["description"]) and not _joins(b["description"]):
                continue   # "Pharmacy and consumables" names two heads: never one bill line, even at the same amount
            sc = SequenceMatcher(None, b["description"].lower(), s["description"].lower()).ratio()
            if sc > score:
                best, score = si, sc
        if best is not None and score >= 0.4:
            out[bi] = settlement[best]
            used.add(best)
    return out


def merged_rows(bill: list[dict], settlement: list[dict], pairs: dict[int, dict]) -> list[str]:
    """Settlement rows that add up two or more unpaired bill lines: the insurer merged heads."""
    paired = {id(v) for v in pairs.values()}
    free = [i for i in range(len(bill)) if i not in pairs]
    notes = []
    for s in settlement:
        if id(s) in paired or s["claimed"] is None:
            continue
        for a in free:
            for b in free:
                if a < b and abs(bill[a]["amount"] + bill[b]["amount"] - s["claimed"]) <= 1:
                    notes.append(f"The letter merges '{bill[a]['description']}' and '{bill[b]['description']}' into one row "
                                 f"'{s['description']}' (Rs {inr(s['claimed'])} claimed, Rs {inr(s['approved'] or 0)} approved), "
                                 f"so the deduction on each cannot be checked. Ask the insurer for the line-wise computation.")
    return notes


CLEAR_MEDICAL = {Head.ROOM, Head.ICU, Head.NURSING, Head.PROFESSIONAL, Head.OT, Head.DIAGNOSTICS, Head.IMPLANTS}


def classify_line(description: str) -> tuple[Head, str, "match.Match"]:
    """Bill line -> head, how it was decided, and the IRDAI match. Evaluated in eval/matching/."""
    kw = next((h for h, pat in heads.KEYWORDS if pat.search(description)), None)
    if kw in CLEAR_MEDICAL:
        # A clear medical head is never an IRDAI item ("Single AC" room rent is not "air conditioner charges").
        return kw, "keyword", match.Match(description, None, None, [], "skipped", f"Clear {kw.value} line; not an IRDAI item")
    # Pharmacy, consumables and unlabelled lines: an IRDAI match must be strong.
    m = match.match_line(description, accept=rules()["matching"]["accept_if_keyword_head"] if kw else rules()["matching"]["accept"])
    if m.decision == "match":
        return Head.NON_MEDICAL, f"IRDAI {m.best.key}: {m.best.item}", m
    hc = heads.classify(description)
    return hc.head, f"{hc.how}" + (f" ({hc.score})" if hc.score is not None else ""), m


# --- run -----------------------------------------------------------------------------------

def ask_for_photo(case_dir: Path, name: str, route: dict | None, family_lang: str, today: date, t0: float, readings) -> dict:
    r = route or {}
    if r.get("total") is None:
        why = "the bill's Total could not be read"
    elif r.get("rows_sum") is not None:
        why = f"the rows read add up to Rs {inr(r['rows_sum'])}, but the bill's Total says Rs {inr(r['total'])}"
    else:
        why = "the bill table could not be found"
    english = ("I could not read the hospital bill clearly enough to check it, so I have not worked out any amount yet. "
               "Please send another photo of the bill: the whole page, flat on a table, in good light, without a shadow across it.")
    # Two different models read the same rows: then the photo is not the problem, the bill itself is (a blank or missing line).
    agree = r.get("fallback") and r.get("fallback_rows_sum") is not None and r.get("fallback_rows_sum") == r.get("rows_sum") and r.get("total")
    blank = []
    if name in readings:
        for l in readings[name].text.splitlines():
            m = re.match(r"^\W*\d{1,2}\W+([A-Za-z][^|\d]*?)\W*$", l.strip())
            if m and not re.match(r"total", m.group(1), re.I):
                blank.append(m.group(1).strip())
    if agree:
        why = (f"two different models read the same rows, adding up to Rs {inr(r['rows_sum'])}, but the bill's Total says Rs {inr(r['total'])}: "
               "the bill itself looks incomplete" + (f" (no amount on: {', '.join(blank)})" if blank else ""))
        english = ("I read the hospital bill twice with two different methods. Both readings show the same lines, but the lines add up to "
                   f"Rs {inr(r['rows_sum'])} while the bill's Total says Rs {inr(r['total'])}. "
                   + (f"The line '{blank[0]}' has no amount on it. " if blank else "A line may be missing an amount. ")
                   + "Please ask the hospital billing desk for a corrected itemised bill. I have not worked out any amount yet.")
    asked = next((x.text for x in readings.values() if x.kind == "voice"), "Please check my health insurance claim.")
    msg = compose("family", english, family_lang, context=asked)
    return {"case": case_dir.name, "today": today.isoformat(), "status": "needs_clearer_photo",
            "unreadable": {"file": name, "why": why, "route": route, "bill_incomplete": bool(agree), "lines_without_amount": blank}, "audit": None,
            "messages": _jsonable([msg]), "grievance_draft": None, "ombudsman_draft": None,
            "approval": {"status": "waiting_for_family", "items": ["message_1"]},
            "sie": sie.LEDGER.summary(), "seconds": round(time.time() - t0, 1)}


def run_case(case_dir: Path, policy_wording: Path, today: date, family_lang: str = "hi",
             voice_notes: list[Path] | None = None, sum_insured_given: int | None = None) -> dict:
    t0 = time.time()
    inputs = case_dir / "inputs"
    readings: dict[str, Reading] = {}
    for p in sorted(inputs.iterdir()):
        readings[p.name] = read_any(p)
    for v in voice_notes or []:
        readings[v.name] = read_any(v)

    ocr_route = {}
    for name, parse in (("hospital_bill_photo.jpg", parse_bill), ("pharmacy_bill_photo.jpg", parse_pharmacy)):
        if name in readings:
            readings[name], ocr_route[name] = checked_photo(inputs / name, readings[name], parse)
    # A bill whose rows do not add up to its own Total, even after a second model and turning it, is not read
    # reliably. Haq stops and asks for a clearer photo rather than audit numbers it may have misread.
    hb = ocr_route.get("hospital_bill_photo.jpg")
    try:
        bill_rows = parse_bill(readings["hospital_bill_photo.jpg"].text)
    except ValueError as e:
        bill_rows, hb = None, dict(hb or {}, ok=False, error=str(e))
    if bill_rows is None or (hb and not hb["ok"]):
        return ask_for_photo(case_dir, "hospital_bill_photo.jpg", hb, family_lang, today, t0, readings)
    ph = ocr_route.get("pharmacy_bill_photo.jpg")
    if ph and not ph["ok"] and ph["total"] is None:
        # The pharmacy bill's own Total was not legible: check its rows against the pharmacy line of the hospital bill.
        line = next((r["amount"] for r in bill_rows if re.search(r"pharmacy|medicines", r["description"], re.I)), None)
        got = ph.get("fallback_rows_sum") if ph.get("fallback_ok") is False and ph.get("fallback_rows_sum") else ph["rows_sum"]
        ph.update({"checked_against_bill_line": line, "ok": line is not None and got is not None and abs(got - line) <= 1})
    pharmacy_unclear = bool(ph and not ph["ok"])
    # the letter as a PDF (docling) or as a phone photo (OCR)
    letter = readings.get("settlement_letter.pdf") or readings.get("settlement_letter_photo.jpg")
    if letter is None:
        raise ValueError("No settlement letter (settlement_letter.pdf or settlement_letter_photo.jpg)")
    letter_md = letter.text
    lp = inputs / "settlement_letter_photo.jpg"
    if letter is readings.get("settlement_letter_photo.jpg") and is_landscape(lp):
        try:
            parse_settlement(letter_md)
        except ValueError:          # a sideways photo of the letter: turn it and read again
            for turn in (270, 90):
                t = read_photo(lp, turn=turn)
                try:
                    parse_settlement(t.text)
                except ValueError:
                    continue
                readings["settlement_letter_photo.jpg"], letter_md = t, t.text
                ocr_route["settlement_letter_photo.jpg"] = {"turned": turn}
                break
    settle_rows = parse_settlement(letter_md)
    pharmacy_rows = parse_pharmacy(readings["pharmacy_bill_photo.jpg"].text) if "pharmacy_bill_photo.jpg" in readings else []
    si = sum_insured(letter_md) or sum_insured_given
    if not si:
        return ask_for_sum_insured(case_dir, family_lang, today, t0, readings)
    claim = claim_details(letter_md)

    # classify lines
    lines: list[BillLine] = []
    classification = []
    for k, row in enumerate(bill_rows):
        head, how, m = classify_line(row["description"])
        lines.append(BillLine(f"L{k + 1}", row["description"], head, row["amount"], days=row["days"] if head in (Head.ROOM, Head.ICU) else None,
                              irdai_item=m.best.item if m.decision == "match" else None,
                              match_confidence=m.best.score if m.best else None))
        classification.append({"line": f"L{k + 1}", "description": row["description"], "head": head.value, "how": how,
                               "irdai_decision": m.decision, "irdai_reason": m.reason,
                               "irdai_top": [{"key": c.key, "item": c.item, "score": c.score} for c in m.candidates[:3]]})

    # policy from its own wording
    wording = policy_wording.read_text()
    facts = read_policy(wording)
    policy = Policy(
        name=f"Arogya Sanjeevani ({facts.uin})", sum_insured=si or 0,
        room_limit_per_day=min(int(si * facts.room_pct / 100), facts.room_max) if si and facts.room_pct else None,
        icu_limit_per_day=min(int(si * facts.icu_pct / 100), facts.icu_max) if si and facts.icu_pct else None,
        proportionate_excluded=facts.proportionate_excluded,
        copay_pct=facts.copay_pct,
        clause_refs={"room_cap": facts.room_quote or "", "proportionate": facts.proportionate_quote or "",
                     "non_medical": "IRDAI Modification Guidelines on Standardization in Health Insurance (2019), Annexure I"},
    )
    quotes_ok = all(verify_quote(q, wording) for q in (facts.room_quote, facts.proportionate_quote, facts.copay_quote) if q)
    # Items the wording's own list makes payable under a condition (sterile gloves, up to 5 ECG electrodes, ...).
    conds = conditions.read(wording)
    stay = sum(l.days or 0 for l in lines if l.head in (Head.ROOM, Head.ICU)) or None
    summary_text = readings["discharge_summary.pdf"].text if "discharge_summary.pdf" in readings else ""
    # A second, independent reading of the discharge summary (GLiNER2 on SIE), compared with code's below.
    ner = fields.read(summary_text, case_dir.name) if summary_text else {}
    cross_checks = []
    for k, l in enumerate(lines):
        cond = conds.get((l.irdai_item or "").upper()) if l.head == Head.NON_MEDICAL else None
        if cond and conditions.payable(l.irdai_item, l.description, stay, summary_text):
            lines[k] = replace(l, head=Head.CONSUMABLES, irdai_item=None,
                               note=f"Payable: the policy's list of items says \"{l.irdai_item.title()} ({cond})\", and this line meets that condition")
            classification[k].update({"head": Head.CONSUMABLES.value, "how": f"wording condition for {l.irdai_item}: {cond}"})

    pairs = _pair(bill_rows, settle_rows)
    insurer_paid = {f"L{i + 1}": (int(pairs[i]["approved"]) if i in pairs and pairs[i]["approved"] is not None else None)
                    for i in range(len(bill_rows))}
    audit = audit_deductions(lines, policy, insurer_paid)
    if ner:
        m = re.search(r"Date of discharge\W*(\d{1,2}[/.-]\d{1,2}[/.-]\d{4})", summary_text, re.I)
        cross_checks.append(fields.check("date of discharge", fields._date(m.group(1)) if m else None, fields.discharge_date(ner)))
    nights = fields.stay_nights(ner) if ner else None
    if nights is not None and stay:
        ok = stay <= nights + 1          # hospitals bill the day of admission and the day of discharge
        cross_checks.append({"field": "room days billed against the stay", "code": f"{stay} room days on the bill",
                             "model": f"{nights} nights between the summary's dates", "model_name": fields.NER, "agree": ok})
        if not ok:
            audit.questions.append(f"The bill charges {stay} room days, but the discharge summary's dates give a stay of {nights} nights; "
                                   "ask the hospital to correct the room days")
    # The proportionate cut only applies if the hospital charges by room category (policy note 3). The documents never say,
    # so Haq assumes it does, and works out what would be due if it does not: a question for the hospital, not a claim.
    alt = None
    if audit.settlement.ratio is not None:
        flat = replace(policy, hospital_has_differential_billing=False)
        a2 = audit_deductions(lines, flat, insurer_paid)
        if a2.recoverable > audit.recoverable:
            m = re.search(r"(Proportionate deductions will not apply[^.]*\.)", re.sub(r"\s+", " ", policy_wording.read_text()))
            alt = {"recoverable": a2.recoverable, "extra": a2.recoverable - audit.recoverable, "clause": m.group(1) if m else None,
                   "ask": "Ask the hospital whether it charges the same for every room category (no differential billing). If it does, "
                          "the policy says no proportionate deduction applies."}
    # A second question for the hospital, from real awards: if no room within the limit was available, Ombudsmen have held
    # the proportionate cut unjustified. Haq cannot know from the documents, so it asks; it never adds this to the claim.
    lowest_room = None
    if audit.settlement.ratio is not None:
        lowest_room = {
            "ask": (f"Ask the hospital, in writing, whether a room at or below the policy's limit of Rs {inr(policy.room_limit_per_day)} a day was "
                    f"available when the patient was admitted. If none was, keep its letter: where the hospital's cheapest room cost more than "
                    f"the entitlement, the Insurance Ombudsman has held the proportionate cut unjustified, or allowed expenses at the cheapest "
                    f"room's rate instead of the policy's."),
            "cites": [{"case_no": "GI/NIA/486/11", "award_date": "26.12.2012",
                       "quote": "lowest room available in the hospital was for Rs.4,000 per day therefore deductions with reference to the room rent in respect of certain charges do not appear to be justified"},
                      {"case_no": "GI/90/IFFCO/11", "award_date": "24.2.2012",
                       "quote": "the insured is entitled to the reimbursement of the expenses relating to the minimum room rent payable to the insured at the rate of Rs. 1000 per day"}],
        }
    merged = merged_rows(bill_rows, settle_rows, pairs)
    if merged:
        covered = [bill_rows[i]["description"] for i in range(len(bill_rows)) if i not in pairs and any(bill_rows[i]["description"] in m for m in merged)]
        rest = [q for q in audit.questions if not any(f"'{d}'" in q for d in covered)]
        audit.questions[:] = merged + rest
    if pharmacy_unclear:
        audit.questions.append("The pharmacy bill photo could not be read reliably (its rows do not add up); "
                               "medicine prices were not checked. A clearer photo would let Haq check them")
    copay_seen = insurer_copay(letter_md)
    admitted = int(round(sum(r["approved"] for r in settle_rows if r["approved"] is not None)))   # every row, merged ones too
    # Sub-limit (cataract): the wording caps cataract treatment per eye. Code reads the cap from the wording, checks from
    # the documents that this is a cataract claim, and compares it with the cap the insurer says it applied.
    sub_m = re.search(r"sub-?limit[^\n]{0,120}?:\s*Rs\.?\s?([\d,]+)", letter_md, re.I)
    docs_text = " ".join(x.text for x in readings.values() if x.kind in ("pdf", "photo"))
    is_cataract = bool(re.search(r"cataract|phaco|intraocular lens|\bIOL\b", docs_text, re.I))
    if ner and (is_cataract or sub_m):
        model_cat = fields.mentions(ner, r"cataract|phaco|intraocular")
        cross_checks.append(fields.check("cataract treatment", is_cataract, model_cat))
        if model_cat != is_cataract:
            audit.questions.append("The discharge summary does not clearly say this was a cataract operation; "
                                   "please confirm the diagnosis before the cataract sub-limit is checked")
            is_cataract = False
    sublimit = None
    if si and facts.cataract_pct and (sub_m or is_cataract):
        cap = min(round(si * facts.cataract_pct / 100), facts.cataract_max)
        insurer_adm = int(sub_m.group(1).replace(",", "")) if sub_m else admitted
        correct_adm = min(admitted, cap) if is_cataract else admitted
        sublimit = {"kind": "cataract", "is_cataract": is_cataract, "policy_cap": cap, "insurer_admitted": insurer_adm,
                    "correct_admitted": correct_adm, "quote": facts.cataract_quote, "excess": 0,
                    "basis": f"{facts.cataract_pct:g}% of the sum insured (Rs {inr(round(si * facts.cataract_pct / 100))}) or Rs {inr(facts.cataract_max)}, whichever is lower"}
        if sub_m:
            admitted = insurer_adm          # the co-payment and the amount paid are on what was admitted after the sub-limit
    copay_expected = round(admitted * policy.copay_pct / 100)
    copay_check = {"policy_pct": policy.copay_pct, "insurer_deducted": copay_seen, "expected_on_insurer_admitted": copay_expected,
                   "ok": copay_seen is None and not policy.copay_pct or (copay_seen is not None and abs(copay_seen - copay_expected) <= 1)}
    # An insurer that takes more than the policy's co-payment owes the difference (e.g. 10% for "age above 60" when the wording says 5%).
    copay_excess = (copay_seen - copay_expected) if (copay_seen and policy.copay_pct and copay_seen > copay_expected + 1) else 0
    copay_check["excess"] = copay_excess
    if copay_excess:
        audit.recoverable += copay_excess
        copay_check["quote"] = facts.copay_quote
    if sublimit and sublimit["insurer_admitted"] + 1 < sublimit["correct_admitted"]:
        c_adm = sublimit["correct_admitted"]
        sublimit["excess"] = (c_adm - half_up(c_adm * policy.copay_pct / 100)) - (sublimit["insurer_admitted"] - (copay_seen or 0))
        audit.recoverable += sublimit["excess"]
    if policy.copay_pct and copay_seen is None:
        audit.questions.append("The settlement letter does not show the co-payment amount; ask the insurer for the computation")
    net_paid = admitted - (copay_seen or 0)

    prices = [nppa.check(p["description"], p["qty"] or 0, p["rate"] or 0) for p in pharmacy_rows if p["rate"]]
    overcharge = round(sum(p.excess or 0 for p in prices), 2)

    # voice: do the amounts the family mentions match the documents?
    voice = []
    billed_total, paid_total = sum(l.amount for l in lines), net_paid
    for name, r in readings.items():
        if r.kind != "voice":
            continue
        amts = [a for a in parse_amounts(r.text) if (a.value or a.high or 0) >= 1000]
        voice.append({"file": name, "transcript": r.text, "variants": r.variants,
                      "amounts": [{"text": a.text, "value": a.value, "low": a.low, "high": a.high, "range": a.is_range} for a in amts],
                      "matches_documents": {"billed_total": billed_total in [a.value for a in amts],
                                            "paid_total": bool({paid_total, admitted} & {a.value for a in amts})}})

    wrong = [l for l in audit.lines if l.verdict == Verdict.WRONG]
    result = {
        "case": case_dir.name,
        "inputs_dir": str(inputs),
        "today": today.isoformat(),
        "claim": claim,
        "ocr_route": ocr_route,
        "policy": {"uin": facts.uin, "sum_insured": si, "room_limit_per_day": policy.room_limit_per_day,
                   "proportionate_excluded": [h.value for h in facts.proportionate_excluded],
                   "copay_pct": facts.copay_pct, "quotes_verified_in_wording": quotes_ok, "notes": facts.notes},
        "classification": classification,
        "audit": {"billed": billed_total, "insurer_admitted": admitted, "insurer_paid": paid_total,
                  "policy_payable": (min(audit.settlement.total_payable, sublimit["correct_admitted"] - half_up(sublimit["correct_admitted"] * policy.copay_pct / 100))
                                     if sublimit and sublimit["is_cataract"] else audit.settlement.total_payable), "short_paid_before_copay": audit.short_paid,
                  "copay": copay_check, "sublimit": sublimit, "cross_checks": cross_checks, "recoverable_from_insurer": audit.recoverable, "proportion": audit.settlement.ratio,
                  "if_no_room_category_billing": alt, "lowest_room_question": lowest_room,
                  "lines": _jsonable(audit.lines), "questions": audit.questions},
        "medicine_prices": {"possible_overcharge_by_hospital": overcharge, "lines": _jsonable(prices)},
        "voice": voice,
    }

    # draft messages (facts from code, translated and guarded)
    msgs = []
    sub_excess = sublimit["excess"] if sublimit else 0
    claimable = bool(wrong or copay_excess or sub_excess)
    if wrong:
        english = family_summary(wrong, policy, paid_total, billed_total, audit.recoverable)
        if copay_excess:
            english += f" This includes Rs {inr(copay_excess)} of co-payment the insurer took above the {policy.copay_pct:g}% your policy sets."
        if audit.questions:
            english += (" Some lines could not be checked because the insurer's letter does not show them separately; "
                        "the letter also asks the insurer for its line-wise computation.")
    elif sub_excess:
        english = (f"The insurer paid Rs {inr(paid_total)} of the Rs {inr(billed_total)} bill. It limited the cataract claim to "
                   f"Rs {inr(sublimit['insurer_admitted'])}. Your policy's limit for cataract is {sublimit['basis']}: "
                   f"Rs {inr(sublimit['policy_cap'])} for this eye. After the {policy.copay_pct:g}% co-payment, you can ask for "
                   f"Rs {inr(sub_excess)} more. I have prepared a letter to the insurer for you to check before anything is sent.")
    elif copay_excess:
        english = (f"The insurer paid Rs {inr(paid_total)} of the Rs {inr(billed_total)} bill. It admitted every line correctly, but it took "
                   f"Rs {inr(copay_seen)} as co-payment. Your policy's co-payment is {policy.copay_pct:g}%, which is Rs {inr(copay_expected)}. "
                   f"You can ask for Rs {inr(copay_excess)} back. I have prepared a letter to the insurer for you to check before anything is sent.")
    elif audit.questions:
        english = (f"The insurer paid Rs {inr(paid_total)} of Rs {inr(billed_total)}. I cannot check every deduction yet because the "
                   f"letter does not show some lines separately. I have drafted a request to the insurer for the line-wise computation.")
    else:
        english = f"The insurer paid Rs {inr(paid_total)} of Rs {inr(billed_total)}, and every deduction follows your policy. There is nothing to claim back."
    asked = next((r.text for r in readings.values() if r.kind == "voice"), "Please check my health insurance claim.")
    msgs.append(compose("family", english, family_lang, context=asked))
    if overcharge > 0:
        msgs.append(compose("family", (f"Separately, some medicines on the pharmacy bill cost more than the government's ceiling price, "
                                       f"by about Rs {inr(overcharge)} in total. This is a question for the hospital, not the insurer."),
                            family_lang, context=asked))
    result["messages"] = _jsonable(msgs)
    result["precedents"] = precedents(wrong) if wrong else None
    result["grievance_draft"] = draft_grievance(result, facts, policy) if claimable else None
    cj = case_dir / "case.json"
    g = (json.loads(cj.read_text()).get("grievance") or {}) if cj.exists() else {}
    result["ombudsman_draft"] = draft_ombudsman(result, facts, policy, g, today) if claimable else None
    result["approval"] = {"status": "waiting_for_family", "items": ["grievance_draft"] + [f"message_{i + 1}" for i in range(len(msgs))]}
    result["sie"] = sie.LEDGER.summary()
    result["seconds"] = round(time.time() - t0, 1)
    return result


def insurer_copay(letter_md: str) -> int | None:
    """The co-payment the insurer says it deducted, from the settlement letter text."""
    m = re.search(r"co-?payment[^\n]{0,60}?Rs\.?\s?([\d,]+)", letter_md, re.I)
    return int(m.group(1).replace(",", "")) if m else None


def _why(wrong) -> str:
    """'room_limit' when the room was within the cap yet cut; 'excluded_heads' when exempt heads were cut."""
    if any("within the policy limit" in " ".join(l.reasons) for l in wrong):
        return "room_limit"
    return "excluded_heads"


def family_summary(wrong, policy: Policy, paid: int, billed: int, recoverable: int) -> str:
    items = [f"{l.description.split('(')[0].split(' - ')[0].strip().lower()} by Rs {inr(l.at_stake)}" for l in wrong]
    parts = items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]
    copay = (f" This amount is after the {policy.copay_pct:g}% co-payment that your policy requires." if policy.copay_pct else "")
    if _why(wrong) == "room_limit":
        return (f"The insurer paid Rs {inr(paid)} of the Rs {inr(billed)} bill. It treated your room as over the limit, but your policy "
                f"allows Rs {inr(policy.room_limit_per_day)} a day for your sum insured and your room was within that. So nothing "
                f"should have been cut for the room rule. It cut {parts}. You can ask for Rs {inr(recoverable)} back.{copay} "
                f"I have prepared a letter to the insurer for you to check before anything is sent.")
    return (f"The insurer paid Rs {inr(paid)} of the Rs {inr(billed)} bill. Most deductions follow your policy, but it also cut "
            f"{parts} using the room-rent rule. Your policy says these are not reduced that way, so you can ask for "
            f"Rs {inr(recoverable)} back.{copay} I have prepared a letter to the insurer for you to check before anything is sent.")


DISPUTE = {
    "excluded_heads": ("The room rent was over the policy limit, so the insurer applied a proportionate deduction to all expenses, "
                       "including pharmacy, consumables and diagnostics, which the policy exempts from proportionate deduction."),
    "room_limit": ("The room rent was within the policy limit, but the insurer applied a lower room rent limit and "
                   "proportionately reduced every bill head."),
}


def precedents(wrong) -> dict | None:
    """Published Ombudsman awards where the family won on the same issue, found with SIE. None if retrieval fails."""
    from haq import precedent
    kind = _why(wrong)
    try:
        return {"kind": kind, "stats": precedent.stats(kind), "awards": precedent.find(kind, DISPUTE[kind])}
    except Exception as e:  # the letters stand without precedents
        log.warning("precedent lookup failed: %s", e)
        return None


def _cite(result: dict, with_stats: bool) -> str:
    p = result.get("precedents") or {}
    if not p.get("awards"):
        return ""
    cites = "; ".join(f'Complaint No. {x["complaint_no"]}' + (f', award dated {x["award_date"]}' if x["award_date"] else "")
                      + f': "{x["outcome"]}"' for x in p["awards"])
    s = p["stats"]
    stat = (f" In the {s['decided']} decided room-rent and proportionate-deduction awards in the Council for Insurance Ombudsmen's "
            f"published mediclaim compilations that were reviewed, the Ombudsman directed the insurer to pay in {s['family_got_money']}."
            if with_stats and s.get("decided") else "")
    return f"\n\nThe Insurance Ombudsman has directed insurers to pay in disputes over proportionate deductions linked to room rent ({cites}).{stat}"


def draft_grievance(result: dict, facts, policy: Policy) -> str:
    a = result["audit"]
    wrong = [l for l in a["lines"] if l["verdict"] == "wrong"]
    rows = "\n".join(
        f"| {l['description']} | {inr(l['billed'])} | {inr(l['insurer_paid'])} | {inr(l['policy_payable'])} | {inr(l['at_stake'])} |" for l in wrong)
    cp = a["copay"]
    copay_para = (f"\n\nThe settlement letter deducts Rs {inr(cp['insurer_deducted'])} as co-payment. The policy wording states: "
                  f"\"{cp.get('quote')}\" On the admitted amount of Rs {inr(a['insurer_admitted'])} that is Rs {inr(cp['expected_on_insurer_admitted'])}, "
                  f"so Rs {inr(cp['excess'])} was deducted in excess." if cp.get("excess") else "")
    sl = a.get("sublimit") or {}
    sub_para = (f"\n\nYour letter limits the admissible amount to Rs {inr(sl['insurer_admitted'])} under the cataract sub-limit. The policy wording states: "
                f"\"{sl['quote']}\" My sum insured is Rs {inr(policy.sum_insured)}, so the limit for this eye is {sl['basis']}: Rs {inr(sl['policy_cap'])}. "
                f"The bill is Rs {inr(a['billed'])}, so Rs {inr(sl['correct_admitted'])} is admissible; after the {policy.copay_pct:g}% co-payment, "
                f"Rs {inr(sl['excess'])} more is due." if sl.get("excess") else "")
    copay_para = sub_para + copay_para
    if not wrong and sl.get("excess"):
        ground, clause = "Every head of the bill is payable, but the cataract sub-limit was applied at a lower amount than the policy sets.", None
    elif not wrong:
        ground, clause = "Every head was admitted as the policy allows, but the co-payment deducted is higher than the policy permits.", None
    elif any("within the policy limit" in " ".join(l["reasons"]) for l in wrong):
        ground = (f"My room was charged within the policy limit of Rs {inr(policy.room_limit_per_day)} per day that applies to my sum insured "
                  f"of Rs {inr(policy.sum_insured)}. No proportionate deduction can therefore apply, but the following heads were reduced:")
        clause = facts.room_quote
    else:
        ground = (f"I accept the room-rent limit of Rs {inr(policy.room_limit_per_day)} per day and the proportionate deduction on the heads "
                  f"it applies to. However, the following heads were also reduced proportionately:")
        clause = facts.proportionate_quote
    copay = (f"\n\nThe short payment is Rs {inr(a['short_paid_before_copay'])}; after the {policy.copay_pct:g}% co-payment under the policy, "
             f"Rs {inr(a['short_paid_before_copay'] - half_up(a['short_paid_before_copay'] * policy.copay_pct / 100))} is due on these heads."
             if policy.copay_pct and wrong else "")
    table = (f"| Head | Billed (Rs) | Admitted by you (Rs) | Payable under the policy (Rs) | Short paid (Rs) |\n|---|---|---|---|---|\n{rows}\n\n"
             f"The policy wording states: \"{clause}\"{copay}" if wrong else "")
    ask = ("\n\nYour letter does not show every head separately, so I cannot check those deductions. "
           "Please send the line-wise computation and the reason for each deduction. Specifically: "
           + "; ".join(q.replace("The letter merges", "your letter merges").replace(" Ask the insurer for the line-wise computation.", "")
                     .replace("The settlement letter does not show", "your letter does not show") for q in a["questions"])
           if a["questions"] else "")
    c = result.get("claim") or {}
    ref = lambda k: c.get(k) or "[" + k.replace("_", " ") + "]"
    return f"""To: The Grievance Redressal Officer, {ref('insurer')}
Subject: Short settlement of claim {ref('claim_no')}, policy {ref('policy_no')}: request to pay Rs {inr(a['recoverable_from_insurer'])}

Insured / patient: {ref('insured')} · Hospitalisation: {ref('admitted')} to {ref('discharged')} · Your settlement letter dated {ref('letter_date')}
Policy wording: {facts.uin}

Dear Sir/Madam,

My claim was settled for Rs {inr(a['insurer_paid'])} against a bill of Rs {inr(a['billed'])}. {ground}

{table}{copay_para}{ask}{_cite(result, False)}

I request payment of the balance of Rs {inr(a['recoverable_from_insurer'])} within the time allowed for grievances.

Yours faithfully,
[Policyholder name and signature]

(Draft prepared by Haq. Not sent until the policyholder approves it.)"""


def draft_ombudsman(result: dict, facts, policy: Policy, grievance: dict, today: date) -> str:
    """The complaint to the Insurance Ombudsman, with the particulars Rule 14 of the Insurance Ombudsman Rules, 2017
    asks for. It is held until the insurer has rejected the grievance or 30 days have passed since it was made."""
    a, c = result["audit"], result.get("claim") or {}
    ref = lambda k: c.get(k) or "[" + k.replace("_", " ") + "]"
    wait = rules()["escalation"]["insurer_grievance_wait_days"]
    sent = date.fromisoformat(grievance["sent_to_insurer"]) if grievance.get("sent_to_insurer") else None
    if sent:
        eligible = sent + timedelta(days=wait)
        when = (f"Grievance made to the insurer on {sent.strftime('%d %B %Y')}; no reply. This complaint can be filed from "
                f"{eligible.strftime('%d %B %Y')}" + (" (today or later)." if today >= eligible else f", {(eligible - today).days} days from today."))
    else:
        when = f"Not yet: the grievance letter must go to the insurer first, and the insurer then has {wait} days to reply."
    wrong = [l for l in a["lines"] if l["verdict"] == "wrong"]
    rows = "\n".join(f"| {l['description']} | {inr(l['billed'])} | {inr(l['insurer_paid'])} | {inr(l['policy_payable'])} | {inr(l['at_stake'])} |" for l in wrong)
    cp = a["copay"]
    facts5 = ("It reduced the following heads, which the policy does not allow to be reduced in this way:\n\n"
              "| Head | Billed (Rs) | Admitted (Rs) | Payable under the policy (Rs) | Short paid (Rs) |\n|---|---|---|---|---|\n" + rows + "\n"
              if wrong else "")
    if cp.get("excess"):
        facts5 += (f"\nIt deducted Rs {inr(cp['insurer_deducted'])} as co-payment; the policy's {policy.copay_pct:g}% of the admitted amount is "
                   f"Rs {inr(cp['expected_on_insurer_admitted'])}, so Rs {inr(cp['excess'])} was taken in excess.\n")
    sl = a.get("sublimit") or {}
    if sl.get("excess"):
        facts5 += (f"\nIt limited the admissible amount to Rs {inr(sl['insurer_admitted'])} under the cataract sub-limit. The policy wording states: "
                   f"\"{sl['quote']}\" With a sum insured of Rs {inr(policy.sum_insured)}, the limit is Rs {inr(sl['policy_cap'])} "
                   f"({sl['basis']}), so Rs {inr(sl['correct_admitted'])} of the bill is admissible.\n")
    loss = (f"Rs {inr(a['short_paid_before_copay'])} short paid on the heads above" + (f", which is Rs {inr(a['short_paid_before_copay'] - half_up(a['short_paid_before_copay'] * policy.copay_pct / 100))} after the {policy.copay_pct:g}% co-payment" if policy.copay_pct else "") if wrong else "")
    if cp.get("excess"):
        loss += ("; " if loss else "") + f"Rs {inr(cp['excess'])} of excess co-payment"
    if sl.get("excess"):
        loss += ("; " if loss else "") + f"Rs {inr(sl['excess'])} from the cataract sub-limit applied below the policy's limit, after the co-payment"
    loss += f". Total due: Rs {inr(a['recoverable_from_insurer'])}."
    replied = grievance.get("reply_received")
    reply = ("[date of the insurer's reply; copy enclosed]" if replied else
             (f"No reply within one month of {sent.strftime('%d %B %Y')}." if sent and today >= sent + timedelta(days=wait) else "[none yet]"))
    return f"""COMPLAINT TO THE INSURANCE OMBUDSMAN, in the order of Annexure VI-A (Insurance Ombudsman Rules, 2017, Rules 13 and 14)
Status: {when}
Copy each answer into the official Annexure VI-A form (cioins.co.in/EForms), or file online at cioins.co.in. Filing is free.

To: The Insurance Ombudsman, [office for the policyholder's area]
Re: Complaint against {ref('insurer')}

1. Complainant: [full name, postal address, telephone, mobile, email]. Relationship to the insured person ({ref('insured')}): [e.g. self, daughter].
2. Insurance company: {ref('insurer')}, [office address, and the division or branch that settled the claim].
3. Policy number: {ref('policy_no')} (policy wording UIN {facts.uin}); claim number {ref('claim_no')}; hospitalisation {ref('admitted')} to {ref('discharged')}.
4. Subject matter and brief details: partial repudiation of a health claim (Rule 13(1)(b)). The insurer admitted Rs {inr(a['insurer_admitted'])} of a bill of Rs {inr(a['billed'])} and paid Rs {inr(a['insurer_paid'])} after the co-payment, by its settlement letter dated {ref('letter_date')}. {facts5}
{_cite(result, True).strip()}

5. Date the complaint was first made to the insurer: {sent.strftime('%d %B %Y') if sent else '[date]'} (copy of the grievance letter enclosed).
6. Date of the insurer's reply: {reply}
7. Proceedings elsewhere: none. The same matter is not pending before, settled by, or earlier decided by any court, consumer forum or arbitrator.
8. Nature and extent of monetary loss: {loss}
9. Relief sought: direct the insurer to pay Rs {inr(a['recoverable_from_insurer'])}, with interest as the regulations allow for delay.
10. Representation against the repudiation: (a) a grievance was made to the insurer's grievance redressal officer {('on ' + sent.strftime('%d %B %Y')) if sent else '[date]'}; outcome: {('reply enclosed' if replied else 'no reply')}. (b) Not applicable.
11. Declaration: (a) the information above is true to the best of my knowledge; (b) the complaint was lodged with the insurer on {sent.strftime('%d %B %Y') if sent else '[date]'}, and {('its reply is not acceptable to me' if replied else ('it did not reply within one month' if sent and today >= sent + timedelta(days=wait) else 'it has not replied [confirm on the day you file that a month has passed with no reply]'))}; (c) not more than one year has passed since the insurer's final letter; (d) no court, consumer forum or arbitrator proceedings on the same subject are pending, settled or were held earlier; (e) the matter has not been decided earlier by any Insurance Ombudsman office.
12. Enclosures: (1) the grievance letter to the insurer, (2) the insurer's reply, if any, (3) any reminder; also the policy schedule, the settlement letter, the final hospital bill, the pharmacy bill and the discharge summary.

Health / mediclaim section: is the policy fresh or ported? [fresh / ported]. If ported: date of porting, previous insurer, previous policy number, its start date and sum insured.

Consent (second page of the form): I consent to the Insurance Ombudsman acting as mediator between me and the insurer and making a recommendation (Rule 13(2)). Hearing by audio or video: [yes / no].

[Signature of the complainant]          Date: [ ]

(Draft prepared by Haq, in the order of the official form, for the complainant to check, copy into Annexure VI-A and sign. Haq does not file it.)"""


def save(result: dict, out_root: Path | None = None) -> Path:
    out_root = out_root or ROOT / "runs" / time.strftime("%Y%m%d-%H%M%S")
    d = out_root / result["case"]
    d.mkdir(parents=True, exist_ok=True)
    (d / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False))
    if result.get("grievance_draft"):
        (d / "grievance_draft.md").write_text(result["grievance_draft"])
    if result.get("ombudsman_draft"):
        (d / "ombudsman_draft.md").write_text(result["ombudsman_draft"])
    from haq import seal
    src = Path(result.get("inputs_dir") or "")
    seal.seal(d, list(src.iterdir()) if src.is_dir() else [])
    return d
