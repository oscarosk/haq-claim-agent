"""Build the static demo site (docs/) from the latest run in runs/: no server, no install.

    python scripts/build_site.py

Writes docs/index.html, docs/data.js and docs/assets/ (document images, voice notes). GitHub Pages serves docs/.
Every number on the page is copied from the run's result.json; nothing is computed here.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ASSETS = DOCS / "assets"
RUN = sorted(p for p in (ROOT / "runs").iterdir() if p.is_dir())[-1]
CASES = ["c1_kavita", "c2_meena", "c3_suresh", "c4_farida", "c5_rohan", "c8_lakshmi"]
TESTS = {
    "c1_kavita": "Exempt heads cut by the room rule · ask, don’t guess · Ombudsman held by the 30-day rule · approval",
    "c2_meena": "Room within the limit, but the insurer used the wrong limit and cut every line",
    "c3_suresh": "The insurer was right: Haq must say there is nothing to claim",
    "c4_farida": "Proportionate cut wrongly applied to pharmacy, consumables, diagnostics and the implant",
    "c5_rohan": "The letter merges two heads into one row: check what can be checked, ask for the rest",
    "c8_lakshmi": "Cataract sub-limit applied at a flat Rs 25,000; the wording sets 25% of the sum insured or Rs 40,000",
}


def sealed(d):
    import sys
    sys.path.insert(0, str(ROOT))
    from haq import seal
    if not (d / "seal.json").exists():
        return None
    m = json.loads((d / "seal.json").read_text())
    m["verified"] = not seal.verify(d)
    return m


def pdf_png(pdf: Path, out: Path) -> None:
    subprocess.run(["pdftoppm", "-r", "90", "-png", "-singlefile", "-f", "1", "-l", "1", str(pdf), str(out.with_suffix(""))], check=True)


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    data = {"run": RUN.name, "cases": []}
    for cid in CASES:
        case = json.loads((ROOT / "data" / "cases" / cid / "case.json").read_text())
        res = json.loads((RUN / cid / "result.json").read_text())
        inp = ROOT / "data" / "cases" / cid / "inputs"
        a = ASSETS / cid
        a.mkdir(exist_ok=True)
        shutil.copy(inp / "hospital_bill_photo.jpg", a / "hospital_bill.jpg")
        shutil.copy(inp / "pharmacy_bill_photo.jpg", a / "pharmacy_bill.jpg")
        pdf_png(inp / "settlement_letter.pdf", a / "settlement_letter.png")
        pdf_png(inp / "discharge_summary.pdf", a / "discharge_summary.png")
        thread = json.loads((RUN / cid / "thread.json").read_text()) if (RUN / cid / "thread.json").exists() else []
        calls = json.loads((RUN / cid / "live_run_no_cache.json").read_text())["calls"] if (RUN / cid / "live_run_no_cache.json").exists() else []
        data["cases"].append({
            "id": cid, "tests": TESTS[cid], "family": case["family"], "patient": case["patient"], "hospital": case["hospital"]["name"],
            "insurer": case["insurer"]["name"], "admission": case["admission"], "policy": res["policy"],
            "expected": case["expected"], "audit": res["audit"], "classification": res["classification"],
            "prices": res["medicine_prices"], "voice": res["voice"], "messages": res["messages"],
            "grievance": res["grievance_draft"], "ombudsman": res.get("ombudsman_draft"), "thread": thread, "live_calls": calls,
            "sie": res["sie"], "claim": res.get("claim"), "ocr_route": res.get("ocr_route"),
            "precedents": res.get("precedents"), "seal": sealed(RUN / cid),
            "grievance_status": case.get("grievance"), "letter_date": case["insurer_settlement"]["letter_date"],
        })
    for cid in ("c6_sunita", "c7_imran"):   # before filing, and an insurer's query letter
        case = json.loads((ROOT / "data" / "cases" / cid / "case.json").read_text())
        rp = RUN / cid / "result.json"
        if not rp.exists():
            continue
        res = json.loads(rp.read_text())
        inp, a = ROOT / "data" / "cases" / cid / "inputs", ASSETS / cid
        a.mkdir(exist_ok=True)
        files = []
        for f in sorted(inp.iterdir()):
            if f.suffix == ".jpg":
                shutil.copy(f, a / f.name)
                files.append(f.name)
            elif f.suffix == ".pdf":
                pdf_png(f, a / (f.stem + ".png"))
                files.append(f.stem + ".png")
        data["cases"].append({
            "id": cid, "kind": res["kind"], "family": case["family"], "patient": case["patient"], "hospital": case["hospital"]["name"],
            "insurer": case["insurer"]["name"], "admission": case["admission"], "policy_no": case["policy"]["policy_no"],
            "files": files, "result": {k: res.get(k) for k in ("checklist", "missing", "ask", "unclear_files", "where_to_get", "requests",
                                                             "reply_within_days", "letter", "facts", "today")},
            "messages": res["messages"], "sie": res["sie"], "seal": sealed(RUN / cid), "expected": case["expected"],
        })
    voice = ASSETS / "voice"
    voice.mkdir(exist_ok=True)
    for mp3 in (ROOT / "data" / "voice").glob("*.mp3"):
        shutil.copy(mp3, voice / mp3.name)
    for name in ("eval/independent/RESULTS.md", "eval/no_sie/RESULTS.md", "eval/photos/RESULTS.md", "eval/blind_c/RESULTS.md", "eval/blind/RESULTS.md", "eval/wordings/RESULTS.md", "eval/cases/RESULTS.md", "eval/ombudsman/RESULTS.md", "eval/redteam/RESULTS.md", "eval/matching/RESULTS.md", "eval/reading/RESULTS.md", "eval/bakeoff/RESULTS.md"):
        p = ROOT / name
        if p.exists():
            data.setdefault("evals", {})[name] = p.read_text()
    (DOCS / "data.js").write_text("window.HAQ = " + json.dumps(data, ensure_ascii=False) + ";\n")
    (DOCS / ".nojekyll").write_text("")
    print("site data from", RUN.name, "->", DOCS / "data.js")


if __name__ == "__main__":
    main()
