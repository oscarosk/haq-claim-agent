"""Every outgoing message is held when a check fails. SIE calls are stubbed so this runs offline."""

import pytest

from haq import messages as m

EN = "The insurer paid Rs 1,06,400 of the Rs 1,58,000 bill. You can ask for Rs 11,495 back."
GOOD_HI = "बीमा कंपनी ने 1,58,000 रुपये के बिल में से 1,06,400 रुपये दिए। आप 11,495 रुपये वापस माँग सकते हैं।"


@pytest.fixture
def stub(monkeypatch):
    def set_(text=GOOD_HI, sim=0.93, guard="Safety: Safe\nCategories: None"):
        monkeypatch.setattr(m, "translate", lambda e, l: text)
        monkeypatch.setattr(m, "back_similarity", lambda e, t, l: sim)
        monkeypatch.setattr(m, "guard", lambda t, c="": guard)
    return set_


def test_a_clean_message_waits_for_approval(stub):
    stub()
    msg = m.compose("family", EN, "hi")
    assert msg.status == "pending_approval" and not msg.hold_reasons


def test_a_changed_number_is_held(stub):
    stub(text=GOOD_HI.replace("11,495", "14,495"))
    msg = m.compose("family", EN, "hi")
    assert msg.status == "held" and "numbers" in msg.hold_reasons[0]


def test_a_dropped_number_is_held(stub):
    stub(text="बीमा कंपनी ने 1,58,000 रुपये के बिल में से 1,06,400 रुपये दिए।")
    assert m.compose("family", EN, "hi").status == "held"


def test_drifted_meaning_is_held(stub):
    stub(sim=0.69)        # what a flipped verdict scored on the real models
    msg = m.compose("family", EN, "hi")
    assert msg.status == "held" and "Back-translation" in msg.hold_reasons[0]


def test_an_unsafe_guard_verdict_is_held(stub):
    stub(guard="Safety: Unsafe\nCategories: PII")
    msg = m.compose("family", EN, "hi")
    assert msg.status == "held" and "Guard" in msg.hold_reasons[0]


def test_a_controversial_guard_verdict_is_held(stub):
    stub(guard="Safety: Controversial\nCategories: Non-violent Illegal Acts")
    assert m.compose("family", EN, "hi").status == "held"
