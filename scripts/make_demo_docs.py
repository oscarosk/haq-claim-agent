"""Render the synthetic documents for a demo case from its case.json.

Produces, in data/cases/<id>/inputs/:
- hospital_bill_photo.jpg   final bill as a phone photo (tilted, noisy, JPEG)
- pharmacy_bill_photo.jpg   itemised pharmacy bill as a phone photo
- discharge_summary.pdf     typed discharge summary
- settlement_letter.pdf     the insurer's settlement letter with its deduction table

Every page carries a "SYNTHETIC DEMO DOCUMENT" footer. People, hospital and insurer are fictional.
"""

from __future__ import annotations

import json
import random
import sys
import zlib
from datetime import date
from pathlib import Path

from PIL import Image, ImageFilter, ImageEnhance
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FOOT = '<div class="foot">SYNTHETIC DEMO DOCUMENT · fictional people, hospital and insurer · Haq / Infer-a-Thon</div>'
CSS = """
body{font-family:Arial,Helvetica,sans-serif;font-size:13px;color:#111;margin:28px 34px}
h1{font-size:19px;margin:0}h2{font-size:15px;margin:14px 0 6px}
.hdr{border-bottom:2px solid #333;padding-bottom:8px;margin-bottom:10px}
.small{font-size:11px;color:#333}table{border-collapse:collapse;width:100%;margin-top:6px}
td,th{border:1px solid #555;padding:4px 6px;text-align:left}th{background:#eee}
td.n,th.n{text-align:right}.foot{margin-top:22px;font-size:10px;color:#777;border-top:1px dashed #aaa;padding-top:4px}
.kv td{border:none;padding:2px 6px}.total td{font-weight:bold}
"""


def inr(x: float) -> str:
    s = f"{x:,.0f}" if float(x).is_integer() else f"{x:,.2f}"
    # Indian grouping for the integer part
    whole, _, frac = s.replace(",", "").partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return whole + ("." + frac if frac else "")


