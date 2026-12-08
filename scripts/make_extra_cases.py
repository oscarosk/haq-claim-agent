"""Documents for case 6 (before filing) and case 7 (an insurer's query letter). Synthetic, stamped as such."""
import json
import sys
import zlib
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parent))
import make_demo_docs as M  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def lab_html(c: dict) -> str:
    rows = "".join(f"<tr><td>{t}</td><td>{v}</td><td>{r}</td></tr>" for t, v, r in c["lab_report"])
    return f"""<html><head><style>{M.CSS}</style></head><body>
<div class="hdr"><h1>{c['hospital']['name']} · Laboratory and Radiology</h1><div class="small">Investigation report · {c['ip_no']} · {c['patient']['name']} ({c['patient']['age']}/{c['patient']['sex']})</div></div>
<p class="small">Sample collected {M.d(c['admission']['admitted'])} · Requested by {c['admission']['doctor'].split('·')[0].strip()}</p>
<table><tr><th>Test</th><th>Result</th><th>Reference range</th></tr>{rows}</table>
<p class="small">Reported by: Dr. N. Joshi, MD (Pathology). Radiology reported by Dr. P. Kale, MD (Radiology).</p>{M.FOOT}</body></html>"""


def query_html(c: dict) -> str:
    q = c["query"]
    items = "".join(f"<li>{x}</li>" for x in q["items"])
    return f"""<html><head><style>{M.CSS}</style></head><body>
<div class="hdr"><h1>{c['insurer']['tpa']}</h1><div class="small">On behalf of {c['insurer']['name']} · Claims query</div></div>
<p>Date: {M.d(q['date'])}</p>
<p>To: {c['patient']['name']}<br>Policy No: {c['policy']['policy_no']} (Arogya Sanjeevani)<br>Claim No: {q['claim_no']}</p>
<p>Dear Sir/Madam, with reference to your reimbursement claim for hospitalisation at {c['hospital']['name']} from {M.d(c['admission']['admitted'])} to {M.d(c['admission']['discharged'])}, we require the following documents to process the claim:</p>
<ol>{items}</ol>
<p>Kindly submit the above within {q['within_days']} days of this letter, failing which the claim will be processed on the basis of the documents available.</p>
<p>Claims Team, {c['insurer']['tpa']}</p>{M.FOOT}</body></html>"""


def build(case_id: str) -> None:
    d = ROOT / "data/cases" / case_id
    c = json.loads((d / "case.json").read_text())
    out = d / "inputs"
    out.mkdir(exist_ok=True)
    tmp = ROOT / "scratch"
    tmp.mkdir(exist_ok=True)
    docs = [("hospital_bill", M.bill_html(c), "photo"), ("discharge_summary", M.discharge_html(c), "pdf")]
    if c["kind"] == "pre_filing":
        docs += [("pharmacy_bill", M.pharmacy_html(c), "photo"), ("lab_report", lab_html(c), "pdf")]
    else:
        docs += [("query_letter", query_html(c), "pdf")]
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
        page = b.new_page(viewport={"width": 900, "height": 1200}, device_scale_factor=1.6)
        for name, html, kind in docs:
            page.set_content(html)
            if kind == "pdf":
                page.pdf(path=str(out / f"{name}.pdf"), format="A4", print_background=True)
            else:
                png = tmp / f"{case_id}_{name}.png"
                box = page.locator("body").bounding_box()
                page.screenshot(path=str(png), clip={"x": 0, "y": 0, "width": 900, "height": box["y"] + box["height"] + 40})
                M.as_photo(png, out / f"{name}_photo.jpg", seed=zlib.crc32((case_id + name).encode()) % 1000)
        b.close()
    print(case_id, sorted(x.name for x in out.iterdir()))


if __name__ == "__main__":
    for cid in sys.argv[1:] or ["c6_sunita", "c7_imran"]:
        build(cid)
