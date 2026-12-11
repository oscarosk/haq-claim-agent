"""Haq on Telegram: a family sends the bill photo, the insurer's letter and a voice note in a chat.

The bot runs the same pipeline as the web app and replies with what Haq found, the guarded message in the
family's language and the structured JSON. It never sends anything to an insurer: the letter it attaches is a
draft, and the reply says it waits for approval. It is dormant unless TELEGRAM_BOT_TOKEN is set.

Telegram calls the webhook at /telegram/<secret>, so a sleeping free server wakes up when a message arrives.
"""
from __future__ import annotations

import hashlib
import json
import re
import os
import shutil
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from collections import deque
from datetime import date
from pathlib import Path

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
SECRET = hashlib.sha256(TOKEN.encode()).hexdigest()[:32] if TOKEN else ""
API = f"https://api.telegram.org/bot{TOKEN}"
LANGS = {"hi": "Hindi", "en": "English", "mr": "Marathi", "ta": "Tamil"}
APP = None          # the web app module (set by app.py), for its lock, rate limit and file helpers
CHATS: dict[int, dict] = {}
LOCKS: dict[int, threading.Lock] = {}     # one message at a time per chat, so files land in the order they were sent
RUNS: dict[int, deque] = {}
PER_CHAT_PER_HOUR = int(os.environ.get("HAQ_TG_PER_HOUR", "6"))

HELLO = ("Namaste. I am Haq. I check a health-insurance settlement against your policy.\n\n"
         "Send me, one by one:\n"
         "1. a photo of the hospital bill\n"
         "2. the insurer's settlement letter (PDF or photo)\n"
         "3. if you have it, a photo of the pharmacy bill\n"
         "4. if you like, a voice note saying what worries you\n\n"
         "Then send /check. If your letter does not show the sum insured, send it as a number (for example 300000).\n"
         "I reply in Hindi; send /lang en, /lang mr or /lang ta to change that.\n"
         "Send /sample to see a worked example first (synthetic claim, takes a few seconds).\n\n"
         "Nothing is ever sent to your insurer from here: any letter I draft waits for you or your advisor to approve it. "
         "This is a hackathon demo; please use synthetic or redacted documents.")


