"""Build data/reference/irdai_items.json from IRDAI's own PDF.

Source: IRDAI, Modification Guidelines on Standardization in Health Insurance,
Ref IRDAI/HLT/REG/CIR/176/09/2019, 27 Sep 2019, Annexure I (Lists I-IV).
Downloaded from irdai.gov.in; text extracted with `pdftotext -layout`.

The only edits are fixes for line breaks and spaces that pdftotext inserted
(listed in FIXES, each one visible against the PDF). Item wording is otherwise IRDAI's.
"""

from __future__ import annotations

import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
PDF = ROOT / "data" / "raw" / "reference" / "irdai_modification_guidelines_standardization_2019.pdf"
OUT = ROOT / "data" / "reference" / "irdai_items.json"
URL = (
    "https://irdai.gov.in/documents/37343/365525/Modification+Guidelines+on+Standardization+in+Health+Insurance.pdf/"
    "c11bdea3-aef4-b638-6501-296ccc372ef2?version=1.1&t=1665917813498&download=true"
)

LISTS = {
    "I": ("Optional items", "Not payable unless the policy offers optional cover for it"),
    "II": ("Subsumed into room charges", "Not payable separately; part of the room charge"),
    "III": ("Subsumed into procedure charges", "Not payable separately; part of the procedure charge"),
    "IV": ("Subsumed into costs of treatment", "Not payable separately; part of the cost of treatment"),
}

# pdftotext artefacts -> the text as printed in the PDF
FIXES = {
    "LUM BO SACRAL BELT": "LUMBO SACRAL BELT",
    "FLEX! MASK": "FLEXI MASK",
    "DIABETIC CHART CHA RGES": "DIABETIC CHART CHARGES",
    "DISPOSABLES RAZORS C HARGES (for site preparations)": "DISPOSABLES RAZORS CHARGES (for site preparations)",
    "EAU-DE-CO LOGNE/ ROOM FRESHNERS": "EAU-DE-COLOGNE/ ROOM FRESHNERS",
    "DISINFECTANT LOTION S": "DISINFECTANT LOTIONS",
    "SCRUB SOLUTIONISTERILLIUM": "SCRUB SOLUTION/STERILLIUM",
}

HEADERS = [
    (re.compile(r"^\s*List I - Optional Items"), "I"),
    (re.compile(r"^\s*List II - Items"), "II"),
    (re.compile(r"^\s*List Ill - Items|^\s*List III - Items"), "III"),
    (re.compile(r"^\s*List IV - Items"), "IV"),
]
ITEM = re.compile(r"^\s*(\d{1,2})\s{1,}(\S.*?)\s*$")


def main() -> None:
    text = subprocess.run(["pdftotext", "-layout", str(PDF), "-"], capture_output=True, text=True, check=True).stdout
    items: list[dict] = []
    current: str | None = None
    for raw in text.splitlines():
        line = re.sub(r"\s{2,}", " ", raw).rstrip()
        for pattern, name in HEADERS:
            if pattern.search(line):
                current = name
                break
        else:
            if current is None or not line.strip() or line.strip().startswith(("Page", "SI", "No")):
                continue
            m = ITEM.match(line)
            if m:
                items.append({"list": current, "number": int(m.group(1)), "item": m.group(2).strip()})
            elif items and items[-1]["list"] == current and not re.match(r"^\s*\d", line):
                items[-1]["item"] += " " + line.strip()   # wrapped line
    for it in items:
        it["item"] = FIXES.get(it["item"], it["item"])
        meaning, rule = LISTS[it["list"]]
        it["meaning"] = meaning
        it["rule"] = rule
    counts = {k: sum(1 for i in items if i["list"] == k) for k in LISTS}
    assert counts == {"I": 68, "II": 37, "III": 23, "IV": 18}, counts
    for k in LISTS:
        nums = [i["number"] for i in items if i["list"] == k]
        assert nums == list(range(1, len(nums) + 1)), (k, nums)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "source": "IRDAI Modification Guidelines on Standardization in Health Insurance, "
                  "Ref IRDAI/HLT/REG/CIR/176/09/2019 dated 27 Sep 2019, Annexure I",
        "url": URL,
        "counts": counts,
        "items": items,
    }, indent=1, ensure_ascii=False))
    print(f"wrote {len(items)} items {counts} to {OUT}")


if __name__ == "__main__":
    main()
