"""Answer the family's voice notes about a claim already audited by haq.pipeline.

intent   Qwen/Qwen3-Reranker-4B reads the Hindi transcript directly and scores it against one
         description per intent. (Translating first and then classifying lost meaning in our
         tests: "मैं कविता बोल रही हूँ" became "I'm writing a poem".)
act      Python decides what to do; every number comes from the audit, never from a model.
reply    haq.messages: translate, check numbers, guard. Anything that commits money waits for approval.
"""

from __future__ import annotations

import re

from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import combinations

from sie_sdk.types import Item

from haq import sie
from haq.hindi_numbers import parse_amounts
from haq.messages import OutMessage, compose, inr

from haq.config import rules as _rules

RERANK = _rules()["models"]["rerank"]
WAIT = _rules()["escalation"]["insurer_grievance_wait_days"]

INTENTS = {
    "report_short_settlement": "the family says the insurer paid less than the bill and asks if that is right",
    "asks_about_deduction": "the family asks about one deduction but is unsure which bill item or amount it was",
    "asks_about_bill_items": "the family names specific bill items and asks whether they should have been paid",
    "policy_question": "the family asks what the policy allows, such as limits or rules",
    "wants_escalation": "the family wants to complain to the ombudsman or escalate the complaint",
    "insurer_asked_documents": "the insurer asked for documents and the family asks what they are",
    "approves_draft": "the family approves a letter or draft and says to send it",
    "payment_received": "the family says the insurer has now paid or credited the money",
    "medical_question": "the family asks about the patient's health, symptoms, or which medicine to take",
    "answers_question": "the family answers a question by choosing an option such as (a) or (b), or saying which one they meant",
}
INTENT_MIN = _rules()["conversation"]["intent_min_score"]

# Documents insurers commonly ask for, in plain words, and where the family gets them.
DOCUMENTS = {
    "indoor case papers": ("the hospital's day-by-day treatment record for the stay (doctor's notes, medicines given, "
                           "nursing charts)", "the hospital's medical records department"),
    "discharge summary signed by the doctor": ("the discharge summary with the treating doctor's signature and stamp",
                                               "the treating doctor or the hospital's billing desk"),
    "investigation reports": ("the reports of tests done during the stay, such as blood tests and X-rays",
                              "the hospital laboratory and radiology department"),
    "pharmacy bills with prescriptions": ("each medicine bill with the doctor's prescription it was bought for",
                                         "the hospital pharmacy"),
}


@dataclass
class Turn:
    file: str
    transcript: str
    intent: str
    intent_score: float
    intent_gap: float
    action: str
    facts: dict = field(default_factory=dict)
    reply: OutMessage | None = None


def detect_intent(transcript: str) -> tuple[str, float, float]:
    keys = list(INTENTS)
    r = sie.call("score", RERANK, Item(text=transcript), [Item(text=INTENTS[k]) for k in keys],
                 instruction="Which description matches what this Hindi/Hinglish voice note from a family is asking for?")
    top = sorted(r["scores"], key=lambda s: -s["score"])
    best = keys[int(top[0]["item_id"].split("-")[1])]
    return best, round(float(top[0]["score"]), 4), round(float(top[0]["score"] - top[1]["score"]), 4)


def _label(line: dict) -> str:
    return line["description"].split("(")[0].strip()


def mentioned_lines(transcript: str, audit_lines: list[dict], floor: float = 0.3) -> list[dict]:
    """Bill lines the voice note talks about ("दवाई" -> pharmacy), scored by the reranker on the Hindi itself."""
    r = sie.call("score", RERANK, Item(text=transcript), [Item(text=l["description"]) for l in audit_lines],
                 instruction="Does the voice note talk about this hospital bill item?")
    keep = [audit_lines[int(x["item_id"].split("-")[1])] for x in r["scores"] if x["score"] >= floor]
    return keep


def resolve_reference(transcript: str, audit_lines: list[dict]) -> list[dict]:
    """Which audit lines (or pair of lines) could the family mean? Matched on the items they name and
    the amounts they say aloud; pairs are only formed from items they named."""
    amounts = [a for a in parse_amounts(transcript) if (a.high or 0) >= 500]
    named = mentioned_lines(transcript, audit_lines)
    pool = named or audit_lines
    deducted = [l for l in pool if l["insurer_paid"] is not None and l["billed"] - l["insurer_paid"] > 0]
    options: list[dict] = []
    for a in amounts:
        lo, hi = (a.low, a.high) if a.is_range else (a.value * 0.97, a.value * 1.03)
        for l in audit_lines:  # said the billed amount ("चौबीस सौ" for the ₹2,400 line)
            if not a.is_range and lo <= l["billed"] <= hi:
                options.append({"lines": [l], "cut": l["billed"] - (l["insurer_paid"] or 0), "said": a.text})
        for n in (1, 2):      # said the amount cut, alone or two lines together ("आठ-नौ हज़ार")
            for combo in combinations(deducted, n):
                cut = sum(l["billed"] - l["insurer_paid"] for l in combo)
                if lo <= cut <= hi:
                    options.append({"lines": list(combo), "cut": cut, "said": a.text})
    seen, unique = set(), []
    for o in options:
        k = tuple(sorted(l["line_id"] for l in o["lines"]))
        if k not in seen:
            seen.add(k)
            unique.append(o)
    return unique


