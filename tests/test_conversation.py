"""Conversation routing that does not depend on a model: option picking, the intent floor, closing a case."""
from datetime import date

import pytest

from haq import conversation as cv
from haq.messages import OutMessage

LINES = [{"line_id": "L5", "description": "Pharmacy (see itemised pharmacy bill)", "billed": 18300, "insurer_paid": 12200,
          "policy_payable": 18300, "verdict": "wrong", "at_stake": 6100, "reasons": []},
         {"line_id": "L6", "description": "Medical consumables", "billed": 6000, "insurer_paid": 4000,
          "policy_payable": 6000, "verdict": "wrong", "at_stake": 2000, "reasons": []},
         {"line_id": "L3", "description": "Operation theatre charges", "billed": 20000, "insurer_paid": 13333,
          "policy_payable": 13333, "verdict": "correct", "at_stake": 0, "reasons": []}]
RESULT = {"audit": {"lines": LINES, "recoverable_from_insurer": 11495}, "classification": [], "policy": {}, "messages": []}


@pytest.mark.parametrize("text,want", [("(a) वाला", 0), ("a wala, dawai", 0), ("पहला वाला", 0), ("दूसरा", 1),
                                       ("(b)", 1), ("मुझे याद नहीं", None), ("a या b पता नहीं", None)])
def test_picked(text, want):
    assert cv._picked(text, 2) == want


@pytest.fixture
def offline(monkeypatch):
    def set_(intent, score):
        monkeypatch.setattr(cv, "detect_intent", lambda t: (intent, score, 0.5))
        monkeypatch.setattr(cv, "compose", lambda to, en, lang, context="": OutMessage(to=to, language=lang, english=en, text=en))
    return set_


def test_a_low_intent_score_goes_to_a_person(offline):
    offline("policy_question", 0.03)
    t = cv.handle("x", "भैया आपका नंबर क्या है", RESULT, date(2026, 12, 7), {})
    assert t.intent == "out_of_scope" and t.action == "handed_to_person"


def test_an_answer_resolves_the_open_question(offline):
    offline("asks_about_bill_items", 0.97)        # the model's guess is overridden by the open question
    t = cv.handle("x", "(a) वाला", RESULT, date(2026, 12, 7), {}, pending={"options": [["L5", "L6"], ["L3", "L6"]]})
    assert t.action == "resolved_reference" and t.facts["lines"] == ["L5", "L6"] and "6,100" in t.reply.english


def test_full_payment_closes_the_case(offline):
    offline("payment_received", 0.99)
    t = cv.handle("x", "पूरे 11,495 रुपये आ गए", RESULT, date(2026, 12, 7), {})
    assert t.action == "case_closed"


def test_a_different_amount_is_checked_not_closed(offline):
    offline("payment_received", 0.99)
    t = cv.handle("x", "9,000 रुपये आए हैं", RESULT, date(2026, 12, 7), {})
    assert t.action == "payment_mismatch"


def test_medical_questions_go_to_the_doctor(offline):
    offline("medical_question", 0.98)
    assert cv.handle("x", "कौन सी दवाई दूँ", RESULT, date(2026, 12, 7), {}).action == "redirected_to_doctor"
