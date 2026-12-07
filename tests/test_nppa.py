"""NPPA ceiling checks on the demo pharmacy bill. Ceilings are from the 2022 compendium."""

from haq.nppa import check


def test_overcharged_injection():
    r = check("Inj Ceftriaxone 1 g", 10, 185)
    assert r.status == "over" and r.ceiling_per_unit == 59.86


def test_per_ml_price_scaled_to_ampoule():
    r = check("Inj Ondansetron 2 mg/ml (2 ml)", 8, 28)
    assert r.status == "over" and r.ceiling_per_unit == 12.98   # 6.49 per ml x 2 ml


def test_per_tenth_ml_price_within_ceiling():
    # NPPA prices enoxaparin per 0.1 ml: 112.86 x 4 = 451.44 for a 0.4 ml syringe
    r = check("Inj Enoxaparin 40 mg", 5, 450)
    assert r.status == "within" and r.ceiling_per_unit == 451.44


def test_pack_size_must_match():
    r = check("Sodium chloride 0.9% 100 ml", 20, 45)
    assert r.status == "over" and r.ceiling_per_unit == 19.48  # the 100 ml pack, not the 1000 ml one


def test_unscheduled_medicine_has_no_ceiling():
    assert check("Inj Meropenem 1 g", 6, 1650).status == "not_scheduled"


def test_within_ceiling():
    assert check("Tab Paracetamol 650 mg", 30, 2).status == "within"
