"""Split the Ombudsman award compilations into one record per award.

Input:  data/raw/ombudsman_txt/*.txt (pdftotext -layout of the official compilations)
Output: eval/ombudsman/awards.jsonl.gz, one award per line: id, source file, line, text.

An award starts at a header line ("Case No.", "Complaint No.", "In the matter of",
"Complainant:"). Header lines within a few lines of each other belong to one award.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "raw" / "ombudsman_txt"
OUT = Path(__file__).with_name("awards.jsonl.gz")
HEADER = re.compile(r"^\s*(case\s*no\b|complaint\s*(?:no|ref)\b|in\s+the\s+matter\s+of\b|complainant\s*[:\-])", re.I)
MERGE_WITHIN = 8


def main() -> None:
    n = 0
    with gzip.open(OUT, "wt") as out:
        for f in sorted(SRC.glob("*.txt")):
            lines = f.read_text(errors="ignore").splitlines()
            starts = []
            for i, l in enumerate(lines):
                if HEADER.match(l) and (not starts or i - starts[-1] > MERGE_WITHIN):
                    starts.append(i)
            for k, s in enumerate(starts):
                e = starts[k + 1] if k + 1 < len(starts) else len(lines)
                text = "\n".join(lines[s:e]).strip()
                if len(text) < 600:
                    continue
                aid = hashlib.sha1(f"{f.name}:{s}".encode()).hexdigest()[:10]
                out.write(json.dumps({"id": aid, "source": f.name, "line": s + 1, "text": text}, ensure_ascii=False) + "\n")
                n += 1
    print(f"{n} awards -> {OUT}")


if __name__ == "__main__":
    main()
