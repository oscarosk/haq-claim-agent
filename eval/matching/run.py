"""Bill line -> IRDAI non-payable item, on 62 labelled lines, four ways.

The lines (lines.jsonl) were written and labelled after the thresholds in rules.yaml were set, and were not used
to change them. 39 are IRDAI items (List I-IV of the 2019 circular), 23 are ordinary payable charges.

Arms
  haq            keyword heads first, then bge-m3 top 8 + Qwen3-Reranker-4B with the accept / margin / ask rule
  no_keywords    the same matcher on every line, without the keyword heads
  embed_only     bge-m3 top-1 cosine, no reranker (threshold 0.55)
  string         difflib ratio against the item names, top-1 (threshold 0.5)

Scored: right (right item, or payable called payable), asked, and the two costly errors:
  'wrongly non-payable' (a payable charge called an IRDAI item: Haq would agree with a wrong deduction) and
  'missed / wrong item' (an IRDAI item called payable, or the wrong item: Haq would claim what is not owed).
"""
import json
import sys
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv  # noqa: E402
load_dotenv(ROOT / ".env")
from haq import match  # noqa: E402
from haq.pipeline import classify_line  # noqa: E402
from haq.rules import Head  # noqa: E402

HERE = Path(__file__).parent
ROWS = [json.loads(l) for l in (HERE / "lines.jsonl").open()]
ITEMS = match.items()
KEYS = [f"{it['list']}-{it['number']}" for it in ITEMS]


def haq(line):
    head, how, m = classify_line(line)
    if head == Head.NON_MEDICAL and m.decision == "match":
        return m.best.key
    return "ASK" if m.decision == "ask" else "PAYABLE"


def no_keywords(line):
    m = match.match_line(line)
    return m.best.key if m.decision == "match" else "ASK" if m.decision == "ask" else "PAYABLE"


def embed_only(line, tau=0.55):
    s = match._item_vectors() @ match._embed_query(line)
    j = int(np.argmax(s))
    return KEYS[j] if s[j] >= tau else "PAYABLE"


def string(line, tau=0.5):
    sc = [SequenceMatcher(None, line.lower(), it["item"].lower()).ratio() for it in ITEMS]
    j = int(np.argmax(sc))
    return KEYS[j] if sc[j] >= tau else "PAYABLE"


ARMS = {"haq": haq, "no_keywords": no_keywords, "embed_only": embed_only, "string": string}
res = {a: [] for a in ARMS}
for r in ROWS:
    for a, f in ARMS.items():
        res[a].append(f(r["line"]))

out = ["# Bill line → IRDAI non-payable item (62 labelled lines)", "",
       "39 lines are IRDAI items, 23 are ordinary payable charges. Lines written after thresholds were frozen.", "",
       "| Arm | Right | Asked | Payable called non-payable | IRDAI item missed or wrong |", "|---|---|---|---|---|"]
detail = {}
for a in ARMS:
    right = asked = wrong_np = missed = 0
    for r, p in zip(ROWS, res[a]):
        payable = r["ok"] == ["PAYABLE"]
        if p == "ASK":
            asked += 1
        elif p in r["ok"]:
            right += 1
        elif payable:
            wrong_np += 1
        else:
            missed += 1
        if p not in r["ok"]:
            detail.setdefault(a, []).append(f"{r['line']} → {p} (want {'/'.join(r['ok'])})")
    out.append(f"| {a} | {right}/62 | {asked} | {wrong_np} | {missed} |")
out += ["", "## Where each arm went wrong", ""]
for a in ARMS:
    out.append(f"**{a}**: " + ("; ".join(detail.get(a, [])) or "none"))
    out.append("")
(HERE / "RESULTS.md").write_text("\n".join(out) + "\n")
(HERE / "predictions.json").write_text(json.dumps({"rows": ROWS, "predictions": res}, indent=1, ensure_ascii=False))
print("\n".join(out))
