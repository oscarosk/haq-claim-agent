"""Claim documents: what the policy wording asks for, what the family has, and what the insurer is asking for.

Two jobs from the Track 1 brief's health-insurance example:
  - flag missing documents before filing (`pre_filing`), and
  - explain an insurer's query letter to the family in their language (`insurer_query`).

Who does what (the split Superlinked's own claims recipes use):
  - Code reads the wording's list of claim documents and its time limit, decides which documents apply to this claim
    (surgery, implant, claim above Rs 1 lakh, accident, death) from facts in the bill and discharge summary, and works out
    the deadline.
  - Small SIE models read each file (GLM-OCR, docling) and say what it is (bge-m3 + Qwen3-Reranker-4B, with a score);
    the same pair matches each item an insurer asks for to the wording's list, or says it is not on it.
  - People: the family gathers the papers and decides what to send. Nothing is sent by Haq.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from sie_sdk.types import Item

from haq import sie
from haq.config import rules as _rules

RERANK = _rules()["models"]["rerank"]

# What each kind of claim document is, in words a reranker can match a file or a request against.
KINDS: dict[str, str] = {
    "claim_form": "Health insurance claim form filled in and signed by the insured person",
    "id_proof": "Photo identity proof of the patient, such as an Aadhaar card, PAN card or passport",
    "admission_advice": "Doctor's prescription or first consultation note advising admission to hospital",
    "hospital_bill": "Hospital final bill with an itemised break-up of room, doctor, OT, pharmacy and other charges",
    "pharmacy_bill": "Pharmacy or chemist bill listing medicines with quantity, rate and amount",
    "payment_receipt": "Receipt from the hospital acknowledging the amount the patient paid",
    "discharge_summary": "Discharge summary with diagnosis, history, treatment given, procedure and condition at discharge",
    "investigation_reports": "Laboratory or radiology test reports: blood tests, X-ray, CT, MRI, ultrasound",
    "ot_notes": "Operation theatre notes or surgeon's certificate describing the operation performed",
    "implant_invoice": "Sticker or invoice of a medical implant used in surgery, with its make and price",
    "mlr_fir": "Medico-legal report (MLC/MLR) or police First Information Report (FIR)",
    "bank_details": "Cancelled cheque or bank account NEFT details for paying the claim",
    "kyc": "KYC documents: identity and address proof of the proposer",
    "legal_heir": "Legal heir or succession certificate",
    "settlement_letter": "Insurance company's claim settlement letter showing amounts claimed, deducted and approved",
    "query_letter": "Insurance company or TPA letter asking for more documents or information before deciding a claim",
}

# Words that tie a line of the wording's list to a kind. The list is short and fixed in IRDAI-standard wordings.
WORDING_KEYS = [
    ("claim_form", r"claim form"), ("id_proof", r"photo identity proof of the patient"),
    ("admission_advice", r"prescription advising admission"), ("hospital_bill", r"original bills"),
    ("payment_receipt", r"payment receipt"), ("discharge_summary", r"discharge summary"),
    ("investigation_reports", r"investigation|diagnostic test"), ("ot_notes", r"ot notes|surgeon'?s certificate"),
    ("implant_invoice", r"implant"), ("mlr_fir", r"medico legal|mlr|fir"), ("bank_details", r"neft|cancelled cheque"),
    ("kyc", r"\bk\s?y\s?c\b"), ("legal_heir", r"legal heir|succession"), ("other", r"any other relevant document"),
]

WHERE = {  # where a family gets each paper, and who to ask
    "claim_form": "the insurer's or TPA's website, or the hospital's insurance desk; you fill it in and sign it",
    "id_proof": "the patient's Aadhaar, PAN card or passport (a self-attested copy)",
    "admission_advice": "the doctor who advised admission (the first consultation note or prescription)",
    "hospital_bill": "the hospital billing counter (the final bill with the itemised break-up, not the summary)",
    "pharmacy_bill": "the hospital pharmacy or the chemist, with the doctor's prescription",
    "payment_receipt": "the hospital billing counter (a receipt for every payment, including the advance)",
    "discharge_summary": "the ward or the hospital's medical records department",
    "investigation_reports": "the hospital laboratory and radiology department (with the doctor's request slips)",
    "ot_notes": "the hospital's medical records department, or a certificate from the surgeon",
    "implant_invoice": "the hospital billing counter or the OT (the sticker from the implant box, or its invoice)",
    "mlr_fir": "the hospital's casualty department (MLC copy) and the police station (FIR copy)",
    "bank_details": "your bank (a cancelled cheque with your name printed, or the passbook's first page)",
    "kyc": "the proposer's Aadhaar and PAN (identity and address proof)",
    "legal_heir": "the tehsildar or court (legal heir or succession certificate)",
}


@dataclass
class Required:
    kind: str
    wording: str              # the wording's own words for this item
    applies: str              # "yes" | "no" | "ask"
    why: str                  # why it applies to this claim, in code-decided terms
    received: str | None = None   # file that is this document
    score: float | None = None


@dataclass
class FileKind:
    file: str
    kind: str | None          # None when no kind is a clear fit
    score: float
    runner_up: str | None
    margin: float


@dataclass
class Checklist:
    deadline_days: int | None
    deadline: str | None
    days_left: int | None
    files: list[FileKind] = field(default_factory=list)
    items: list[Required] = field(default_factory=list)
    clause: str = ""


# --- the wording --------------------------------------------------------------------------------

def wording_list(wording: str) -> list[tuple[str, str]]:
    """(kind, the wording's words) for each item under 'Documents to be submitted'."""
    m = re.search(r"Documents to be submitted:(.*?)(?:\n\s*Note:|\n {0,12}[c-h]\. +[A-Z]|\n\s*\d\.\s+[A-Z])", wording, re.S | re.I)
    if not m:
        return []
    block, items, cur = m.group(1), [], ""
    for line in block.splitlines():
        if re.match(r"^\s*[ivxl]+\.\s+", line, re.I):
            if cur:
                items.append(cur)
            cur = re.sub(r"^\s*[ivxl]+\.\s+", "", line).strip()
        elif cur and line.strip():
            cur += " " + line.strip()
    if cur:
        items.append(cur)
    out = []
    for it in items:
        it = re.sub(r"\s+", " ", it)
        kind = next((k for k, pat in WORDING_KEYS if re.search(pat, it, re.I)), None)
        out.append((kind or "other", it))
    return out


def time_limit(wording: str) -> tuple[int | None, str]:
    """Days after discharge within which a reimbursement claim must be filed, and the wording's sentence."""
    t = re.sub(r"\s+", " ", wording)
    m = re.search(r"Reimbursement of hospitali[sz]ation[^.]*?Within (\w+) days of date of discharge", t, re.I)
    if not m:
        return None, ""
    n = {"seven": 7, "fifteen": 15, "thirty": 30, "fifteen days": 15}.get(m.group(1).lower())
    n = n or (int(m.group(1)) if m.group(1).isdigit() else None)
    condone = re.search(r"(Any delay in notification or submission may be condoned[^.]*\.)", t)
    return n, (condone.group(1) if condone else "")


# --- what a file is -----------------------------------------------------------------------------

def classify(name: str, text: str, kinds: list[str] | None = None) -> FileKind:
    kinds = kinds or list(KINDS)
    r = sie.call("score", RERANK, Item(text=text[:1500]), [Item(text=KINDS[k]) for k in kinds],
                 instruction="Which insurance claim document is this text from?")
    s = sorted(((float(x["score"]), kinds[int(x["item_id"].split("-")[1])]) for x in r["scores"]), reverse=True)
    (s1, k1), (s2, k2) = s[0], s[1]
    clear = s1 >= 0.5 and s1 - s2 >= 0.15
    return FileKind(name, k1 if clear else None, round(s1, 3), k2, round(s1 - s2, 3))


# --- the checklist ------------------------------------------------------------------------------

def _facts(texts: dict[str, str]) -> dict:
    allt = "\n".join(texts.values())
    disc = re.search(r"(?:Date of discharge|Discharged?(?: on)?)\W*(\d{1,2}[/.-]\d{1,2}[/.-]\d{4})", allt, re.I)
    total = None
    for t in texts.values():
        m = re.search(r"^\W*Total\W*?([\d,]{4,})", t, re.I | re.M)
        if m:
            total = max(total or 0, int(m.group(1).replace(",", "")))
    return {
        "discharged": datetime.strptime(re.sub(r"[.-]", "/", disc.group(1)), "%d/%m/%Y").date() if disc else None,
        "billed": total,
        "surgical": bool(re.search(r"operation theatre|\bOT\b|surgeon|procedure:|fixation|ectomy|plasty|surgery", allt, re.I)),
        "implant": bool(re.search(r"implant|prosthesis|stent|\bnail\b|\bplate\b|IOL", allt, re.I)),
        "diagnostics": bool(re.search(r"laborator|radiolog|investigation|x-?ray|\bCT\b|MRI|ultrasound", allt, re.I)),
        "accident": bool(re.search(r"accident|road traffic|\bRTA\b|assault|fall from|fell from|alleged", allt, re.I)),
        "death": bool(re.search(r"\bexpired\b|declared dead|death", allt, re.I)),
    }


def checklist(wording: str, texts: dict[str, str], today: date) -> tuple[Checklist, dict]:
    f = _facts(texts)
    days, condone = time_limit(wording)
    files = [classify(n, t) for n, t in texts.items()]
    have = {}
    for fk in files:
        if fk.kind and (fk.kind not in have or fk.score > have[fk.kind].score):
            have[fk.kind] = fk
    if "pharmacy_bill" in have and "hospital_bill" not in have:
        have["hospital_bill"] = have["pharmacy_bill"]
    rule = {
        "investigation_reports": ("yes", "the bill has laboratory or radiology charges") if f["diagnostics"] else ("no", "no tests were billed"),
        "ot_notes": ("yes", "this was a surgical case") if f["surgical"] else ("no", "not a surgical case"),
        "implant_invoice": ("yes", "the bill has an implant") if f["implant"] else ("no", "no implant was billed"),
        "mlr_fir": ("ask", "the records mention an accident or injury: needed only if an MLC was made or an FIR registered") if f["accident"] else ("no", "no accident mentioned"),
        "kyc": ("yes", f"the claim is above Rs 1 lakh (Rs {f['billed']:,})") if (f["billed"] or 0) > 100000 else ("no", "the claim is not above Rs 1 lakh"),
        "legal_heir": ("yes", "the records say the patient died") if f["death"] else ("no", "not applicable"),
    }
    items = []
    for kind, words in wording_list(wording):
        if kind == "other":
            continue
        applies, why = rule.get(kind, ("yes", "every reimbursement claim"))
        got = have.get(kind)
        items.append(Required(kind, words, applies, why, got.file if got else None, got.score if got else None))
    dl = (f["discharged"] + timedelta(days=days)) if (f["discharged"] and days) else None
    return Checklist(days, dl.isoformat() if dl else None, (dl - today).days if dl else None, files, items, condone), f


def pre_filing(case_dir: Path, wording_path: Path, today: date, family_lang: str = "hi") -> dict:
    """Before the claim is filed: which of the wording's documents the family has, which are missing, and the deadline."""
    from haq.messages import compose
    from haq.pipeline import _jsonable, inr
    from haq.read import read_any
    sie.LEDGER.calls.clear()
    wording = wording_path.read_text()
    texts = {p.name: read_any(p).text for p in sorted((case_dir / "inputs").iterdir())}
    cl, facts = checklist(wording, texts, today)
    # The discharge date sets the deadline, so a second reader (GLiNER2 on SIE) checks code's reading of it.
    from haq import fields
    summary = next((t for t in texts.values() if re.search(r"discharge summary", t, re.I)), "")
    ner = fields.read(summary, f"{case_dir.name}_summary") if summary else {}
    cross = [fields.check("date of discharge", facts["discharged"], fields.discharge_date(ner))] if ner else []
    two_dates = bool(cross and cross[0]["agree"] is False)
    missing = [i for i in cl.items if i.applies == "yes" and not i.received]
    maybe = [i for i in cl.items if i.applies == "ask" and not i.received]
    unclear = [fk.file for fk in cl.files if fk.kind is None]
    when = ""
    if cl.days_left is not None:
        when = (f"The policy asks for the claim within {cl.deadline_days} days of discharge, so by {date.fromisoformat(cl.deadline):%d %B %Y}"
                + (f": {cl.days_left} days from today. " if cl.days_left >= 0 else f". That date has passed; the policy says a delay can be condoned on merit, so file now and give the reason. "))
    names = {"claim_form": "the claim form, filled in and signed", "id_proof": "the patient's photo ID", "admission_advice": "the doctor's note advising admission",
             "hospital_bill": "the final hospital bill with the break-up", "payment_receipt": "the payment receipts", "discharge_summary": "the discharge summary",
             "investigation_reports": "the test reports", "ot_notes": "the operation notes or the surgeon's certificate", "implant_invoice": "the implant sticker or invoice",
             "mlr_fir": "the MLC or FIR copy", "bank_details": "a cancelled cheque", "kyc": "the proposer's ID and address proof", "legal_heir": "the legal heir certificate"}
    if two_dates:
        when = (f"The discharge summary can be read as two different discharge dates ({facts['discharged']:%d %B %Y} and "
                f"{fields.discharge_date(ner):%d %B %Y}). Please confirm the date, because the policy's {cl.deadline_days}-day limit counts from it. ")
    english = (f"I checked the papers you sent against the list in your policy. {when}"
               + (f"Still needed before filing: {', '.join(names[i.kind] for i in missing)}. " if missing else "Everything the policy lists is here. ")
               + (f"Needed only if made: {', '.join(names[i.kind] for i in maybe)}. " if maybe else "")
               + (f"I could not tell what {', '.join(unclear)} is; please tell me. " if unclear else "")
               + "Nothing has been sent to the insurer.")
    msg = compose("family", english, family_lang, context="Can I file my health insurance claim now?")
    return {"case": case_dir.name, "kind": "pre_filing", "today": today.isoformat(), "facts": {k: (v.isoformat() if isinstance(v, date) else v) for k, v in facts.items()},
            "cross_checks": cross, "checklist": _jsonable(cl), "missing": [i.kind for i in missing], "ask": [i.kind for i in maybe], "unclear_files": unclear,
            "messages": _jsonable([msg]), "where_to_get": {i.kind: WHERE[i.kind] for i in missing + maybe},
            "approval": {"status": "waiting_for_family", "items": ["message_1"]}, "sie": sie.LEDGER.summary()}


# --- an insurer's query letter ------------------------------------------------------------------

def requests(text: str) -> list[str]:
    """The items an insurer's query letter asks for: its numbered or bulleted lines."""
    out = []
    for line in text.splitlines():
        m = re.match(r"^\s*(?:[-*•]|\(?\d{1,2}[.)]|\(?[a-h][.)]|[ivx]+[.)])\s+(.{6,})$", line.strip(" |"))
        if m and not re.search(r"^(policy|claim|patient|date)\b", m.group(1), re.I):
            out.append(re.sub(r"\s+", " ", m.group(1)).strip(" |."))
    return out


def insurer_query(case_dir: Path, wording_path: Path, today: date, family_lang: str = "hi") -> dict:
    """Explain each item an insurer's query letter asks for: what it is in the policy's list, where to get it, or that it
    is not on the list (then the wording's 'any other relevant document' line is what the insurer relies on)."""
    from haq.messages import compose
    from haq.pipeline import _jsonable
    from haq.read import read_any
    sie.LEDGER.calls.clear()
    wording = wording_path.read_text()
    texts = {p.name: read_any(p).text for p in sorted((case_dir / "inputs").iterdir())}
    letter = next((n for n in texts if "query" in n), None)
    if letter is None:   # find it by content
        letter = max(texts, key=lambda n: classify(n, texts[n], ["query_letter", "settlement_letter", "hospital_bill", "discharge_summary"]).score
                     if classify(n, texts[n], ["query_letter", "settlement_letter", "hospital_bill", "discharge_summary"]).kind == "query_letter" else 0)
    asked = requests(texts[letter])
    listed = dict(wording_list(wording))
    kinds = [k for k in KINDS if k not in ("settlement_letter", "query_letter")]
    other = next((w for k, w in wording_list(wording) if k == "other"), None)
    have = {fk.kind: fk.file for fk in (classify(n, t) for n, t in texts.items() if n != letter) if fk.kind}
    explained = []
    for a in asked:
        fk = classify(a, a, kinds)
        on_list = fk.kind in listed
        explained.append({"asked": a, "kind": fk.kind, "score": fk.score, "runner_up": fk.runner_up, "margin": fk.margin,
                          "policy_words": listed.get(fk.kind) if fk.kind else None,
                          "on_policy_list": on_list, "already_have": have.get(fk.kind) if fk.kind else None,
                          "where": WHERE.get(fk.kind) if fk.kind else None})
    days = re.search(r"within (\d{1,2}) days", texts[letter], re.I)
    have_it = [e for e in explained if e["kind"] and e["already_have"]]
    listed_ = [e for e in explained if e["kind"] and e["on_policy_list"] and not e["already_have"]]
    other_ = [e for e in explained if not (e["kind"] and e["on_policy_list"]) and not (e["kind"] and e["already_have"])]
    parts = ["The insurer has asked for more papers before it decides your claim."]
    if listed_:
        parts.append("These are on your policy's list of claim documents: "
                     + "; ".join(f'"{e["asked"]}" (get it from {e["where"]})' for e in listed_) + ".")
    if have_it:
        parts.append("You already sent these, so send copies again with the reply: " + "; ".join(f'"{e["asked"]}"' for e in have_it) + ".")
    if other_:
        parts.append("These are not on your policy's list: " + "; ".join(f'"{e["asked"]}"' for e in other_)
                     + ". The policy does let the insurer ask for other relevant documents, so write to it and ask why it needs these for your claim.")
    if days:
        parts.append(f"The letter asks for them within {days.group(1)} days.")
    parts.append("Nothing has been sent; tell me when you have them.")
    english = " ".join(parts)
    msg = compose("family", english, family_lang, context="The insurance company sent this letter, what does it want?")
    return {"case": case_dir.name, "kind": "insurer_query", "today": today.isoformat(), "letter": letter, "requests": explained,
            "reply_within_days": int(days.group(1)) if days else None, "messages": _jsonable([msg]),
            "approval": {"status": "waiting_for_family", "items": ["message_1"]}, "sie": sie.LEDGER.summary()}