def d(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%d/%m/%Y")


def bill_html(c: dict) -> str:
    rows = "".join(
        f"<tr><td>{i+1}</td><td>{b['description']}</td><td class='n'>{inr(b['amount'])}</td></tr>"
        for i, b in enumerate(c["bill"]))
    total = sum(b["amount"] for b in c["bill"])
    a = c["admission"]
    return f"""<html><head><style>{CSS}</style></head><body>
<div class="hdr"><h1>{c['hospital']['name']}</h1><div class="small">Final In-Patient Bill · GSTIN 27XXXXX0000X1Z5 · Bill No {c.get('bill_no','IPB/26/88213')}</div></div>
<table class="kv"><tr><td>Patient</td><td>{c['patient']['name']} ({c['patient']['age']}/{c['patient']['sex']})</td><td>IP No</td><td>{c.get('ip_no','IP-26-55190')}</td></tr>
<tr><td>Admitted</td><td>{d(a['admitted'])}</td><td>Discharged</td><td>{d(a['discharged'])}</td></tr>
<tr><td>Room</td><td>{c['hospital'].get('room_label','Single AC (Rs 6,000/day)')}</td><td>Payer</td><td>{c['insurer']['name']} (Reimbursement)</td></tr></table>
<h2>Bill summary</h2><table><tr><th>#</th><th>Particulars</th><th class="n">Amount (Rs)</th></tr>{rows}
<tr class="total"><td></td><td>Total</td><td class="n">{inr(total)}</td></tr></table>
<p class="small">{c['hospital'].get('bill_note','Amount in words: Rupees One Lakh Fifty Eight Thousand only. Paid in full by patient.')}</p>{FOOT}</body></html>"""


def pharmacy_html(c: dict) -> str:
    rows = "".join(
        f"<tr><td>{p['description']}</td><td class='n'>{p['qty']}</td><td class='n'>{inr(p['rate'])}</td><td class='n'>{inr(p['amount'])}</td></tr>"
        for p in c["pharmacy_items"])
    total = sum(p["amount"] for p in c["pharmacy_items"])
    return f"""<html><head><style>{CSS}</style></head><body>
<div class="hdr"><h1>{c['hospital']['name']} · In-house Pharmacy</h1><div class="small">Itemised pharmacy bill · {c.get('ip_no','IP-26-55190')} · {c['patient']['name']}</div></div>
<table><tr><th>Item</th><th class="n">Qty</th><th class="n">Rate</th><th class="n">Amount</th></tr>{rows}
<tr class="total"><td>Total</td><td></td><td></td><td class="n">{inr(total)}</td></tr></table>{FOOT}</body></html>"""


def discharge_html(c: dict) -> str:
    a = c["admission"]
    return f"""<html><head><style>{CSS}</style></head><body>
<div class="hdr"><h1>{c['hospital']['name']}</h1><div class="small">Discharge Summary · Department of {a.get('department','Orthopaedics')}</div></div>
<table class="kv"><tr><td>Name</td><td>{c['patient']['name']}</td><td>Age/Sex</td><td>{c['patient']['age']}/{c['patient']['sex']}</td></tr>
<tr><td>Date of admission</td><td>{d(a['admitted'])}</td><td>Date of discharge</td><td>{d(a['discharged'])}</td></tr></table>
<h2>Diagnosis</h2><p>{a['diagnosis']}.</p>
<h2>History</h2><p>{a.get('history', 'Patient had a fall at home on ' + d(a['admitted']) + ' and was unable to bear weight on the left leg. Known case of hypertension on regular medication. No other significant history.')}</p>
<h2>Procedure</h2><p>{a['procedure']} under spinal anaesthesia on {d(a['admitted'])[:2]}/{d(a['admitted'])[3:]}.</p>
<h2>Course in hospital</h2><p>{a.get('course','Post-operative period uneventful. Treated with IV antibiotics, analgesics, proton pump inhibitor and anticoagulant prophylaxis. Mobilised with walker on day 3.')}</p>
<h2>Advice on discharge</h2><p>Tab Paracetamol 650 mg SOS. Physiotherapy as advised. Review in OPD after 2 weeks with X-ray.</p>
<p>{a.get('doctor','Dr. A. Kulkarni, MS (Ortho) · Reg. No. MMC 2009/11/3412')}</p>{FOOT}</body></html>"""


def settlement_html(c: dict) -> str:
    s = c["insurer_settlement"]
    rows = []
    # A letter may merge heads ("Pharmacy and consumables"): settlement_rows overrides the per-line table.
    srows = s.get("settlement_rows") or [{"description": b["description"], "claimed": b["amount"], "paid": s["paid"][b["id"]]}
                                         for b in c["bill"]]
    for r in srows:
        rows.append(f"<tr><td>{r['description']}</td><td class='n'>{inr(r['claimed'])}</td>"
                    f"<td class='n'>{inr(r['claimed'] - r['paid'])}</td><td class='n'>{inr(r['paid'])}</td></tr>")
    total_b = sum(b["amount"] for b in c["bill"])
    total_p = sum(r["paid"] for r in srows)
    pct = s.get("copay_pct", 0)
    sub = s.get("sublimit")          # e.g. {"name": "cataract", "amount": 25000}: the insurer caps the admitted amount
    adm = sub["amount"] if sub else total_p
    copay = round(adm * pct / 100)
    net = adm - copay
    sub_p = (f"<p>Amount admissible after applying {sub['name']} sub-limit: Rs {inr(sub['amount'])}</p>") if sub else ""
    copay_p = sub_p + ((f"<p>Admitted amount: Rs {inr(adm)}. Less: Co-payment {pct}% of admitted amount as per policy: Rs {inr(copay)}. "
               f"<b>Net amount payable: Rs {inr(net)}</b>.</p>") if pct else "")
    return f"""<html><head><style>{CSS}</style></head><body>
<div class="hdr"><h1>{c['insurer']['name']}</h1><div class="small">Health Claims Department · Claim settlement letter</div></div>
<p>Date: {d(s['letter_date'])}</p><p>To: {c['patient']['name']}<br/>Policy No: {c['policy']['policy_no']} ({c['policy']['product']}, Sum Insured Rs {inr(c['policy']['sum_insured'])})<br/>Claim No: {c.get('claim_no','CLM/26/HL/774120')}</p>
<p>Dear Sir/Madam, your reimbursement claim for hospitalisation at {c['hospital']['name']} from {d(c['admission']['admitted'])} to {d(c['admission']['discharged'])} has been settled as below.</p>
<table><tr><th>Head</th><th class="n">Claimed</th><th class="n">Deducted</th><th class="n">Approved</th></tr>{''.join(rows)}
<tr class="total"><td>Total</td><td class="n">{inr(total_b)}</td><td class="n">{inr(total_b - total_p)}</td><td class="n">{inr(total_p)}</td></tr></table>
{copay_p}<h2>Reason for deduction</h2><p>{s['reason_given']}</p>
<p>The amount of Rs {inr(net)} has been credited to your registered bank account. If you are not satisfied, you may write to our Grievance Redressal Officer.</p>{FOOT}</body></html>"""


def as_photo(png: Path, jpg: Path, seed: int) -> None:
    rnd = random.Random(seed)
    im = Image.open(png).convert("RGB")
    bg = Image.new("RGB", (int(im.width * 1.08), int(im.height * 1.06)), (92, 84, 70))  # a table
    bg.paste(im, (int(im.width * 0.04), int(im.height * 0.03)))
    bg = bg.rotate(rnd.uniform(-2.5, 2.5), resample=Image.BICUBIC, expand=False, fillcolor=(92, 84, 70))
    bg = ImageEnhance.Brightness(bg).enhance(rnd.uniform(0.88, 0.97))
    bg = ImageEnhance.Contrast(bg).enhance(rnd.uniform(0.85, 0.95))
    bg = bg.filter(ImageFilter.GaussianBlur(0.6))
    bg.save(jpg, "JPEG", quality=62)


def main(case_id: str) -> None:
    case_dir = Path(case_id) if Path(case_id).is_dir() else ROOT / "data" / "cases" / case_id
    case_id = case_dir.name
    c = json.loads((case_dir / "case.json").read_text())
    out = case_dir / "inputs"
    out.mkdir(exist_ok=True)
    tmp = ROOT / "scratch"
    tmp.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path="/usr/bin/google-chrome")
        page = browser.new_page(viewport={"width": 900, "height": 1200}, device_scale_factor=1.6)
        for name, html, kind in [("hospital_bill", bill_html(c), "photo"),
                                 ("pharmacy_bill", pharmacy_html(c), "photo"),
                                 ("discharge_summary", discharge_html(c), "pdf"),
                                 ("settlement_letter", settlement_html(c), "pdf")]:
            page.set_content(html)
            if kind == "pdf":
                page.pdf(path=str(out / f"{name}.pdf"), format="A4", print_background=True)
            else:
                png = tmp / f"{case_id}_{name}.png"
                box = page.locator("body").bounding_box()
                page.screenshot(path=str(png), clip={"x": 0, "y": 0, "width": 900,
                                                     "height": box["y"] + box["height"] + 40})
                as_photo(png, out / f"{name}_photo.jpg", seed=zlib.crc32((case_id + name).encode()) % 1000)
        browser.close()
    print("wrote", sorted(x.name for x in out.iterdir()))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "c1_kavita")
