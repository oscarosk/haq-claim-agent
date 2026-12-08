from haq import precedent as P


def test_reference_parsing():
    assert P._ref("Complaint No: BNG-G-051-1617-0796 Case of [name] Date of Award: 10.05.2017.") == ("BNG-G-051-1617-0796", "10.05.2017")
    assert P._ref("Complaint Ref. No.AHD-G-049-1617-1080 Award Date: 06/02/2017") == ("AHD-G-049-1617-1080", "06/02/2017")


def test_corpus_only_verified_unique_awards():
    c = P.corpus()
    assert c and all(a["complaint_no"] is None or a["complaint_no"] for a in c)
    nos = [a["complaint_no"] for a in c if a["complaint_no"]]
    assert len(nos) == len(set(nos))
    s = P.stats("excluded_heads")
    assert 0 < s["family_got_money"] <= s["decided"]


def test_cited_outcome_is_word_for_word_in_award():
    for a in P.corpus():
        assert a["outcome"] in a["text"] or " ".join(a["outcome"].split()) in a["text"]


def test_lowest_room_quotes_are_in_the_awards():
    import gzip, json, re
    from pathlib import Path
    text = {json.loads(l)["id"]: re.sub(r"\s+", " ", json.loads(l)["text"])
            for l in gzip.open(Path(__file__).resolve().parents[1] / "eval/ombudsman/awards.jsonl.gz", "rt")}
    for q, case in [("lowest room available in the hospital was for Rs.4,000 per day therefore deductions with reference to the room rent in respect of certain charges do not appear to be justified", "GI/NIA/486/11"),
                    ("the insured is entitled to the reimbursement of the expenses relating to the minimum room rent payable to the insured at the rate of Rs. 1000 per day", "GI/90/IFFCO/11")]:
        hits = [t for t in text.values() if q in t]
        assert hits and case in hits[0]
