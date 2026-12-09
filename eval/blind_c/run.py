"""Blind held-out set: 10 claims written by a separate agent that saw only the policy wording and the IRDAI list,
never Haq's code, cases or results (data/blind_c/README.md). Haq runs on them unchanged. Writes eval/blind/RESULTS.md.
"""
import os
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv  # noqa: E402
load_dotenv(ROOT / ".env")
from haq.pipeline import run_case  # noqa: E402

WORDING = ROOT / "data/reference/policy_wordings/digit_arogya_sanjeevani_GODHLIP24179V022324.txt"
rows, detail = [], []
for d in sorted((ROOT / "data/blind_c").glob("b*/")):
    c = json.loads((d / "case.json").read_text())
    try:
        r = run_case(d, WORDING, date(2026, 12, 7), family_lang=c["family"]["language"])
    except Exception as e:
        rows.append((d.name, c["expected"]["recoverable"], None, "error", f"{type(e).__name__}: {e}"))
        continue
    a = r["audit"]
    got = a["recoverable_from_insurer"]
    ids = [b["id"] for b in c["bill"]]
    want_wrong = set(c["expected"]["wrong_lines"])
    got_wrong = {ids[i] for i, l in enumerate(a["lines"]) if i < len(ids) and l["verdict"] == "wrong"}
    lines_ok = sum((ids[i] in want_wrong) == (l["verdict"] == "wrong") for i, l in enumerate(a["lines"]) if i < len(ids))
    alt = a.get("if_no_room_category_billing")
    note = "; ".join(a["questions"]) + (f" If no room-category billing: ₹{alt['recoverable']:,}" if alt else "")
    rows.append((d.name, c["expected"]["recoverable"], got, f"{lines_ok}/{len(ids)}", note))
    detail.append({"case": d.name, "expected": c["expected"], "haq": {"recoverable": got, "lines": a["lines"], "questions": a["questions"],
                   "policy": r["policy"], "ocr_route": r.get("ocr_route")}})
    print(d.name, c["expected"]["recoverable"], got)
exact = sum(1 for _, w, g, *_ in rows if g == w)
out = ["# Blind held-out set C: 10 more claims Haq's builder did not write", "",
       "Written by a separate agent from the policy wording and the IRDAI list only, without access to Haq's code, demo cases",
       "or results (`data/blind_c/README.md` has what each case tests and the hand-worked answer). Haq ran on them unchanged.", "",
       f"**{exact}/{len(rows)} recoverable amounts exact.**", "",
       "| Case | Hand-worked | Haq | Lines with the right verdict | Questions and conditional amounts Haq raised |", "|---|---|---|---|---|"]
out += [f"| {n} | ₹{w:,} | {'error' if g is None else f'₹{g:,}'} {'✓' if g == w else '✗'} | {lo} | {q or '–'} |" for n, w, g, lo, q in rows]
if os.environ.get("HAQ_EVAL_DRY"):   # CI: check the headline number, write nothing
    print(f"EVAL {exact}/{len(rows)}")
    raise SystemExit(0)
(Path(__file__).parent / "RESULTS.md").write_text("\n".join(out) + "\n")
(Path(__file__).parent / "results.json").write_text(json.dumps(detail, indent=1, ensure_ascii=False))
print("\n".join(out))
