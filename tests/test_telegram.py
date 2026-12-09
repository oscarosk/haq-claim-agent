"""The Telegram channel's flow, with Telegram's API stubbed: which slot each file fills, and the reply's wording."""
import json
import shutil
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "space"))
import telegram_bot as tg  # noqa: E402


def _stub(tmp_path):
    sent = []
    tg._api = lambda m, data=None, files=None, timeout=60: sent.append((m, (data or {}).get("text"))) or {"ok": True}
    tg._download = lambda fid, dst: (shutil.copy(fid, dst), dst)[1]
    from haq.messages import inr
    tg.APP = types.SimpleNamespace(_indian=lambda n: "₹" + inr(n))
    return sent


def test_files_fill_slots_in_order(tmp_path):
    sent = _stub(tmp_path)
    f = tmp_path / "x.jpg"
    f.write_bytes(b"jpg")
    pdf = tmp_path / "l.pdf"
    pdf.write_bytes(b"%PDF")
    up = lambda m: tg.handle({"message": dict(chat={"id": 1}, **m)})
    up({"text": "/start"})
    up({"photo": [{"file_id": str(f)}]})
    up({"document": {"file_id": str(pdf), "mime_type": "application/pdf"}})
    s = tg.CHATS[1]
    assert s["bill"].name == "bill.jpg" and s["letter"].name == "letter.pdf" and s["pharmacy"] is None
    assert "Got the settlement letter" in sent[-1][1]
    up({"text": "/lang ta"})
    assert tg.CHATS[1]["lang"] == "ta"
    tg.reset(1)


def test_summary_says_draft_waits_for_approval():
    tg.APP = types.SimpleNamespace(_indian=lambda n: "₹" + f"{int(n):,}")
    run = sorted(p for p in (ROOT / "runs").iterdir() if (p / "c4_farida" / "result.json").exists())[-1]
    r = json.loads((run / "c4_farida" / "result.json").read_text())
    text = tg.summary(r)
    assert "Rs 18,881" in text and "₹" not in text.split("\n")[0]
    assert "nothing is sent until you or your advisor approve it" in text


def test_file_names_pick_the_slot(tmp_path):
    sent = _stub(tmp_path)
    tg.reset(2)
    up = lambda m: tg.handle({"message": dict(chat={"id": 2}, **m)})
    for name in ("pharmacy_bill_photo.jpg", "hospital_bill_photo.jpg"):
        f = tmp_path / name
        f.write_bytes(b"jpg")
        up({"document": {"file_id": str(f), "file_name": name, "mime_type": "image/jpeg"}})
    s = tg.CHATS[2]
    assert s["pharmacy"].name == "pharmacy.jpg" and s["bill"].name == "bill.jpg" and s["letter"] is None
    assert "Got the hospital bill" in sent[-1][1]
    tg.reset(2)


def test_sum_insured_messages(tmp_path):
    sent = _stub(tmp_path)
    tg.reset(3)
    up = lambda t: tg.handle({"message": {"chat": {"id": 3}, "text": t}})
    up("3,00,000")
    assert tg.CHATS[3]["si"] == 300000 and "Rs 3,00,000" in sent[-1][1]
    up("sum insured 5 lakh")
    assert tg.CHATS[3]["si"] == 500000
    up("hello")
    assert tg.CHATS[3]["si"] == 500000
    tg.reset(3)
