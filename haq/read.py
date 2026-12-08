"""Read what the family sends, with SIE: photos (OCR), PDFs (docling), voice notes (Whisper).

Each reader returns text plus where it came from; nothing here interprets money.
Call shapes follow Superlinked's cookbook recipes (check_invoice_against_claim,
map_financial_statements_to_template, speech-to-text).
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps
from sie_sdk.types import Item

from haq import sie

from haq.config import rules as _rules

OCR = _rules()["models"]["ocr"]
OCR_FALLBACK = _rules()["models"]["ocr_fallback"]
PDF = _rules()["models"]["pdf"]
SPEECH = _rules()["models"]["speech"]
MAX_EDGE = 2048  # LightOnOCR's recommended longest edge


@dataclass
class Reading:
    source: str          # file name
    kind: str            # "photo" | "pdf" | "voice"
    model: str
    text: str
    variants: dict[str, str] | None = None   # e.g. two Whisper passes


def _png(path: Path, turn: int = 0) -> bytes:
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    if turn:
        im = im.rotate(turn, expand=True)
    im.thumbnail((MAX_EDGE, MAX_EDGE))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def is_landscape(path: Path) -> bool:
    w, h = ImageOps.exif_transpose(Image.open(path)).size
    return w > 1.15 * h


def read_photo(path: Path, model: str | None = None, turn: int = 0) -> Reading:
    """`turn` rotates the photo first (degrees, counter-clockwise), for pages photographed sideways."""
    model = model or OCR
    r = sie.call("extract", model, Item(id=f"ocr/{path.stem}", images=[_png(path, turn)]))
    text = next((e.get("text", "") for e in r.get("entities") or [] if e.get("label") == "markdown"), None)
    if text is None:
        raise RuntimeError(f"{model} replied without a markdown entity for {path.name}")
    return Reading(path.name, "photo", model, text)


def read_pdf(path: Path) -> Reading:
    r = sie.call("extract", PDF, Item(id=path.stem, document={"data": path.read_bytes(), "format": "pdf"}))
    data = r.get("data") or {}
    if "markdown" not in data:
        raise RuntimeError(f"{PDF} replied without data.markdown for {path.name}")
    return Reading(path.name, "pdf", PDF, data["markdown"])


HINDI_HINT = "Transcribe this Hindi audio verbatim in Devanagari script. Keep numbers as spoken."


def read_voice(path: Path) -> Reading:
    """Two Whisper passes: plain, and with a Hindi hint. We keep both, because the hint helps
    pure Hindi but garbled a Hinglish amount in our tests ("दो लाख" -> "2,00,00,00")."""
    fmt = path.suffix.lstrip(".").lower() or "mp3"
    audio = {"data": path.read_bytes(), "format": fmt}
    out: dict[str, str] = {}
    for tag, instr in (("plain", None), ("hindi_hint", HINDI_HINT)):
        r = sie.call("extract", SPEECH, Item(id=f"asr/{path.stem}/{tag}", audio=audio), instruction=instr)
        out[tag] = ((r.get("data") or {}).get("text") or "").strip()
    return Reading(path.name, "voice", SPEECH, out["plain"], variants=out)


def read_any(path: Path) -> Reading:
    ext = path.suffix.lower()
    if ext in (".jpg", ".jpeg", ".png", ".webp"):
        return read_photo(path)
    if ext == ".pdf":
        return read_pdf(path)
    if ext in (".mp3", ".ogg", ".opus", ".m4a", ".wav"):
        return read_voice(path)
    raise ValueError(f"Don't know how to read {path.name}")
