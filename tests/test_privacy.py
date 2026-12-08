from haq import sie


class FakeClient:
    def encode(self, model, *a, **k):
        return {"items": [{"dense": [1.0]}], "credits_charged": 0}


def test_live_documents_are_not_written_to_the_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(sie, "CACHE", tmp_path)
    monkeypatch.setattr(sie, "client", lambda: FakeClient())
    monkeypatch.delenv("HAQ_NO_CACHE", raising=False)
    sie.WRITE_CACHE = False
    try:
        sie.call("encode", "BAAI/bge-m3", ["a private bill line"])
    finally:
        sie.WRITE_CACHE = True
    assert list(tmp_path.iterdir()) == []
    sie.call("encode", "BAAI/bge-m3", ["a sample claim line"])
    assert len(list(tmp_path.iterdir())) == 1
