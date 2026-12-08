"""What does SIE add? Haq with its SIE steps swapped for the usual non-SIE tools, on the same claims.

The arm "without SIE" changes only how documents are read and how bill lines are matched:
  - bill and letter photos: Tesseract 5 instead of GLM-OCR / LightOnOCR (same retry: turned when sideways)
  - PDFs: pdftotext -layout instead of docling
  - IRDAI non-payable matching: fuzzy string matching (rapidfuzz token_set_ratio >= 90) instead of bge-m3 + Qwen3-Reranker-4B
  - bill heads for lines without a keyword: "other" instead of the reranker
The rules, the arithmetic, the photo check and the questions are the same code. Messages are skipped (no amount
depends on them). Voice notes are not used in these runs. No SIE call is made: the runner fails if one is.

Claims: the five demo cases, the 20 blind claims (sets B and C) and the 30 messy-photo runs.
Writes eval/no_sie/RESULTS.md and results.json.
"""
import csv
import io
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

from PIL import Image, ImageOps
from rapidfuzz import fuzz, process

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval/photos"))

from haq import heads, match, messages, pipeline, read, sie  # noqa: E402
from haq.rules import Head  # noqa: E402

WORDING = ROOT / "data/reference/policy_wordings/digit_arogya_sanjeevani_GODHLIP24179V022324.txt"


# --- the non-SIE tools -----------------------------------------------------------------------

def tesseract(path: Path, model=None, turn: int = 0) -> read.Reading:
    """Tesseract 5 as a careful engineer would run it on a table: grayscale, 2x upscale, threshold, sparse-text mode,
    then rows rebuilt from the word boxes by height on the page (plain Tesseract reads tables column by column)."""
    im = ImageOps.exif_transpose(Image.open(path)).convert("L")
    if turn:
        im = im.rotate(turn, expand=True)
    im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS).point(lambda p: 255 if p > 150 else 0)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    tsv = subprocess.run(["tesseract", "stdin", "stdout", "--psm", "11", "tsv"], input=buf.getvalue(), capture_output=True).stdout.decode()
    words = []
    for r in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        try:
            if int(float(r["conf"])) < 0 or not r["text"].strip():
                continue
        except (ValueError, TypeError):
            continue
        words.append((int(r["top"]) + int(r["height"]) / 2, int(r["left"]), int(r["height"]), r["text"]))
    words.sort()
    lines, cur = [], []
    for w in words:
        if cur and abs(w[0] - cur[-1][0]) > 0.6 * max(w[2], cur[-1][2]):
            lines.append(cur)
            cur = []
        cur.append(w)
    if cur:
        lines.append(cur)
    text = "\n".join(" ".join(x[3] for x in sorted(ln, key=lambda x: x[1])) for ln in lines)
    return read.Reading(path.name, "photo", "tesseract", text)


def pdftotext(path: Path) -> read.Reading:
    raw = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True).stdout
    out, in_table = [], False
    for line in raw.splitlines():
        cells = [c.strip() for c in re.split(r"\s{2,}", line.strip()) if c.strip()]
        if not in_table and len(cells) >= 3 and cells[0].lower() == "head" and any("claimed" in c.lower() for c in cells):
            out += ["| " + " | ".join(cells) + " |", "|" + "---|" * len(cells)]
            in_table = True
            continue
        if in_table:
            if len(cells) >= 3 and re.search(r"\d", cells[-1]):
                out.append("| " + " | ".join(cells) + " |")
                if cells[0].lower().startswith("total"):
                    in_table = False
                continue
            in_table = False
        out.append(line)
    return read.Reading(path.name, "pdf", "pdftotext", "\n".join(out))


ITEMS = match.items()
NAMES = [it["item"] for it in ITEMS]


def fuzzy_match(line: str, **_) -> match.Match:
    best = process.extractOne(line.upper(), NAMES, scorer=fuzz.token_set_ratio)
    it = ITEMS[best[2]]
    cand = match.Candidate(f"{it['list']}-{it['number']}", it["item"], it["list"], it["rule"], best[1] / 100)
    if best[1] >= 90:
        return match.Match(line, cand, None, [cand], "match", f"fuzzy {best[1]:.0f}")
    return match.Match(line, cand, None, [cand], "none", f"fuzzy {best[1]:.0f} below 90")


def keyword_head(description: str) -> heads.HeadChoice:
    for head, pat in heads.KEYWORDS:
        if pat.search(description):
            return heads.HeadChoice(head, "keyword", None)
    return heads.HeadChoice(Head.OTHER, "no keyword", None)


def no_message(to, english, lang, context=""):
    return messages.OutMessage(to=to, language=lang, english=english, text=english)


def no_sie_call(*a, **k):
    raise RuntimeError("an SIE call was made in the arm without SIE")


def arm(name: str):
    """no_sie: nothing from SIE. sie_reading_fuzzy_matching: SIE reads (from the cache of the earlier runs), matching is fuzzy."""
    match.match_line = fuzzy_match
    heads.classify = keyword_head
    pipeline.compose = no_message
    pipeline.precedents = lambda wrong: None
    if name == "no_sie":
        read.read_photo = tesseract
        pipeline.read_photo = tesseract
        read.read_pdf = pdftotext
        sie.call = no_sie_call


# --- the claims ------------------------------------------------------------------------------

def claims():
    for d in sorted((ROOT / "data/cases").glob("c[1-5]_*/")):
        yield "demo cases", d
    for d in sorted((ROOT / "data/blind").glob("b*/")) + sorted((ROOT / "data/blind_c").glob("b*/")):
        yield "blind claims", d
    import run as photos   # eval/photos/run.py, same degraded copies
    for cond in photos.CONDS:
        for case_dir in sorted((ROOT / "data/cases").glob("c[1-5]_*/")):
            yield f"messy photos", photos.make(case_dir, cond)


def main(name: str):
    arm(name)
    rows = []
    for group, d in claims():
        c = json.loads((d / "case.json").read_text())
        exp = c["expected"]["recoverable"]
        try:
            r = pipeline.run_case(d, WORDING, date(2026, 12, 7), family_lang=c["family"]["language"])
            if r.get("status") == "needs_clearer_photo":
                out, got = "asked for a clearer photo", None
            else:
                got = r["audit"]["recoverable_from_insurer"]
                out = "exact" if got == exp else "wrong amount"
        except Exception as e:
            out, got = f"failed: {type(e).__name__}: {str(e)[:80]}", None
        rows.append({"arm": name, "group": group, "claim": f"{d.parent.name}/{d.name}", "expected": exp, "got": got, "outcome": out})
        print(group, d.parent.name, d.name, out, got, exp, flush=True)
    (Path(__file__).parent / f"results_{name}.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "no_sie")
