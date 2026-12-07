"""Field-by-field reading accuracy on the five cases: what SIE read (LightOnOCR photos, docling PDFs) vs the case files.

Reads the latest runs/<ts>/<case>/result.json; no model calls. Writes eval/reading/RESULTS.md.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = sorted(p for p in (ROOT / "runs").iterdir() if p.is_dir())[-1]
norm = lambda s: re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()
tot, ok, misses, per = 0, 0, [], []
for cdir in sorted(p for p in (ROOT / "data" / "cases").iterdir() if p.is_dir()):
    case = json.loads((cdir / "case.json").read_text())
    r = json.loads((RUN / cdir.name / "result.json").read_text())
    a = r["audit"]
    t0, k0 = tot, ok

    def chk(name, want, got):
        global tot, ok
        tot += 1
        if want == got:
            ok += 1
        else:
            misses.append(f"{cdir.name} {name}: read {got!r}, expected {want!r}")

    chk("sum insured", case["policy"]["sum_insured"], r["policy"]["sum_insured"])
    for b, l in zip(case["bill"], a["lines"]):
        chk(f"bill line '{b['description']}' text", norm(b["description"]), norm(l["description"]))
        chk(f"bill line '{b['description']}' amount", b["amount"], l["billed"])
        want_paid = case["insurer_settlement"]["paid"].get(b["id"])
        chk(f"settlement '{b['description']}' approved", want_paid, l["insurer_paid"])
    chk("bill line count", len(case["bill"]), len(a["lines"]))
    chk("co-payment amount", round(sum(v for v in case["insurer_settlement"]["paid"].values() if v) * 0.05)
        if not case["insurer_settlement"].get("settlement_rows") else round(sum(x["paid"] for x in case["insurer_settlement"]["settlement_rows"]) * 0.05),
        a["copay"]["insurer_deducted"])
    priced = [p for p in r["medicine_prices"]["lines"]]
    for p, g in zip([p for p in case["pharmacy_items"] if p["rate"]], priced):
        chk(f"pharmacy '{p['description']}' text", norm(p["description"]), norm(g["description"]))
        if g.get("qty") is None:      # medicine not on the NPPA list: qty and rate are not kept in the result
            continue
        chk(f"pharmacy '{p['description']}' qty", float(p["qty"]), float(g["qty"]))
        chk(f"pharmacy '{p['description']}' rate", float(p["rate"]), float(g["billed_rate"]))
    per.append((cdir.name, ok - k0, tot - t0))

lines = ["# Reading accuracy, field by field", "", f"From run `{RUN.name}`. Bill and pharmacy photos read by "
         "`lightonai/LightOnOCR-3-4B`, settlement letters by `docling`, then parsed in Python.", "",
         f"**{ok}/{tot} fields read correctly.**", "", "| Case | Fields right |", "|---|---|"]
lines += [f"| {c} | {o}/{n} |" for c, o, n in per]
lines += ["", "Misses: " + ("; ".join(misses) if misses else "none.")]
(Path(__file__).parent / "RESULTS.md").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
