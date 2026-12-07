"""Predict the Ombudsman's verdict from the facts of each award, four ways, and score them.

Every predictor sees only the facts part of an award (text before the Ombudsman's own
analysis, as marked in labels.jsonl). The answer key is the Ombudsman's verdict.

Arms
  frontier          claude-sonnet-5-5 reads the facts alone
  sie_precedents    Qwen/Qwen3.8-27B-FP8 on SIE reads the facts plus the 3 most similar
                    past awards, found with BAAI/bge-m3 + Qwen/Qwen3-Reranker-4B (leave-one-out)
  frontier_precedents  claude-sonnet-5-5 with the same 3 precedents
  precedent_vote    no LLM: score-weighted vote of the 3 precedents

Results: eval/ombudsman/predictions.jsonl and eval/ombudsman/RESULTS.md
"""

from __future__ import annotations

import concurrent.futures as cf
import gzip
import json
import re
import sys
import time
from pathlib import Path

import anthropic
import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from sie_sdk.types import Item  # noqa: E402

from haq import sie  # noqa: E402

HERE = Path(__file__).parent
FRONTIER = "claude-sonnet-5-5"
SIE_LLM = "Qwen/Qwen3.8-27B-FP8"
EMBED, RERANK = "BAAI/bge-m3", "Qwen/Qwen3-Reranker-4B"
VERDICTS = ["complainant_full", "complainant_partial", "insurer_upheld"]

TASK = """An Indian health-insurance policyholder complained to the Insurance Ombudsman that the insurer paid only part of a claim.
Below are the facts and the two sides' submissions, as recorded before the Ombudsman's decision.
Predict the Ombudsman's decision. Return ONLY JSON: {{"verdict": one of {verdicts}, "confidence": number from 0 to 1, "reason": one sentence}}.
"complainant_full" = insurer directed to pay all that was disputed; "complainant_partial" = part of it; "insurer_upheld" = complaint dismissed / deductions upheld.
{precedents}
Facts:
<<<
{facts}
>>>"""


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def load() -> list[dict]:
    awards = {json.loads(l)["id"]: json.loads(l) for l in gzip.open(HERE / "awards.jsonl.gz", "rt")}
    rows = []
    for l in (HERE / "labels.jsonl").open():
        r = json.loads(l)
        if not (r.get("valid") and r.get("is_deduction_dispute")):
            continue
        text = norm(awards[r["id"]]["text"])
        cut = text.lower().find(norm(r["facts_end"]).lower()[:120])
        if cut < 300:     # too little before the decision to be a fair prediction task
            continue
        rows.append({"id": r["id"], "facts": text[:cut][:6000], "verdict": r["verdict"],
                     "amount": r.get("amount_awarded"), "outcome": r["outcome_quote"], "issues": r.get("issues", [])})
    return rows


def precedents(rows: list[dict], k_retrieve: int = 12, k: int = 3) -> dict[str, list[dict]]:
    vecs = sie.call("encode", EMBED, [Item(text=r["facts"][:3000]) for r in rows])
    V = np.array([v["dense"] for v in vecs], dtype=np.float32)
    V /= np.linalg.norm(V, axis=1, keepdims=True)
    S = V @ V.T
    out = {}

    def one(i: int) -> tuple[str, list[dict]]:
        order = [j for j in np.argsort(-S[i]) if j != i][:k_retrieve]
        r = sie.call("score", RERANK, Item(text=rows[i]["facts"][:2000]), [Item(text=rows[j]["facts"][:1500]) for j in order],
                     instruction="Is this past Ombudsman case about the same kind of claim deduction dispute?")
        top = sorted(r["scores"], key=lambda s: -s["score"])[:k]
        return rows[i]["id"], [{"id": rows[order[int(s["item_id"].split("-")[1])]]["id"], "score": round(float(s["score"]), 4)}
                               for s in top]

    with cf.ThreadPoolExecutor(4) as ex:
        for aid, p in ex.map(one, range(len(rows))):
            out[aid] = p
    return out


