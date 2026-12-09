"""One SIE client for the whole agent, with a ledger of every call.

Every call is recorded (model, operation, seconds, credits) so each run can report
exactly which small models did the work and what it cost.
"""

from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from sie_sdk import SIEClient

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

WAIT_S = 540  # cold starts can take minutes


@dataclass
class Call:
    model: str
    op: str
    seconds: float
    credits: float | None
    ok: bool
    note: str = ""
    cached: bool = False
    note_credits: float = 0.0   # credits the original (uncached) call cost


@dataclass
class Ledger:
    calls: list[Call] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add(self, call: Call) -> None:
        with self._lock:
            self.calls.append(call)

    def summary(self) -> dict[str, Any]:
        by: dict[str, dict[str, float]] = {}
        for c in self.calls:
            row = by.setdefault(c.model, {"calls": 0, "cached": 0, "credits": 0.0, "seconds": 0.0, "failed": 0})
            row["calls"] += 1
            row["cached"] += 1 if c.cached else 0
            row["credits"] += c.credits or 0
            row["seconds"] += c.seconds
            row["failed"] += 0 if c.ok else 1
        return {"total_calls": len(self.calls),
                "cached_calls": sum(1 for c in self.calls if c.cached),
                "credits_if_uncached": round(sum((c.credits or 0) for c in self.calls if not c.cached)
                                             + sum(c.note_credits for c in self.calls if c.cached), 2),
                "total_credits": round(sum(c.credits or 0 for c in self.calls), 2),
                "by_model": {k: {kk: round(vv, 2) for kk, vv in v.items()} for k, v in by.items()}}


LEDGER = Ledger()
_client: SIEClient | None = None


def client() -> SIEClient:
    global _client
    if _client is None:
        key = os.environ.get("SIE_API_KEY", "").strip()
        if not key:
            raise RuntimeError("This step needs a live SIE call and SIE_API_KEY is not set. Put a key from console.superlinked.com "
                               "in .env, or run the eight demo cases, which replay the recorded SIE responses without a key.")
        _client = SIEClient(os.environ.get("SIE_BASE_URL", "https://api.superlinked.com"), api_key=key)
    return _client


def _plain(x: Any) -> Any:
    """JSON-safe copy of a response (numpy arrays become lists)."""
    def default(o: Any) -> Any:
        if hasattr(o, "tolist"):
            return o.tolist()
        return getattr(o, "__dict__", str(o))
    return json.loads(json.dumps(x, default=default))


def _credits(r: Any) -> float | None:
    try:
        req = r.get("request") or {}
        v = req.get("credits_debited_decimal") or req.get("credits_debited")
        if v is None:
            v = (r.get("usage") or {}).get("credits_charged")
        return float(v) if v is not None else None
    except Exception:
        return None


CACHE = Path(__file__).resolve().parents[1] / ".cache" / "sie"


def _key(op: str, model: str, args: Any, kwargs: Any, pixels: bool = True) -> str:
    """The cache key of a request. A PNG is keyed by its pixels, not its bytes: the same image compresses to
    different bytes under different zlib builds, which made cached photo readings miss on other machines."""
    import hashlib

    def default(o: Any) -> Any:
        if isinstance(o, (bytes, bytearray)):
            if pixels and bytes(o[:8]) == b"\x89PNG\r\n\x1a\n":
                import io

                from PIL import Image
                im = Image.open(io.BytesIO(o))
                return "png:" + hashlib.sha256(f"{im.mode}{im.size}".encode() + im.tobytes()).hexdigest()
            return hashlib.sha256(o).hexdigest()
        if hasattr(o, "tolist"):
            return o.tolist()
        return str(o)
    blob = json.dumps([op, model, args, {k: v for k, v in kwargs.items() if k != "provision_timeout_s"}],
                      default=default, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()


REPLAY = Path(__file__).resolve().parents[1] / "data" / "sie_replay.jsonl.gz"
_REPLAY: dict | None = None


def _replay() -> dict:
    """SIE responses recorded in the committed demo run (data/sie_replay.jsonl.gz), keyed like the cache."""
    global _REPLAY
    if _REPLAY is None:
        import gzip
        _REPLAY = {}
        if REPLAY.exists() and os.environ.get("HAQ_NO_REPLAY") != "1":
            with gzip.open(REPLAY, "rt", encoding="utf-8") as f:
                for line in f:
                    e = json.loads(line)
                    _REPLAY[e.pop("key")] = e
    return _REPLAY


WRITE_CACHE = True   # the live app turns this off while it runs someone's own documents, so nothing of theirs is kept


def call(op: str, model: str, *args: Any, use_cache: bool = True, **kwargs: Any) -> Any:
    """Run one SIE operation (encode, score, extract, generate, chat_completions) and log it.

    Identical requests are served from a SHA-256-keyed disk cache (.cache/sie), so a rerun of
    the same inputs costs no credits; the ledger marks those calls as cached.
    """
    kwargs.setdefault("provision_timeout_s", WAIT_S)
    if os.environ.get("HAQ_NO_CACHE") == "1":   # live run, e.g. for the demo video
        use_cache = False
    key = _key(op, model, args, kwargs)
    path = CACHE / f"{key}.json"
    if use_cache and not path.exists() and key in _replay():   # the recorded run's responses, so the demo runs without a key
        saved = _replay()[key]
        LEDGER.add(Call(model, op, 0.0, 0.0, True, cached=True, note_credits=saved.get("credits") or 0.0))
        return saved["response"]
    if use_cache and not path.exists():     # entries saved before pixel keys
        old = CACHE / f"{_key(op, model, args, kwargs, pixels=False)}.json"
        if old.exists():
            path = old
            if WRITE_CACHE:
                (CACHE / f"{key}.json").write_text(old.read_text())
                path = CACHE / f"{key}.json"
    if os.environ.get("HAQ_LOG_KEYS"):
        with open(os.environ["HAQ_LOG_KEYS"], "a") as f:
            f.write(path.stem + "\n")
    if use_cache and path.exists():
        saved = json.loads(path.read_text())
        LEDGER.add(Call(model, op, 0.0, 0.0, True, cached=True, note_credits=saved.get("credits") or 0.0))
        return saved["response"]
    fn = getattr(client(), op)
    t = time.time()
    try:
        r = _plain(fn(model, *args, **kwargs))
    except Exception as e:
        LEDGER.add(Call(model, op, round(time.time() - t, 2), None, False, f"{type(e).__name__}: {str(e)[:200]}"))
        raise
    credits = _credits(r) if isinstance(r, dict) else None
    LEDGER.add(Call(model, op, round(time.time() - t, 2), credits, True))
    if use_cache and WRITE_CACHE:
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"op": op, "model": model, "credits": credits, "response": r}, ensure_ascii=False))
    return r
