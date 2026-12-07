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
            row = by.setdefault(c.model, {"calls": 0, "credits": 0.0, "seconds": 0.0, "failed": 0})
            row["calls"] += 1
            row["credits"] += c.credits or 0
            row["seconds"] += c.seconds
            row["failed"] += 0 if c.ok else 1
        return {"total_calls": len(self.calls),
                "total_credits": round(sum(c.credits or 0 for c in self.calls), 2),
                "by_model": {k: {kk: round(vv, 2) for kk, vv in v.items()} for k, v in by.items()}}


LEDGER = Ledger()
_client: SIEClient | None = None


def client() -> SIEClient:
    global _client
    if _client is None:
        _client = SIEClient(os.environ.get("SIE_BASE_URL", "https://api.superlinked.com"),
                            api_key=os.environ["SIE_API_KEY"])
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


def call(op: str, model: str, *args: Any, **kwargs: Any) -> Any:
    """Run one SIE operation (encode, score, extract, generate, chat_completions) and log it."""
    kwargs.setdefault("provision_timeout_s", WAIT_S)
    fn = getattr(client(), op)
    t = time.time()
    try:
        r = _plain(fn(model, *args, **kwargs))
    except Exception as e:
        LEDGER.add(Call(model, op, round(time.time() - t, 2), None, False, f"{type(e).__name__}: {str(e)[:200]}"))
        raise
    LEDGER.add(Call(model, op, round(time.time() - t, 2), _credits(r), True))
    return r