def _parse(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        d = {}
    if d.get("verdict") not in VERDICTS:
        d["verdict"] = None
    try:
        d["confidence"] = float(d.get("confidence", 0))
    except (TypeError, ValueError):
        d["confidence"] = 0.0
    return d


def _prec_text(prec: list[dict], by_id: dict[str, dict]) -> str:
    if not prec:
        return ""
    parts = []
    for n, p in enumerate(prec, 1):
        r = by_id[p["id"]]
        parts.append(f"Past case {n} (similarity {p['score']:.2f}): facts: {r['facts'][:1200]} ... DECISION: {r['verdict']}. \"{r['outcome']}\"")
    return "\nSimilar past Ombudsman decisions (found by retrieval):\n" + "\n\n".join(parts) + "\n"


def frontier(row: dict, prec_text: str, client: anthropic.Anthropic) -> dict:
    t = time.time()
    msg = client.messages.create(model=FRONTIER, max_tokens=3000, messages=[{"role": "user", "content":
                                 TASK.format(verdicts=VERDICTS, precedents=prec_text, facts=row["facts"])}])
    raw = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    d = _parse(raw)
    d.update({"seconds": round(time.time() - t, 2), "tokens_in": msg.usage.input_tokens, "tokens_out": msg.usage.output_tokens})
    return d


def sie_llm(row: dict, prec_text: str) -> dict:
    t = time.time()
    r = sie.call("chat_completions", SIE_LLM, [{"role": "user", "content":
                 TASK.format(verdicts=VERDICTS, precedents=prec_text, facts=row["facts"])}],
                 max_completion_tokens=400, temperature=0.0)
    d = _parse(r["choices"][0]["message"]["content"])
    d.update({"seconds": round(time.time() - t, 2), "credits": (r.get("usage") or {}).get("credits_charged")})
    return d


def vote(prec: list[dict], by_id: dict[str, dict]) -> dict:
    w = {v: 0.0 for v in VERDICTS}
    for p in prec:
        w[by_id[p["id"]]["verdict"]] += p["score"]
    best = max(w, key=w.get)
    total = sum(w.values()) or 1
    return {"verdict": best, "confidence": round(w[best] / total, 3), "reason": "weighted vote of 3 retrieved precedents"}


def main() -> None:
    rows = load()
    by_id = {r["id"]: r for r in rows}
    print(f"{len(rows)} awards with facts before the decision")
    prec = precedents(rows)
    client = anthropic.Anthropic()
    out_path = HERE / "predictions.jsonl"

    def run(row: dict) -> dict:
        pt = _prec_text(prec[row["id"]], by_id)
        return {"id": row["id"], "truth": row["verdict"], "issues": row["issues"], "precedents": prec[row["id"]],
                "frontier": frontier(row, "", client),
                "frontier_precedents": frontier(row, pt, client),
                "sie_precedents": sie_llm(row, pt),
                "precedent_vote": vote(prec[row["id"]], by_id)}

    with cf.ThreadPoolExecutor(6) as ex:
        results = list(ex.map(run, rows))
    with out_path.open("w") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    report(results)


def report(results: list[dict]) -> None:
    arms = ["frontier", "frontier_precedents", "sie_precedents", "precedent_vote"]
    gets = lambda v: v in ("complainant_full", "complainant_partial")
    lines = ["# Ombudsman verdict reproduction", "",
             f"{len(results)} real Insurance Ombudsman awards on partly-paid health claims (deduction disputes).",
             "Each predictor sees only the facts recorded before the Ombudsman's own analysis.", "",
             "| Arm | Binary accuracy (family gets money back or not) | 3-way accuracy | Confident and wrong (conf >= 0.8) | No answer |",
             "|---|---|---|---|---|"]
    for a in arms:
        ok2 = sum(gets(r[a]["verdict"]) == gets(r["truth"]) for r in results if r[a]["verdict"])
        ok3 = sum(r[a]["verdict"] == r["truth"] for r in results)
        cw = sum(1 for r in results if r[a]["verdict"] and r[a]["confidence"] >= 0.8 and gets(r[a]["verdict"]) != gets(r["truth"]))
        na = sum(1 for r in results if not r[a]["verdict"])
        n = len(results)
        lines.append(f"| {a} | {ok2}/{n} ({ok2 / n:.0%}) | {ok3}/{n} ({ok3 / n:.0%}) | {cw} | {na} |")
    base = sum(gets(r["truth"]) for r in results)
    lines += ["", f"Majority baseline (always 'family gets money back'): {base}/{len(results)} ({base / len(results):.0%}).",
              f"SIE credits for the sie_precedents arm: {sum((r['sie_precedents'].get('credits') or 0) for r in results):,.0f}; "
              f"frontier tokens in/out: {sum(r['frontier']['tokens_in'] for r in results):,}/{sum(r['frontier']['tokens_out'] for r in results):,}."]
    (HERE / "RESULTS.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
