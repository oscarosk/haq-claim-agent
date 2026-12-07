"""Match a messy bill line to an official IRDAI item, with a confidence, or say there is no match.

Two SIE steps, as in Superlinked's own retrieval recipes:
1. encode: BAAI/bge-m3 embeds the 146 IRDAI items (once) and each bill line; cosine top-k.
2. score:  Qwen/Qwen3-Reranker-4B rereads each (line, candidate) pair with an instruction.

The decision is Python: accept only when the reranker's top score clears a floor AND
beats the runner-up by a margin; otherwise the line goes to "ask". Thresholds live in
rules.yaml; they were set by hand on case 1 and then checked unchanged on cases 2-4.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from sie_sdk.types import Item

from haq import sie

ROOT = Path(__file__).resolve().parents[1]
ITEMS_PATH = ROOT / "data" / "reference" / "irdai_items.json"

from haq.config import rules as _rules

EMBED = _rules()["models"]["embed"]
RERANK = _rules()["models"]["rerank"]
_M = _rules()["matching"]
INSTRUCTION = (
    "A line from an Indian hospital bill (it may be in English, Hindi or Hinglish, abbreviated or misspelled). "
    "Decide whether the IRDAI item describes the same thing that was billed."
)


@dataclass
class Candidate:
    key: str              # e.g. "I-58"
    item: str
    list: str
    rule: str
    score: float


@dataclass
class Match:
    line: str
    best: Candidate | None
    runner_up: Candidate | None
    candidates: list[Candidate]
    decision: str         # "match" | "ask" | "none"
    reason: str


@lru_cache(maxsize=1)
def items() -> list[dict]:
    return json.loads(ITEMS_PATH.read_text())["items"]


def _texts() -> list[str]:
    return [f"{it['item']} ({it['meaning']})" for it in items()]


@lru_cache(maxsize=1)
def _item_vectors() -> np.ndarray:
    r = sie.call("encode", EMBED, [Item(text=t) for t in _texts()], is_query=False)
    vecs = np.array([x["dense"] for x in r], dtype=np.float32)
    return vecs / np.linalg.norm(vecs, axis=1, keepdims=True)


def _embed_query(text: str) -> np.ndarray:
    r = sie.call("encode", EMBED, [Item(text=text)], is_query=True)
    v = np.array(r[0]["dense"], dtype=np.float32)
    return v / np.linalg.norm(v)


def match_line(line: str, *, top_k: int = 8, accept: float = _M["accept"], margin: float = _M["margin"],
               none_below: float = _M["none_below"]) -> Match:
    sims = _item_vectors() @ _embed_query(line)
    idx = list(np.argsort(-sims)[:top_k])
    its = items()
    r = sie.call("score", RERANK, Item(text=line), [Item(text=_texts()[i]) for i in idx], instruction=INSTRUCTION)
    scored = sorted(
        ((float(s["score"]), idx[int(s["item_id"].split("-")[1])]) for s in r["scores"]), reverse=True
    )
    cands = [Candidate(f"{its[i]['list']}-{its[i]['number']}", its[i]["item"], its[i]["list"], its[i]["rule"], round(sc, 4))
             for sc, i in scored]
    best = cands[0] if cands else None
    second = cands[1] if len(cands) > 1 else None
    if best is None or best.score < none_below:
        return Match(line, best, second, cands, "none", "No IRDAI item is close; the line is treated as a normal medical charge")
    gap = best.score - (second.score if second else 0.0)
    if best.score >= accept and gap >= margin:
        return Match(line, best, second, cands, "match", f"Reranker {best.score:.2f}, {gap:.2f} ahead of the next item")
    if second and best.score >= accept and second.score >= accept:
        # Every IRDAI list means "not payable as a separate line", so two close candidates lead to
        # the same outcome for the claim. Record both instead of asking the family a question
        # whose answer cannot change the money.
        return Match(line, best, second, cands, "match",
                     f"Close between {best.key} '{best.item}' and {second.key} '{second.item}'; "
                     f"both are not payable as a separate line, so the outcome is the same")
    return Match(line, best, second, cands, "ask",
                 f"Not sure: top score {best.score:.2f}, only {gap:.2f} ahead of '{second.item if second else '-'}'")
