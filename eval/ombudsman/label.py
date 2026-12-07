"""Extract the answer key from each award's decision: verdict and amount, with verbatim evidence.

The annotator (a frontier LLM) reads the whole award and must return:
- facts_end: the first sentence (verbatim) where the Ombudsman starts their own analysis;
  everything before it is the "facts" the predictors are allowed to see
- verdict: complainant_full | complainant_partial | insurer_upheld | unclear
- amount_awarded (rupees, or null), and a verbatim quote that states the outcome
- issues: which deduction issues the award turns on

A label is kept only if both quotes appear word for word in the award text. Labels are
cached in labels.jsonl; a reviewer spot-checks a random sample (see review.md).
"""

from __future__ import annotations

import gzip
import concurrent.futures as cf
import json
import re
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
HERE = Path(__file__).parent
AWARDS = HERE / "awards.jsonl.gz"
OUT = HERE / "labels.jsonl"
MODEL = "claude-sonnet-5-5"

ISSUES = ["room_rent_cap", "proportionate_deduction", "non_payable_items", "reasonable_and_customary",
          "sub_limit", "co_pay", "package_rate", "other"]

PROMPT = """You are labelling an Indian Insurance Ombudsman award for a research dataset.
Read the award and return ONLY a JSON object with these keys:
- "is_deduction_dispute": true if the complaint is about a claim paid only in part (short settlement / deductions), false otherwise
- "issues": list of the deduction issues the decision turns on, from {issues}
- "facts_end": copy, word for word, the FIRST sentence in which the Ombudsman begins their own analysis or findings (e.g. "I have gone through...", "On perusal of...", "The Forum observes..."). Everything before it must be only the parties' facts and submissions.
- "verdict": "complainant_full" if the Ombudsman directed payment of all that was disputed, "complainant_partial" if of part of it, "insurer_upheld" if the complaint was dismissed or the deductions upheld, "unclear" otherwise
- "amount_awarded": the additional amount in rupees the insurer was directed to pay (integer), or null if none or not stated
- "outcome_quote": copy, word for word, the sentence stating the outcome

Award:
<<<
{text}
>>>"""


def label(award: dict, client: anthropic.Anthropic) -> dict:
    text = award["text"][:12000]
    msg = client.messages.create(model=MODEL, max_tokens=4000,
                                 messages=[{"role": "user", "content": PROMPT.format(issues=ISSUES, text=text)}])
    raw = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    m = re.search(r"\{.*\}", raw, re.S)
    out = {"id": award["id"], "model": MODEL, "raw": raw}
    try:
        data = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        data = {}
    norm = lambda s: re.sub(r"\s+", " ", s or "").strip().lower()
    flat = norm(text)
    data["facts_end_found"] = bool(data.get("facts_end")) and norm(data["facts_end"])[:120] in flat
    data["outcome_quote_found"] = bool(data.get("outcome_quote")) and norm(data["outcome_quote"])[:120] in flat
    data["valid"] = data["facts_end_found"] and data["outcome_quote_found"] and data.get("verdict") in (
        "complainant_full", "complainant_partial", "insurer_upheld")
    out.update(data)
    out["usage"] = {"in": msg.usage.input_tokens, "out": msg.usage.output_tokens}
    return out


def candidates() -> list[dict]:
    A = [json.loads(l) for l in gzip.open(AWARDS, "rt")]
    has = lambda t, p: bool(re.search(p, t, re.I))
    return [a for a in A
            if has(a["text"], r"short\s*settle|partial(ly)?\s*settle|deduct|disallow")
            and not has(a["text"], r"repudiat")
            and has(a["text"], r"proportionat|room\s*rent|room\s*tariff|room\s*charges|non[- ]?payable|non[- ]?medical|consumable")]


def main(limit: int | None = None) -> None:
    done = {json.loads(l)["id"] for l in OUT.open()} if OUT.exists() else set()
    todo = [a for a in candidates() if a["id"] not in done][:limit]
    client = anthropic.Anthropic()
    with cf.ThreadPoolExecutor(6) as ex, OUT.open("a") as f:
        for r in ex.map(lambda a: label(a, client), todo):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            f.flush()
    rows = [json.loads(l) for l in OUT.open()]
    print(f"{len(rows)} labelled, {sum(r.get('valid', False) for r in rows)} valid")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
