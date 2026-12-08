"""Strip personal names from the committed award texts and labels.

The awards are published by the Council for Insurance Ombudsmen, but a dataset that may be republished should
not carry complainants' names. Honorific + name, and the complainant side of "X Vs. Insurer", become "[name]".
Run once after segment.py and label.py; predict.py reads the redacted files. Quotes stay verifiable because the
same function is applied to awards and labels.
"""
import gzip
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
HON = r"(?:Shri|Smt|Sri|Smt\.|Sh|Mr|Mrs|Ms|Miss|Dr|Kum|Kumari|Master|Late|Mast|Sushri|Km|SHRI|SMT|SRI|SH|MR|MRS|MS|MISS|DR|KUM)\.?"
NAME = re.compile(rf"\b({HON})\s+(?!\[name\])(?:(?!V/?[Ss]\b)[A-Z][A-Za-z]*\.?\s*){{1,4}}")
CASE_OF = re.compile(r"(Case of\s+)(?!\[name\])[A-Z][A-Za-z.\s]{2,60}?(\s+V/?[Ss]\.?\s)")
VS = re.compile(r"^(\s*)([A-Z][A-Za-z.\s]{2,60}?)(\s+V[Ss]\.?\s)", re.M)


def redact(t: str) -> str:
    t = re.sub(r"\[name\]\s+/([Ss])\b", r"[name] V/\1", t)   # an earlier pattern swallowed the V of "V/s"
    t = CASE_OF.sub(lambda m: m.group(1) + "[name]" + m.group(2), t)
    t = NAME.sub(lambda m: m.group(1) + " [name] ", t)
    return VS.sub(lambda m: m.group(1) + "[name]" + m.group(3), t)


def main() -> None:
    src = HERE / "awards.jsonl.gz"
    rows = [json.loads(l) for l in gzip.open(src, "rt")]
    for r in rows:
        r["text"] = redact(r["text"])
    with gzip.open(src, "wt") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    labs = [json.loads(l) for l in (HERE / "labels.jsonl").open()]
    for r in labs:
        for k in ("facts_end", "outcome_quote"):
            if r.get(k):
                r[k] = redact(r[k])
    (HERE / "labels.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in labs))
    left = sum(1 for r in rows if re.search(rf"\b{HON}\s+(?!\[name\])[A-Z][A-Za-z]{{2,}}", r["text"]))
    print(f"redacted {len(rows)} awards; honorific + name left in {left}")


if __name__ == "__main__":
    main()
