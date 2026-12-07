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