def _api(method: str, data: dict | None = None, files: dict | None = None, timeout: int = 60) -> dict:
    if files:
        boundary = "haq" + hashlib.md5(str(time.time()).encode()).hexdigest()
        body = b""
        for k, v in (data or {}).items():
            body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
        for k, (name, blob) in files.items():
            body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{name}\"\r\n"
                     f"Content-Type: application/octet-stream\r\n\r\n").encode() + blob + b"\r\n"
        body += f"--{boundary}--\r\n".encode()
        req = urllib.request.Request(f"{API}/{method}", data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    else:
        req = urllib.request.Request(f"{API}/{method}", data=json.dumps(data or {}).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def say(chat: int, text: str) -> None:
    for i in range(0, len(text), 4000):          # Telegram's limit is 4096 characters a message
        _api("sendMessage", {"chat_id": chat, "text": text[i:i + 4000]})


def _download(file_id: str, dst: Path) -> Path:
    path = _api("getFile", {"file_id": file_id})["result"]["file_path"]
    with urllib.request.urlopen(f"https://api.telegram.org/file/bot{TOKEN}/{urllib.parse.quote(path)}", timeout=60) as r:
        dst.write_bytes(r.read())
    return dst


def _state(chat: int) -> dict:
    s = CHATS.get(chat)
    if not s:
        s = CHATS[chat] = {"lang": "hi", "dir": Path(tempfile.mkdtemp(prefix="haq_tg_")), "bill": None, "letter": None,
                           "pharmacy": None, "voice": None, "si": None}
    return s


def reset(chat: int) -> None:
    s = CHATS.pop(chat, None)
    if s:
        shutil.rmtree(s["dir"], ignore_errors=True)


def _slot_by_name(name: str) -> str | None:
    """A file's own name, when it says what it is, beats the order it arrived in."""
    n = name.lower()
    if "pharm" in n or "medicine" in n or "chemist" in n:
        return "pharmacy"
    if "letter" in n or "settlement" in n:
        return "letter"
    if "bill" in n or "invoice" in n:
        return "bill"
    return None


def _next_ask(s: dict) -> str:
    if not s["bill"]:
        return "Now send a photo of the hospital bill."
    if not s["letter"]:
        return "Now send the insurer's settlement letter (PDF or photo)."
    if not s["pharmacy"] and not s["voice"]:
        return "Send the pharmacy bill photo or a voice note if you have them, or /check to start."
    return "Send /check to start" + ("." if s["voice"] else ", or a voice note first.")


def summary(r: dict) -> str:
    """The reply: what Haq found, in plain words, then the guarded message in the family's language."""
    rs = lambda n: "–" if n is None else "Rs " + APP._indian(n).lstrip("₹")
    a = r.get("audit") or {}
    lines = []
    if a:
        lines.append(f"Bill {rs(a.get('billed'))} · insurer paid {rs(a.get('insurer_paid'))} · the policy allows {rs(a.get('policy_payable'))}.")
        rec = a.get("recoverable_from_insurer") or 0
        lines.append(f"You can ask the insurer for {rs(rec)} more." if rec else "Every deduction follows your policy: nothing to claim back.")
        for l in a.get("lines") or []:
            if l.get("verdict") == "wrong":
                lines.append(f"• {l.get('description')}: {rs(l.get('at_stake'))} cut, which the policy does not allow")
        for q in a.get("questions") or []:
            lines.append(f"? {q}")
    for m in r.get("messages") or []:
        if m.get("status") == "held":
            lines.append("\nThe reply in your language was held by the safety check, so a person will read it before it is sent to you. In English:\n" + m.get("english", ""))
        else:
            lines.append("\n" + m.get("text", ""))
    if r.get("status") == "needs_clearer_photo":
        lines.insert(0, "I could not read the hospital bill reliably, so I have not worked out any amount: I ask rather than guess.")
    if r.get("status") == "needs_sum_insured":
        lines.insert(0, "The letter does not show the policy's sum insured, which sets the room-rent limit, so I have not worked out any amount yet.")
        lines.append("\nSend the sum insured as a number (for example 300000), then /check again.")
    if r.get("status") == "needs_clearer_photo":
        lines.append("\nTip: Telegram shrinks photos. Send the bill again as a file (paperclip → File → the photo), "
                     "or take the photo flat, in good light, with the whole page in view. Send /reset first.")
    if r.get("grievance_draft"):
        lines.append("\nI have drafted the letter to the insurer (attached). It is a draft: nothing is sent until you or your advisor approve it.")
    return "\n".join(lines).strip()


def _send_result(chat: int, r: dict, seconds: float) -> None:
    say(chat, summary(r) + f"\n\n({seconds:.0f} s on Superlinked SIE, {r.get('sie', {}).get('total_credits', 0):.0f} credits)")
    out = {k: r[k] for k in ("status", "unreadable", "audit", "messages", "approval", "claim", "policy", "ocr_route") if k in r}
    _api("sendDocument", {"chat_id": chat, "caption": "The structured result (JSON)"},
         files={"document": ("haq_result.json", json.dumps(out, ensure_ascii=False, indent=1, default=str).encode())})
    if r.get("grievance_draft"):
        _api("sendDocument", {"chat_id": chat, "caption": "Draft letter to the insurer: waiting for approval, not sent"},
             files={"document": ("grievance_draft.md", r["grievance_draft"].encode())})


def _check(chat: int) -> None:
    app = APP
    from haq import sie
    from haq.pipeline import run_case
    s = _state(chat)
    if not (s["bill"] and s["letter"]):
        return say(chat, _next_ask(s))
    q = RUNS.setdefault(chat, deque())
    while q and time.time() - q[0] > 3600:
        q.popleft()
    if len(q) >= PER_CHAT_PER_HOUR or app.DAY["runs"] >= app.PER_DAY:
        return say(chat, "This demo allows a few live checks an hour, to protect its credits. Send /sample to see a worked example.")
    q.append(time.time())
    app.DAY["runs"] += 1
    say(chat, "Reading your documents on Superlinked SIE. This takes one to three minutes.")
    case = s["dir"] / "your_claim"
    inp = case / "inputs"
    inp.mkdir(parents=True, exist_ok=True)
    app._jpg(str(s["bill"]), inp / "hospital_bill_photo.jpg")
    if s["pharmacy"]:
        app._jpg(str(s["pharmacy"]), inp / "pharmacy_bill_photo.jpg")
    app._letter(str(s["letter"]), inp)
    with app.LOCK:
        sie.LEDGER.calls.clear()
        sie.WRITE_CACHE = False      # someone's own medical documents: no model response about them is kept on disk
        t = time.time()
        try:
            r = run_case(case, app.WORDING, date.today(), family_lang=s["lang"], voice_notes=[s["voice"]] if s["voice"] else [],
                         sum_insured_given=s["si"])
        except ValueError as e:
            return say(chat, f"I could not read these documents ({e}). I expect a hospital bill with Particulars and Amount columns, "
                             "and a settlement letter with Claimed and Approved columns. Send /sample to see one.")
        finally:
            sie.WRITE_CACHE = True
    _send_result(chat, r, time.time() - t)
    if r.get("status") != "needs_sum_insured":    # keep the files: the family only has to send one number
        reset(chat)


def _sample(chat: int) -> None:
    app = APP
    from haq import sie
    from haq.pipeline import run_case
    d = app.ROOT / "samples" / "c1_kavita"
    with app.LOCK:
        sie.LEDGER.calls.clear()
        t = time.time()
        r = run_case(d, app.WORDING, date(2026, 12, 7), family_lang="hi", voice_notes=[app.ROOT / "samples/voice/vn1_elevenlabs_pratima.mp3"])
    say(chat, "Sample claim (synthetic): Kavita's father, 5 days in hospital, a photo of the bill, the insurer's letter as a PDF and a Hindi voice note.")
    _send_result(chat, r, time.time() - t)


def handle(update: dict) -> None:
    m = update.get("message") or {}
    chat = (m.get("chat") or {}).get("id")
    if chat is None:
        return
    text = (m.get("text") or "").strip()
    try:
        if text.startswith("/start") or text.startswith("/help"):
            reset(chat)
            return say(chat, HELLO)
        if text.startswith("/lang"):
            code = text.split()[-1].lower()[:2]
            if code in LANGS:
                _state(chat)["lang"] = code
                return say(chat, f"I will reply in {LANGS[code]}.")
            return say(chat, "Send /lang hi, /lang en, /lang mr or /lang ta.")
        if text.startswith("/reset"):
            reset(chat)
            return say(chat, "Cleared. " + _next_ask(_state(chat)))
        if text.startswith("/sample"):
            return _sample(chat)
        if text.startswith("/check"):
            return _check(chat)
        s = _state(chat)
        num = re.fullmatch(r"(?:sum insured|si)?\s*[:=]?\s*(?:rs\.?|₹)?\s*([\d,]{5,})(?:\s*(?:rs|rupees))?", text.lower()) if text else None
        lakh = re.fullmatch(r"(?:sum insured|si)?\s*[:=]?\s*(\d+(?:\.\d+)?)\s*lakhs?", text.lower()) if text else None
        if num or lakh:
            s["si"] = int(num.group(1).replace(",", "")) if num else int(float(lakh.group(1)) * 100000)
            return say(chat, f"Sum insured noted: Rs {APP._indian(s['si']).lstrip('₹') if APP else s['si']}. " + _next_ask(s))
        if m.get("photo"):
            fid = m["photo"][-1]["file_id"]          # the largest size
            slot = "bill" if not s["bill"] else "letter" if not s["letter"] else "pharmacy"
            s[slot] = _download(fid, s["dir"] / f"{slot}.jpg")
            return say(chat, {"bill": "Got the hospital bill.", "letter": "Got the settlement letter.",
                              "pharmacy": "Got the pharmacy bill."}[slot] + " " + _next_ask(s))
        if m.get("document"):
            doc = m["document"]
            pdf = (doc.get("mime_type") == "application/pdf") or doc.get("file_name", "").lower().endswith(".pdf")
            if pdf:
                s["letter"] = _download(doc["file_id"], s["dir"] / "letter.pdf")
                return say(chat, "Got the settlement letter. " + _next_ask(s))
            slot = _slot_by_name(doc.get("file_name", "")) or ("bill" if not s["bill"] else "letter" if not s["letter"] else "pharmacy")
            s[slot] = _download(doc["file_id"], s["dir"] / f"{slot}.jpg")
            return say(chat, {"bill": "Got the hospital bill.", "letter": "Got the settlement letter.",
                              "pharmacy": "Got the pharmacy bill."}[slot] + " " + _next_ask(s))
        if m.get("voice") or m.get("audio"):
            v = m.get("voice") or m.get("audio")
            s["voice"] = _download(v["file_id"], s["dir"] / "voice.ogg")
            return say(chat, "Got your voice note. " + _next_ask(s))
        say(chat, "I read photos, PDFs and voice notes. " + _next_ask(s) + " Send /help for the steps.")
    except Exception as e:   # never let one chat break the webhook
        try:
            say(chat, f"Something went wrong on my side ({type(e).__name__}). Please try again, or send /sample.")
        except Exception:
            pass


def _handle_in_order(update: dict) -> None:
    chat = ((update.get("message") or {}).get("chat") or {}).get("id")
    with LOCKS.setdefault(chat, threading.Lock()):
        handle(update)


def on_update(update: dict) -> None:
    threading.Thread(target=_handle_in_order, args=(update,), daemon=True).start()


def register(app_url: str) -> None:
    """Point Telegram at this server's webhook. Called once at start-up when a token is set."""
    if TOKEN and app_url:
        _api("setWebhook", {"url": f"{app_url.rstrip('/')}/telegram/{SECRET}", "secret_token": SECRET,
                            "allowed_updates": ["message"], "drop_pending_updates": True})
