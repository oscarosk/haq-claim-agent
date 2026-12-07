"""Build data/reference/nppa_ceiling_prices.json from NPPA's Compendium of Prices 2022.

Source: National Pharmaceutical Pricing Authority, Compendium of Prices 2022
(updated as on 10.08.2022): ceiling prices of scheduled formulations under DPCO 2013,
mostly notified by S.O. 1499(E) dated 30.03.2022. Downloaded from nppa.gov.in.

Ceiling prices are revised every year in line with the wholesale price index, so this
file is a 2022 baseline. Haq uses it to flag a likely overcharge for a person to check,
never to decide money on its own (see rules.yaml: nppa).
"""

from __future__ import annotations

import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
PDF = ROOT / "data" / "raw" / "reference" / "nppa_compendium_prices_2022.pdf"
OUT = ROOT / "data" / "reference" / "nppa_ceiling_prices.json"
URL = "https://nppa.gov.in/storage/uploads/pdf/Compendium-Prices-2022pdf-464b22085495ff4e3f8700c0e00cf45d.pdf"

# "<code> <Medicine> <Dosage form and strength> <Unit> <Price> <S.O.> <date>" or a continuation row
# without code and medicine. Columns are separated by 2+ spaces in pdftotext -layout output.
ROW_TAIL = re.compile(r"(?P<price>\d+(?:\.\d+)?)\s{2,}(?P<so>\d+\(E\))\s{2,}(?P<date>\d{2}\.\d{2}\.\d{4})\s*$")
CODE = re.compile(r"^\d+(?:\.\d+)+$")


def main() -> None:
    text = subprocess.run(["pdftotext", "-layout", str(PDF), "-"], capture_output=True, text=True, check=True).stdout
    rows: list[dict] = []
    medicine = code = None
    for raw in text.splitlines():
        m = ROW_TAIL.search(raw)
        if not m:
            continue
        head = raw[: m.start()].rstrip()
        cols = [c.strip() for c in re.split(r"\s{2,}", head.strip()) if c.strip()]
        if not cols:
            continue
        # "6.2.1.1.1 Ceftriaxone" arrives as one column when only one space separates them.
        first = re.match(r"^(\d+(?:\.\d+)+)\s+(\S.*)$", cols[0])
        if first:
            cols = [first.group(1), first.group(2)] + cols[1:]
        if CODE.match(cols[0]) and len(cols) >= 4:
            code, medicine = cols[0], cols[1]
            form, unit = " ".join(cols[2:-1]), cols[-1]
        elif CODE.match(cols[0]) and len(cols) == 3:
            code, medicine = cols[0], cols[1]
            form, unit = "", cols[2]
        elif medicine and len(cols) >= 2:
            form, unit = " ".join(cols[:-1]), cols[-1]
        else:
            continue
        rows.append({
            "nlem_code": code,
            "medicine": medicine,
            "form_strength": form,
            "unit": unit,
            "ceiling_price_inr": float(m.group("price")),
            "so_number": m.group("so"),
            "notified": m.group("date"),
        })
    assert len(rows) > 500, len(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "source": "NPPA Compendium of Prices 2022 (updated as on 10.08.2022), DPCO 2013 scheduled formulations",
        "url": URL,
        "note": "2022 baseline; ceiling prices are revised annually (WPI). Used to flag, never to decide.",
        "count": len(rows),
        "prices": rows,
    }, indent=1, ensure_ascii=False))
    print(f"wrote {len(rows)} ceiling prices to {OUT}")


if __name__ == "__main__":
    main()
