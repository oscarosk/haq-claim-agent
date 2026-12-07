import base64

from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from haq import seal


def test_seal_detects_edits(tmp_path, monkeypatch):
    k = Ed25519PrivateKey.generate()
    monkeypatch.setenv("HAQ_SEAL_KEY", base64.b64encode(k.private_bytes(s.Encoding.Raw, s.PrivateFormat.Raw, s.NoEncryption())).decode())
    pub = tmp_path / "pub.txt"
    pub.write_text("key: " + base64.b64encode(k.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw)).decode())
    monkeypatch.setattr(seal, "PUBLIC", pub)
    inp, out = tmp_path / "in", tmp_path / "out"
    inp.mkdir(); out.mkdir()
    (inp / "bill.jpg").write_bytes(b"bill")
    (out / "result.json").write_text("{}")
    (out / "grievance_draft.md").write_text("pay Rs 11,495")
    seal.seal(out, [inp / "bill.jpg"])
    assert seal.verify(out, inp) == []
    (out / "grievance_draft.md").write_text("pay Rs 21,495")
    assert seal.verify(out, inp) == ["grievance_draft.md changed"]
    (inp / "bill.jpg").write_bytes(b"other bill")
    assert "input bill.jpg changed" in seal.verify(out, inp)
