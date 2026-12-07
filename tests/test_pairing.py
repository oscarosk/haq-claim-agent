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
