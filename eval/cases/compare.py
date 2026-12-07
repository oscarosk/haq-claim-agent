"""Three ways to audit the same claim, on the synthetic cases c1-c4, against hand-worked answers.

  haq             SIE reads the documents (LightOnOCR, docling), SIE models classify and match,
                  Python applies the policy rules. (runs haq.pipeline.run_case)
  sie_llm         everything on SIE, but an LLM does the audit: SIE reads the documents, bge-m3 +
                  Qwen3-Reranker pick the 5 most relevant passages of the policy wording, and
                  Qwen/Qwen3.8-27B-FP8 works out what should have been paid.
  frontier        a frontier model alone: the original photos and PDFs plus the full policy wording,
                  asked for the same answer. Run 3 times each for claude-sonnet-5-5, once for claude-opus-5-5.

Scored per case: rupee error on the recoverable amount, and how many bill lines got the right
verdict (wrongly cut vs correct). Writes eval/cases/results.json and eval/cases/RESULTS.md.
"""

from __future__ import annotations

import base64
import concurrent.futures as cf
import json
import re
import sys
import time
from datetime import date
from pathlib import Path

import anthropic
import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from sie_sdk.types import Item  # noqa: E402

from haq import sie  # noqa: E402
from haq.pipeline import run_case  # noqa: E402
from haq.read import read_any  # noqa: E402

HERE = Path(__file__).parent
CASES = ["c1_kavita", "c2_meena", "c3_suresh", "c4_farida"]
WORDING = ROOT / "data" / "reference" / "policy_wordings" / "digit_arogya_sanjeevani_GODHLIP24179V022324.txt"
TODAY = date(2026, 12, 7)
DOCS = ["hospital_bill_photo.jpg", "pharmacy_bill_photo.jpg", "discharge_summary.pdf", "settlement_letter.pdf"]

ASK = """You are auditing an Indian health-insurance claim settlement for the family. The documents are the hospital's
final bill, the pharmacy bill, the discharge summary and the insurer's settlement letter (which shows, per bill line,
what the insurer approved). Using the policy wording, work out for every line of the hospital bill what the policy
says is payable, compare it with what the insurer approved, and work out how much money the family can rightly claim back
from the insurer (the net amount actually owed to them under the policy).
Return ONLY JSON: {"lines": [{"description": str, "billed": int, "insurer_paid": int, "policy_payable": int}], "recoverable": int}"""


def _json(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}


def score(pred: dict, case: dict) -> dict:
    exp = case["expected"]
    wrong_ids = set(exp["wrong_lines"])
    rec = pred.get("recoverable")
    lines = pred.get("lines") or []
    ok = 0
    for b in case["bill"]:
        # find the predicted line by billed amount, then by description words
        cand = [l for l in lines if int(l.get("billed") or -1) == b["amount"]]
        if len(cand) > 1:
            cand = [l for l in cand if b["description"].split()[0].lower() in str(l.get("description", "")).lower()] or cand
        if not cand:
            continue
        l = cand[0]
        try:
            said_wrong = int(l["policy_payable"]) > int(l["insurer_paid"]) + 1
        except (KeyError, TypeError, ValueError):
            continue
        ok += said_wrong == (b["id"] in wrong_ids)
    return {"recoverable": rec, "expected": exp["recoverable"],
            "abs_error": abs(int(rec) - exp["recoverable"]) if isinstance(rec, (int, float)) else None,
            "lines_right": ok, "lines": len(case["bill"])}


def haq_arm(cid: str, case: dict) -> dict:
    t = time.time()
    r = run_case(ROOT / "data" / "cases" / cid, WORDING, TODAY, family_lang=case["family"]["language"])
    a = r["audit"]
    by_billed = [{"description": l["description"], "billed": l["billed"], "insurer_paid": l["insurer_paid"],
                  "policy_payable": l["policy_payable"]} for l in a["lines"]]
    pred = {"lines": by_billed, "recoverable": a["recoverable_from_insurer"]}
    return {**score(pred, case), "seconds": round(time.time() - t, 1), "questions": a["questions"]}


def wording_chunks() -> list[str]:
    text = WORDING.read_text()
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if len(p.strip()) > 80]
    chunks, cur = [], ""
    for p in paras:
        if len(cur) + len(p) > 1200 and cur:
            chunks.append(cur)
            cur = ""
        cur += p + "\n"
    return chunks + ([cur] if cur else [])


