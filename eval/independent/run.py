"""Does Haq catch an OCR mistake, and against what?

Two kinds of planted mistake in the hospital bill as read from the photo, on every bill line of the 25 claims
(5 demo cases and 20 blind claims), one line at a time:

  misread    one line's amount is read wrong (a digit added), and nothing else changes. The bill's own Total no
             longer matches its rows.
  invented   one line's amount is wrong AND the Total is changed to match, as if the OCR model made the numbers
             agree. Arithmetic on what the model read cannot catch this, because the model wrote both numbers
             (Rahul Parundekar's warning in "Small Open Models for Insurance").

What catches each one:
  - the photo check: rows must add up to the bill's printed Total (same model, same page), and the second OCR model
    re-reads the photo when they do not;
  - the independent check: each bill line must match the "Claimed" amount the insurer itself printed in the
    settlement letter, a different document read by a different model (docling). A line that does not match is not
    claimed; it becomes a question for the insurer.

The outcome that must never happen is a wrong amount claimed. Uses the cached readings: no new SIE spend for the
planted cases except the fallback re-reads, which are cached too.
"""
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from haq import messages, pipeline  # noqa: E402

# No amount depends on the messages or the cited awards, and each planted error would change the message text and cost
# new translation calls. Both are skipped here; the money path is unchanged.
pipeline.compose = lambda to, english, lang, context="": messages.OutMessage(to=to, language=lang, english=english, text=english)
pipeline.precedents = lambda wrong: None

WORDING = ROOT / "data/reference/policy_wordings/digit_arogya_sanjeevani_GODHLIP24179V022324.txt"
_read_any = pipeline.read_any


def plant(text: str, line_no: int, kind: str) -> str | None:
    """Change the amount on the bill row numbered line_no; for 'invented', change the Total by the same amount."""
    num = r"(\d[\d,]*)"
    rows = list(re.finditer(rf"^(\s*\|?\s*{line_no}\s*\|?[^\n]*?\s)" + num + r"(\s*\|?\s*)$", text, re.M))
    if not rows:
        return None
    m = rows[0]
    old = int(m.group(2).replace(",", ""))
    new = old * 10 + 5 if old < 1000 else old + 9000       # a digit too many, or a misread thousands digit
    out = text[:m.start(2)] + f"{new:,}" + text[m.end(2):]
    if kind == "invented":
        t = list(re.finditer(rf"^([\s|*#]*\**Total\**\W*?)" + num, out, re.M | re.I))
        if not t:
            return None
        tm = t[-1]
        total = int(tm.group(2).replace(",", "")) + (new - old)
        out = out[:tm.start(2)] + f"{total:,}" + out[tm.end(2):]
    return out


def run(case_dir: Path, line_no: int, kind: str, exp: int, lang: str):
    planted = {}

    def read_any(p):
        r = _read_any(p)
        if p.name == "hospital_bill_photo.jpg":
            t = plant(r.text, line_no, kind)
            if t is None:
                raise LookupError
            planted["done"] = True
            r = pipeline.Reading(r.source, r.kind, r.model, t)
        return r

    pipeline.read_any = read_any
    try:
        r = pipeline.run_case(case_dir, WORDING, date(2026, 12, 7), family_lang=lang)
    finally:
        pipeline.read_any = _read_any
    if r.get("status") == "needs_clearer_photo":
        return "asked for a clearer photo", None
    route = (r.get("ocr_route") or {}).get("hospital_bill_photo.jpg", {})
    got = r["audit"]["recoverable_from_insurer"]
    if got == exp:
        how = "exact: second OCR model re-read it" if route.get("fallback") else "exact: line not claimed, asked the insurer" if r["audit"]["questions"] else "exact"
        return how, got
    return ("wrong amount" if got > exp else "claimed less, with a question" if r["audit"]["questions"] else "claimed less"), got


def main():
    rows = []
    cases = sorted((ROOT / "data/cases").glob("c[1-5]_*/")) + sorted((ROOT / "data/blind").glob("b*/")) + sorted((ROOT / "data/blind_c").glob("b*/"))
    for d in cases:
        c = json.loads((d / "case.json").read_text())
        exp, lang = c["expected"]["recoverable"], c["family"]["language"]
        for kind in ("misread", "invented"):
            for n in range(1, len(c["bill"]) + 1):
                try:
                    out, got = run(d, n, kind, exp, lang)
                except LookupError:
                    continue
                rows.append({"claim": d.name, "kind": kind, "line": n, "outcome": out, "got": got, "expected": exp})
                print(d.name, kind, n, out, got, exp, flush=True)
    Path(__file__).with_name("results.json").write_text(json.dumps(rows, indent=1))
    for kind in ("misread", "invented"):
        print(kind, Counter(r["outcome"] for r in rows if r["kind"] == kind))


if __name__ == "__main__":
    main()