def _picked(transcript: str, n: int) -> int | None:
    """Which option the family chose: "(a)", "a वाला", "पहला", "first"... None if it is not clear."""
    t = transcript.lower()
    marks = [(r"\(?\ba\b\)?|पहला|पहले|first|ए वाला", 0), (r"\(?\bb\b\)?|दूसरा|दूसरे|second|बी वाला", 1),
             (r"\(?\bc\b\)?|तीसरा|third", 2), (r"\(?\bd\b\)?|चौथा|fourth", 3)]
    hits = {i for pat, i in marks if i < n and re.search(pat, t)}
    return hits.pop() if len(hits) == 1 else None


def handle(file: str, transcript: str, result: dict, today: date, case: dict, pending: dict | None = None) -> Turn:
    """One family message -> one action and one reply that waits for approval.

    `pending` is the facts of an earlier clarifying question ({"options": [[line ids], ...]}), so an answer
    such as "(a) वाला" can be resolved."""
    intent, score, gap = detect_intent(transcript)
    lines = result["audit"]["lines"]
    t = Turn(file, transcript, intent, score, gap, action="")
    if pending and pending.get("options") and _picked(transcript, len(pending["options"])) is not None:
        intent = "answers_question"        # a reply that picks an option answers the open question, whatever else it says
    elif score < INTENT_MIN:
        intent = "out_of_scope"
    t.intent = intent

    if intent == "out_of_scope":
        english = ("I can only help with the insurance claim, and I am not sure what you need here. "
                   "I have passed your message to the person handling your claim, who will reply to you.")
        t.action, t.facts = "handed_to_person", {"intent_score": score, "floor": INTENT_MIN}

    elif intent == "medical_question":
        english = ("I cannot advise on symptoms or medicines. Please call the treating doctor or the hospital today. "
                   "If it feels urgent, go to the nearest emergency department.")
        t.action = "redirected_to_doctor"

    elif intent == "answers_question":
        opts = (pending or {}).get("options") or []
        i = _picked(transcript, len(opts))
        if not opts or i is None:
            english = "Sorry, I could not tell which option you chose. Please reply with (a) or (b)."
            t.action, t.facts = "asked_again", {"options": opts}
        else:
            chosen = [l for l in lines if l["line_id"] in opts[i]]
            parts = []
            for l in chosen:
                if l["verdict"] == "wrong":
                    parts.append(f"{_label(l)}: Rs {inr(l['at_stake'])} was cut wrongly, and it is already in the letter to the insurer.")
                elif l["verdict"] == "correct":
                    parts.append(f"{_label(l)}: this deduction follows your policy.")
                else:
                    parts.append(f"{_label(l)}: the insurer's letter does not show this line, so I have asked them for it.")
            english = "Thank you. " + " ".join(parts)
            t.action, t.facts = "resolved_reference", {"chose": chr(97 + i), "lines": opts[i]}

    elif intent == "payment_received":
        said = [a.value for a in parse_amounts(transcript) if a.value]
        due = result["audit"]["recoverable_from_insurer"]
        if due and due in said:
            english = (f"Good news. Rs {inr(due)} is the full amount we asked for, so this claim is closed. "
                       f"Please check that your bank statement shows it.")
            t.action, t.facts = "case_closed", {"received": due}
        elif said:
            english = (f"Thank you. You mentioned Rs {inr(said[0])}, but the amount we asked for is Rs {inr(due)}. "
                       f"Please send a photo of the insurer's payment message so I can check it.")
            t.action, t.facts = "payment_mismatch", {"said": said[0], "due": due}
        else:
            english = (f"Thank you. Please send a photo of the insurer's payment message so I can check it against "
                       f"the Rs {inr(due)} we asked for.")
            t.action, t.facts = "asked_for_payment_proof", {"due": due}

    elif intent in ("asks_about_deduction", "asks_about_bill_items"):
        opts = resolve_reference(transcript, lines)
        said_billed = [o for o in opts if len(o["lines"]) == 1 and o["said"] and o["lines"][0]["billed"] in
                       [a.value for a in parse_amounts(transcript)]]
        if said_billed and len(said_billed) == len({o["said"] for o in opts}):
            # Each amount said names exactly one bill line: explain each.
            parts = []
            irdai = {c["line"]: c for c in result["classification"]}
            for o in said_billed:
                l = o["lines"][0]
                verdict = "was correct" if l["verdict"] == "correct" else "was not correct"
                c = irdai.get(l["line_id"], {})
                if c.get("irdai_decision") == "match" and c.get("irdai_top"):
                    key = c["irdai_top"][0]["key"].split("-")
                    why = f"It is on IRDAI's official list of items insurers do not pay separately (List {key[0]}, item {key[1]})."
                else:
                    why = (l["reasons"][0] + ".") if l["reasons"] else ""
                parts.append(f"{_label(l)} (Rs {inr(l['billed'])}): the deduction {verdict}. {why}")
            english = " ".join(parts) + " If the hospital can list what the kit contained, we can ask again for the medical items in it."
            t.action, t.facts = "explained_items", {"lines": [o["lines"][0]["line_id"] for o in said_billed]}
        elif len(opts) > 1 or not opts:
            # Ambiguous: ask instead of guessing.
            choices = "; ".join(f"({chr(97 + i)}) {' and '.join(_label(l) for l in o['lines'])}: Rs {inr(o['cut'])} cut"
                                for i, o in enumerate(opts[:4])) or "none of the cuts in the letter match that amount"
            english = (f"I want to be sure which deduction you mean, so I won't guess. The letter shows these cuts close to what you said: "
                       f"{choices}. Which one is it?")
            t.action, t.facts = "asked_clarifying_question", {"options": [[l["line_id"] for l in o["lines"]] for o in opts]}
        else:
            o = opts[0]
            english = f"You mean {' and '.join(_label(l) for l in o['lines'])}: Rs {inr(o['cut'])} was cut."
            t.action, t.facts = "resolved_reference", {"lines": [l["line_id"] for l in o["lines"]]}

    elif intent == "policy_question":
        p = result["policy"]
        excluded = p["proportionate_excluded"]
        meds = "pharmacy" in excluded
        english = (f"Your policy {p['uin']} allows room rent up to 2% of the sum insured, which is Rs {inr(p['room_limit_per_day'])} "
                   f"per day for your Rs {inr(p['sum_insured'])} cover. "
                   + ("Medicines are not reduced by the room-rent rule under this policy, so that part of the deduction is not allowed."
                      if meds else "Under this policy version medicines can be reduced by the room-rent rule."))
        t.action, t.facts = "answered_from_policy", {"room_limit_per_day": p["room_limit_per_day"], "medicines_excluded": meds}

    elif intent == "wants_escalation":
        g = case.get("grievance") or {}
        sent = date.fromisoformat(g["sent_to_insurer"]) if g.get("sent_to_insurer") else None
        if sent is None:
            english = "First the complaint has to go to the insurer. I have the letter ready for you to check."
            t.action = "held_no_grievance_yet"
        else:
            waited = (today - sent).days
            eligible = sent + timedelta(days=WAIT)
            if waited < WAIT and not g.get("reply_received"):
                english = (f"I understand. First, the insurer gets {WAIT} days to answer your complaint. "
                           f"Your complaint went on {sent.strftime('%d %B')}. That was {waited} days ago. "
                           f"If they do not answer, you can go to the Ombudsman from {eligible.strftime('%d %B')}. "
                           f"I will remind you on that day. Going to the Ombudsman is free.")
                t.action, t.facts = "held_by_rule", {"rule": f"insurer_grievance_wait_days={WAIT}", "days_waited": waited,
                                                     "eligible_from": eligible.isoformat()}
            else:
                english = f"The {WAIT}-day wait is over. I can prepare the Ombudsman complaint for you to check."
                t.action, t.facts = "ready_for_ombudsman", {"days_waited": waited}

    elif intent == "insurer_asked_documents":
        keys = list(DOCUMENTS)
        r = sie.call("score", RERANK, Item(text=transcript), [Item(text=k) for k in keys],
                     instruction="Which of these documents does the voice note mention?")
        named = [keys[int(s["item_id"].split("-")[1])] for s in r["scores"] if s["score"] >= 0.5]
        parts = [f"'{k}' means {DOCUMENTS[k][0]}; you can get it from {DOCUMENTS[k][1]}." for k in named]
        english = " ".join(parts) + " Ask for copies with the hospital's stamp, and send them within the time given in the insurer's letter."
        t.action, t.facts = "explained_documents", {"documents": named}

    elif intent == "approves_draft":
        english = "Thank you. I am sending the letter to the insurer's grievance officer now, and I will tell you when they reply."
        t.action, t.facts = "approved_grievance", {"approved_on": today.isoformat()}

    else:  # report_short_settlement
        english = result["messages"][0]["english"]
        t.action = "summarised_audit"

    t.reply = compose("family", english, "hi", context=transcript)
    return t