def sie_llm_arm(cid: str, case: dict, chunks: list[str], chunk_vecs: np.ndarray) -> dict:
    t = time.time()
    d = ROOT / "data" / "cases" / cid / "inputs"
    docs = {n: read_any(d / n).text for n in DOCS}
    q = "room rent limit, ICU limit, proportionate deduction and its exceptions, non-payable items"
    qv = np.array(sie.call("encode", "BAAI/bge-m3", [Item(text=q)], is_query=True)[0]["dense"], dtype=np.float32)
    order = list(np.argsort(-(chunk_vecs @ (qv / np.linalg.norm(qv))))[:20])
    r = sie.call("score", "Qwen/Qwen3-Reranker-4B", Item(text=q), [Item(text=chunks[i]) for i in order],
                 instruction="Does this policy passage set a limit or deduction rule for hospital bill items?")
    top = [chunks[order[int(s["item_id"].split("-")[1])]] for s in sorted(r["scores"], key=lambda s: -s["score"])[:5]]
    prompt = (ASK + "\n\nPolicy wording (most relevant passages):\n" + "\n---\n".join(top) + "\n\n"
              + "\n\n".join(f"### {n}\n{docs[n]}" for n in DOCS))
    out = sie.call("chat_completions", "Qwen/Qwen3.8-27B-FP8", [{"role": "user", "content": prompt}],
                   max_completion_tokens=1400, temperature=0.0)
    pred = _json(out["choices"][0]["message"]["content"])
    return {**score(pred, case), "seconds": round(time.time() - t, 1),
            "credits": (out.get("usage") or {}).get("credits_charged"), "raw": pred}


def frontier_arm(cid: str, case: dict, model: str, client: anthropic.Anthropic) -> dict:
    t = time.time()
    d = ROOT / "data" / "cases" / cid / "inputs"
    content = [{"type": "text", "text": "Policy wording:\n" + WORDING.read_text()}]
    for n in DOCS:
        data = base64.b64encode((d / n).read_bytes()).decode()
        if n.endswith(".pdf"):
            content.append({"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": data}})
        else:
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}})
    content.append({"type": "text", "text": ASK})
    for attempt in range(3):
        try:
            msg = client.messages.create(model=model, max_tokens=8000, messages=[{"role": "user", "content": content}])
            break
        except anthropic.APIError:
            if attempt == 2:
                raise
            time.sleep(10)
    raw = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    pred = _json(raw)
    return {**score(pred, case), "seconds": round(time.time() - t, 1), "model": model,
            "tokens_in": msg.usage.input_tokens, "tokens_out": msg.usage.output_tokens, "raw": pred}


def main() -> None:
    cases = {c: json.loads((ROOT / "data" / "cases" / c / "case.json").read_text()) for c in CASES}
    chunks = wording_chunks()
    V = np.array([v["dense"] for v in sie.call("encode", "BAAI/bge-m3", [Item(text=c) for c in chunks])], dtype=np.float32)
    V /= np.linalg.norm(V, axis=1, keepdims=True)
    client = anthropic.Anthropic()
    results = {c: {"haq": haq_arm(c, cases[c])} for c in CASES}
    jobs = []
    with cf.ThreadPoolExecutor(6) as ex:
        for c in CASES:
            jobs.append((c, "sie_llm", ex.submit(sie_llm_arm, c, cases[c], chunks, V)))
            for k in range(3):
                jobs.append((c, f"sonnet_{k + 1}", ex.submit(frontier_arm, c, cases[c], "claude-sonnet-5-5", client)))
            jobs.append((c, "opus_1", ex.submit(frontier_arm, c, cases[c], "claude-opus-5-5", client)))
        for c, arm, f in jobs:
            try:
                results[c][arm] = f.result()
            except Exception as e:  # keep the run; record the failure
                results[c][arm] = {"error": repr(e)[:300]}
    (HERE / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False, default=str))
    report(results, cases)


def report(results: dict, cases: dict) -> None:
    arms = ["haq", "sie_llm", "sonnet_1", "sonnet_2", "sonnet_3", "opus_1"]
    lines = ["# Same claim, three ways", "",
             "Four synthetic cases (photos of bills, PDFs of the discharge summary and settlement letter), each with a",
             "hand-worked answer. c3 is a case where the insurer was right and nothing should be claimed back.", "",
             "Recoverable amount found (expected in the header); lines with the right verdict in brackets.", "",
             "| Arm | " + " | ".join(f"{c} (₹{cases[c]['expected']['recoverable']:,})" for c in CASES) + " | exact cases |",
             "|---|" + "---|" * (len(CASES) + 1)]
    for a in arms:
        cells, exact = [], 0
        for c in CASES:
            r = results[c].get(a, {})
            if "error" in r or r.get("recoverable") is None:
                cells.append("no answer")
                continue
            exact += r["abs_error"] == 0
            cells.append(f"₹{int(r['recoverable']):,} ({r['lines_right']}/{r['lines']})")
        lines.append(f"| {a} | " + " | ".join(cells) + f" | {exact}/{len(CASES)} |")
    (HERE / "RESULTS.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
