"""Messy phone photos: the five demo cases rerun with their photos made to look like real phone shots.

Conditions (eval/photos/degrade.py): tilted with a shadow, dim and grainy, blurry and compressed, sideways, and the
settlement letter photographed at an angle instead of given as a PDF. Haq runs unchanged, with live OCR on SIE. Each
run is checked for the amount due and for every bill line it read. Writes eval/photos/RESULTS.md and results.json.
"""
import json
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))
from degrade import CONDITIONS, degrade  # noqa: E402

from haq.pipeline import run_case  # noqa: E402

WORDING = ROOT / "data/reference/policy_wordings/digit_arogya_sanjeevani_GODHLIP24179V022324.txt"
WORK = Path("/tmp/haq_photos")
OUT = Path(__file__).parent
CONDS = dict(CONDITIONS, letter_photographed="The settlement letter photographed at an angle, with a shadow, instead of a PDF",
             letter_photographed_sideways="The settlement letter photographed in landscape, so the page is rotated 90 degrees")


def make(case_dir: Path, cond: str) -> Path:
    d = WORK / cond / case_dir.name
    shutil.rmtree(d, ignore_errors=True)
    (d / "inputs").mkdir(parents=True)
    shutil.copy(case_dir / "case.json", d / "case.json")
    for f in (case_dir / "inputs").iterdir():
        if cond.startswith("letter_photographed") and f.name == "settlement_letter.pdf":
            png = d / "letter"
            subprocess.run(["pdftoppm", "-r", "150", "-png", "-singlefile", str(f), str(png)], check=True)
            im = degrade(Image.open(f"{png}.png"), "tilted_with_shadow", seed=7)
            (im.rotate(90, expand=True) if cond.endswith("sideways") else im).save(d / "inputs" / "settlement_letter_photo.jpg", quality=80)
            Path(f"{png}.png").unlink()
        elif not cond.startswith("letter_photographed") and f.suffix == ".jpg":
            degrade(Image.open(f), cond, seed=len(f.name)).save(d / "inputs" / f.name, quality=95)
        else:
            shutil.copy(f, d / "inputs" / f.name)
    return d


def main(conds=None):
    rows = []
    for cond in conds or CONDS:
        for case_dir in sorted((ROOT / "data/cases").glob("c[1-5]_*/")):
            c = json.loads((case_dir / "case.json").read_text())
            d = make(case_dir, cond)
            try:
                r = run_case(d, WORDING, date(2026, 12, 7), family_lang=c["family"]["language"])
            except Exception as e:
                rows.append({"condition": cond, "case": case_dir.name, "error": f"{type(e).__name__}: {e}"[:200]})
                print(cond, case_dir.name, "ERROR", e)
                continue
            want = {b["description"]: b["amount"] for b in c["bill"]}
            got = {l["description"]: l["billed"] for l in r["audit"]["lines"]}
            lines_ok = sum(1 for k, v in want.items() if got.get(k) == v)
            exp = c["expected"]["recoverable"]
            row = {"condition": cond, "case": case_dir.name, "expected": exp, "haq": r["audit"]["recoverable_from_insurer"],
                   "exact": r["audit"]["recoverable_from_insurer"] == exp, "lines_read": f"{lines_ok}/{len(want)}",
                   "ocr_route": r.get("ocr_route"), "questions": len(r["audit"]["questions"])}
            rows.append(row)
            print(cond, case_dir.name, row["haq"], exp, row["lines_read"], flush=True)
    if os.environ.get("HAQ_EVAL_DRY"):   # CI: check the headline number, write nothing
        print(f"EVAL {sum(1 for r in rows if r['exact'])}/{len(rows)}")
        return rows
    (OUT / "results.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False))
    return rows


if __name__ == "__main__":
    main(sys.argv[1:] or None)
