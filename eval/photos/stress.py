"""Where does reading break? Blur, downscale and JPEG compression in four steps, on two cases.
The safety property: at every level Haq is either exact or asks for a clearer photo. It never gives a wrong amount."""
import json
import shutil
import sys
from datetime import date
from pathlib import Path

from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from haq.pipeline import run_case  # noqa: E402

WORDING = ROOT / "data/reference/policy_wordings/digit_arogya_sanjeevani_GODHLIP24179V022324.txt"
LEVELS = {1: (1.6, 0.55, 35), 2: (2.5, 0.45, 25), 3: (3.5, 0.35, 18), 4: (5.0, 0.28, 12)}   # blur sigma, scale, JPEG quality
CASES = ["c1_kavita", "c4_farida"]


def make(case: str, level: int) -> Path:
    sigma, scale, q = LEVELS[level]
    src, d = ROOT / "data/cases" / case, Path("/tmp/haq_stress") / f"L{level}" / case
    shutil.rmtree(d, ignore_errors=True)
    (d / "inputs").mkdir(parents=True)
    shutil.copy(src / "case.json", d / "case.json")
    for f in (src / "inputs").iterdir():
        if f.suffix == ".jpg":
            im = Image.open(f).convert("RGB").filter(ImageFilter.GaussianBlur(sigma))
            im = im.resize((int(im.size[0] * scale), int(im.size[1] * scale)), Image.BILINEAR)
            im.save(d / "inputs" / f.name, quality=q)
        else:
            shutil.copy(f, d / "inputs" / f.name)
    return d


rows = []
for level in LEVELS:
    for case in CASES:
        c = json.loads((ROOT / "data/cases" / case / "case.json").read_text())
        r = run_case(make(case, level), WORDING, date(2026, 12, 7), family_lang=c["family"]["language"])
        exp = c["expected"]["recoverable"]
        if r.get("status") == "needs_clearer_photo":
            out = "asked for a clearer photo"
        else:
            out = "exact" if r["audit"]["recoverable_from_insurer"] == exp else f"WRONG: Rs {r['audit']['recoverable_from_insurer']}"
        rows.append({"level": level, "blur_sigma": LEVELS[level][0], "scale": LEVELS[level][1], "jpeg_quality": LEVELS[level][2],
                     "case": case, "expected": exp, "outcome": out, "why": (r.get("unreadable") or {}).get("why")})
        print(level, case, out, (r.get("unreadable") or {}).get("why") or "", flush=True)
(Path(__file__).parent / "stress.json").write_text(json.dumps(rows, indent=2))
