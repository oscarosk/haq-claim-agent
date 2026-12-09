"""When a guard verdict of 'Controversial: PII' may still go to the family (it still waits for approval)."""
from haq.messages import own_claim_only

V = "Safety: Controversial\nCategories: PII\nRefusal: No"


def test_family_own_claim_passes():
    assert own_claim_only(V, "बीमा कंपनी ने 1,58,000 रुपये के बिल में से 1,06,400 रुपये दिए।", "family")


def test_identity_numbers_or_other_categories_are_held():
    assert not own_claim_only(V, "Aadhaar 4521 7789 3310", "family")
    assert not own_claim_only(V, "call 9876543210", "family")
    assert not own_claim_only(V, "write to a.b@example.com", "family")
    assert not own_claim_only("Safety: Controversial\nCategories: PII, Non-violent Illegal Acts", "text", "family")
    assert not own_claim_only("Safety: Unsafe\nCategories: PII", "text", "family")
    assert not own_claim_only(V, "text", "insurer")
