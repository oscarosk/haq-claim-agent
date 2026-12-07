"""Real Insurance Ombudsman awards on the same kind of dispute, to cite in the family's letters.

The awards are the published mediclaim compilations of the Council for Insurance Ombudsmen (eval/ombudsman/), with
names removed. Only awards whose labels were verified word for word are used, and only those where the Ombudsman
directed the insurer to pay. Retrieval is SIE: bge-m3 for candidates, Qwen3-Reranker-4B to order them. The outcome
sentence is quoted exactly as it appears in the award.
"""
from __future__ import annotations

import gzip
import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from sie_sdk.types import Item

from haq import sie
from haq.config import rules as _rules

ROOT = Path(__file__).resolve().parents[1]
AWARDS = ROOT / "eval" / "ombudsman" / "awards.jsonl.gz"
LABELS = ROOT / "eval" / "ombudsman" / "labels.jsonl"
ISSUES = {"excluded_heads": {"proportionate_deduction", "room_rent_cap"}, "room_limit": {"room_rent_cap", "proportionate_deduction"}}
WON = {"complainant_full", "complainant_partial"}


def _ref(text: str) -> tuple[str | None, str | None]:
    no = re.search(r"Complaint\s*(?:Ref\.?\s*)?No\.?\s*:?\s*([A-Z]{2,4}-[A-Z]-\d{2,3}-\d{2,4}-\d{3,5})", text)
    dt = re.search(r"(?:Date of Award|Award Date)\s*:?\s*(\d{1,2}[./]\d{1,2}[./]\d{2,4})", text)
    return (no.group(1) if no else None), (dt.group(1) if dt else None)


@lru_cache(maxsize=1)
def corpus() -> list[dict]:
    if not (AWARDS.exists() and LABELS.exists()):
        return []
    text = {json.loads(l)["id"]: json.loads(l)["text"] for l in gzip.open(AWARDS, "rt")}
    out, seen = [], set()
    for l in LABELS.open():
        r = json.loads(l)
        if not (r.get("valid") and r.get("is_deduction_dispute")) or r["id"] not in text:
            continue
        t = re.sub(r"\s+", " ", text[r["id"]])
        no, dt = _ref(t)
        key = no or r["outcome_quote"]
        if key in seen:          # the compilations repeat some awards
            continue
        seen.add(key)
        out.append({"id": r["id"], "issues": set(r.get("issues") or []), "verdict": r["verdict"], "outcome": r["outcome_quote"],
                    "complaint_no": no, "award_date": dt, "text": t})
    return out


def stats(kind: str) -> dict:
    want = ISSUES.get(kind, set())
    rel = [a for a in corpus() if a["issues"] & want]
    return {"decided": len(rel), "family_got_money": sum(a["verdict"] in WON for a in rel), "issues": sorted(want)}


@lru_cache(maxsize=1)
def _vectors() -> np.ndarray:
    docs = [a["text"][:2500] for a in corpus()]
    v = np.array([x["dense"] for x in sie.call("encode", _rules()["models"]["embed"], [Item(text=d) for d in docs])], dtype=np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def find(kind: str, dispute: str, k: int = 2, floor: float = 0.5) -> list[dict]:
    """Awards where the family won on the same issue, most similar first. `dispute` is a plain description."""
    pool = [i for i, a in enumerate(corpus()) if a["issues"] & ISSUES.get(kind, set()) and a["verdict"] in WON and a["complaint_no"]]
    if not pool:
        return []
    q = np.array(sie.call("encode", _rules()["models"]["embed"], [Item(text=dispute)], is_query=True)[0]["dense"], dtype=np.float32)
    q /= np.linalg.norm(q)
    order = sorted(pool, key=lambda i: -float(_vectors()[i] @ q))[:10]
    r = sie.call("score", _rules()["models"]["rerank"], Item(text=dispute), [Item(text=corpus()[i]["text"][:2000]) for i in order],
                 instruction="Is this Insurance Ombudsman award about the same kind of health-claim deduction dispute?")
    best = sorted(r["scores"], key=lambda s: -s["score"])
    out = []
    for s in best:
        if s["score"] < floor or len(out) >= k:
            break
        a = corpus()[order[int(s["item_id"].split("-")[1])]]
        out.append({"complaint_no": a["complaint_no"], "award_date": a["award_date"], "verdict": a["verdict"],
                    "outcome": a["outcome"], "score": round(float(s["score"]), 3)})
    return out
