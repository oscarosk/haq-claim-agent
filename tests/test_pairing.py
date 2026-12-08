from haq.pipeline import _pair, merged_rows

BILL = [{"description": "Pharmacy (see itemised pharmacy bill)", "amount": 9000},
        {"description": "Medical consumables", "amount": 6000},
        {"description": "Laboratory and radiology", "amount": 7000}]


def test_a_merged_row_is_not_paired_by_name():
    rows = [{"description": "Pharmacy and consumables", "claimed": 15000, "approved": 10000},
            {"description": "Laboratory and radiology", "claimed": 7000, "approved": 4667}]
    pairs = _pair(BILL, rows)
    assert set(pairs) == {2}                      # only the lab line; consumables is NOT paired to the merged row
    notes = merged_rows(BILL, rows, pairs)
    assert len(notes) == 1 and "merges" in notes[0]


def test_a_row_naming_two_heads_never_pairs_with_one_line():
    from haq.pipeline import _pair
    bill = [{"description": "Medical consumables", "amount": 15000}, {"description": "Laboratory and radiology", "amount": 7000}]
    letter = [{"description": "Pharmacy and consumables", "claimed": 15000, "approved": 10000},
              {"description": "Laboratory and radiology", "claimed": 7000, "approved": 4667}]
    p = _pair(bill, letter)
    assert 0 not in p and p[1]["description"] == "Laboratory and radiology"
