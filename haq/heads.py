"""Which rule-head does a bill line belong to? Keywords first, the SIE reranker when unsure.

The head decides how the rules treat the line (room cap, proportionate deduction or not,
non-payable). Obvious lines are classified by keywords, so the result is explainable;
anything else goes to Qwen3-Reranker against one plain-English definition per head.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from sie_sdk.types import Item

from haq import sie
from haq.rules import Head

from haq.config import rules as _rules

RERANK = _rules()["models"]["rerank"]

KEYWORDS: list[tuple[Head, re.Pattern[str]]] = [
    (Head.ICU, re.compile(r"\b([smpnc]icu|icu|iccu|ccu|hdu|intensive care|critical care)\b", re.I)),
    (Head.ROOM, re.compile(r"\b(room|bed charges?|ward charges?|boarding)\b", re.I)),
    (Head.NURSING, re.compile(r"\bnursing\b", re.I)),
    (Head.PROFESSIONAL, re.compile(r"\b(surgeon|anaesthe|anesthe|consultant|doctor|visit|professional)\b", re.I)),
    (Head.OT, re.compile(r"\b(operation theatre|ot charges?|theatre|procedure charges?)\b", re.I)),
    (Head.DIAGNOSTICS, re.compile(r"\b(labs?|laboratory|radiology|x-?rays?|mri|ct scans?|ultrasound|usg|investigations?|pathology|diagnostics?|blood tests?)\b", re.I)),
    (Head.PHARMACY, re.compile(r"\b(pharmacy|medicines?|drugs?|inj|injections?|tab|tablets?|syrup|iv fluids?|saline|ringer|ns \d+|dns|rl)\b", re.I)),
    (Head.CONSUMABLES, re.compile(r"\b(consumables?|disposables?)\b", re.I)),
    (Head.IMPLANTS, re.compile(r"\b(implants?|stent|nail|plate|screw|prosthesis|lens|iol|pacemaker)\b", re.I)),
]

DEFINITIONS: dict[Head, str] = {
    Head.ROOM: "room rent, bed charges, boarding in a hospital room",
    Head.ICU: "intensive care unit charges",
    Head.NURSING: "nursing charges",
    Head.PROFESSIONAL: "fees of surgeons, anaesthetists, consultants or doctors",
    Head.OT: "operation theatre or procedure charges",
    Head.DIAGNOSTICS: "laboratory tests, radiology and other diagnostic investigations",
    Head.PHARMACY: "medicines and drugs",
    Head.CONSUMABLES: "medical consumables used during treatment",
    Head.IMPLANTS: "implants and medical devices placed in the body",
    Head.OTHER: "other hospital charges",
}


@dataclass
class HeadChoice:
    head: Head
    how: str          # "keyword" | "reranker"
    score: float | None


def classify(description: str) -> HeadChoice:
    for head, pat in KEYWORDS:
        if pat.search(description):
            return HeadChoice(head, "keyword", None)
    heads = list(DEFINITIONS)
    r = sie.call("score", RERANK, Item(text=description), [Item(text=DEFINITIONS[h]) for h in heads],
                 instruction="Which kind of hospital charge is this bill line?")
    top = max(r["scores"], key=lambda s: s["score"])
    return HeadChoice(heads[int(top["item_id"].split("-")[1])], "reranker", round(float(top["score"]), 4))
