from pathlib import Path

from haq import conditions, heads
from haq.rules import Head, half_up

WORDING = (Path(__file__).resolve().parents[1] / "data/reference/policy_wordings/digit_arogya_sanjeevani_GODHLIP24179V022324.txt").read_text()


def test_icu_variants():
    for d in ("SICU charges (2 days @ 9,000)", "MICU charges", "CCU stay", "HDU charges", "Critical care unit"):
        assert next(h for h, p in heads.KEYWORDS if p.search(d)) == Head.ICU, d


def test_half_up():
    assert half_up(2252.5) == 2253 and half_up(17187.5) == 17188 and half_up(182.5) == 183 and half_up(3917.25) == 3917


def test_conditions_read_from_wording():
    c = conditions.read(WORDING)
    assert "Sterilized Gloves Payable" in c["GLOVES"]
    assert "maximum 1 per 24 hrs" in c["URINE BAG"]
    assert "Lumbar Spine" in c["LUMBO SACRAL BELT"]


def test_conditions_checked():
    assert conditions.payable("GLOVES", "Sterile surgical gloves (30 pairs @ 64)", 3, "") is True
    assert conditions.payable("GLOVES", "Examination gloves (2 boxes)", 3, "") is False
    assert conditions.payable("ECG ELECTRODES", "ECG electrodes (5 nos @ 45)", 3, "") is True
    assert conditions.payable("ECG ELECTRODES", "ECG electrodes (12 nos)", 3, "") is False
    assert conditions.payable("URINE BAG", "Urine bag (3 nos @ 120)", 3, "") is True
    assert conditions.payable("URINE BAG", "Urine bag (6 nos)", 3, "") is False
    assert conditions.payable("LUMBO SACRAL BELT", "LS belt - 1 no", 4, "L4-L5 discectomy and fusion") is True
    assert conditions.payable("LUMBO SACRAL BELT", "LS belt - 1 no", 4, "Laparoscopic appendicectomy") is False
