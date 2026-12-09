"""Haq, live: audit a health-insurance settlement with the real pipeline on Superlinked SIE.

Runs haq.pipeline.run_case on the documents you upload (or on one of the synthetic sample claims) and shows
the marked-up settlement, the reply in Hindi with its checks, the letter to the insurer and every SIE call.
Nothing is sent anywhere. A rate limit protects the SIE credits behind this demo.
"""
from __future__ import annotations

import html
import json
import os
import shutil
import tempfile
import threading
import time
from collections import deque
from datetime import date
from pathlib import Path

import gradio as gr
from fastapi import Request    # module level: app.py uses postponed annotations, which FastAPI resolves here
from PIL import Image

from haq import sie
from haq.pipeline import run_case

ROOT = Path(__file__).parent
WORDING = ROOT / "data/reference/policy_wordings/digit_arogya_sanjeevani_GODHLIP24179V022324.txt"
SAMPLES = {
    "Kavita: exempt heads cut by the room rule (Hindi)": "c1_kavita",
    "Meena: room within the limit, insurer used the wrong limit (Hindi)": "c2_meena",
    "Suresh: the insurer was right (English)": "c3_suresh",
    "Farida: proportionate cut on medicines and an implant (Hindi)": "c4_farida",
    "Rohan: the letter merges two heads (English)": "c5_rohan",
    "Lakshmi: cataract sub-limit applied too low (Tamil)": "c8_lakshmi",
    "Sunita: before filing, which papers are missing? (Marathi)": "c6_sunita",
    "Imran: the insurer's query letter, explained (Hindi)": "c7_imran",
}
LOCK = threading.Lock()                    # one run at a time: keeps the SIE spend predictable
RECENT: dict[str, deque] = {}
PER_IP_PER_HOUR = int(os.environ.get("HAQ_PER_IP_PER_HOUR", "6"))
PER_DAY = int(os.environ.get("HAQ_PER_DAY", "150"))
DAY = {"date": date.today(), "runs": 0}


def _allowed(ip: str) -> str | None:
    now = time.time()
    if DAY["date"] != date.today():
        DAY.update(date=date.today(), runs=0)
    if DAY["runs"] >= PER_DAY:
        return "The demo has reached today's limit of live runs. The sample claims still show cached results."
    q = RECENT.setdefault(ip, deque())
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= PER_IP_PER_HOUR:
        return f"Limit of {PER_IP_PER_HOUR} live runs an hour per visitor reached. Try a sample claim, or come back later."
    q.append(now)
    DAY["runs"] += 1
    return None


def _jpg(src: str, dst: Path) -> None:
    Image.open(src).convert("RGB").save(dst, "JPEG", quality=92)


def _letter(src: str, inp: Path) -> None:
    if src.lower().endswith(".pdf"):
        shutil.copy(src, inp / "settlement_letter.pdf")
    else:   # a phone photo of the letter goes to OCR, like the bills
        _jpg(src, inp / "settlement_letter_photo.jpg")


E = lambda s: html.escape(str(s if s is not None else ""))
INR = lambda n: "–" if n is None else "₹" + f"{int(round(n)):,}".replace(",", "_").replace("_", ",") if n < 100000 else _indian(n)


def _indian(n) -> str:
    s = str(int(round(n)))
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return "₹" + ",".join(([head] if head else []) + parts + [tail])


CSS = """
.haq{font-family:Hind,system-ui,sans-serif;color:#1c2430}
.haq .owed{font-size:34px;font-weight:700} .haq .sub{color:#4b5563}
.haq table{border-collapse:collapse;width:100%;font-size:15px;margin:10px 0}
.haq th{text-align:left;color:#6b7584;font-weight:600;font-size:13px;border-bottom:1px solid #1c2430;padding:6px}
.haq td{border-bottom:1px solid #eceff3;padding:8px 6px;vertical-align:top}
.haq td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.haq .wrong .paid{color:#b3261e;text-decoration:line-through}
.haq .mark{font-family:Kalam,cursive;color:#1f3fa6}.haq .ok{color:#1d6b45}.haq .q{color:#7a5000}
.haq .msg{background:#e3f1dd;border-radius:10px;padding:10px 12px;margin:8px 0;font-size:16px}
.haq .chk{color:#1d6b45;font-size:13px}.haq .bad{color:#b3261e;font-size:13px}
.haq .sheet{background:#fbfaf7;border:1px solid #e3e0d8;border-radius:6px;padding:18px 22px;font-size:15px;line-height:1.55}.haq .sheet table{margin:8px 0}.haq blockquote{border-left:3px solid #c9c4b8;margin:10px 0;padding:4px 12px;color:#555}
.haq pre{white-space:pre-wrap;background:#fbfaf7;border:1px solid #e3e0d8;border-radius:6px;padding:14px;font-family:inherit;font-size:14.5px}
"""


def _note(l: dict, r: dict) -> str:
    why = " ".join(l.get("reasons") or [])
    if l["verdict"] == "wrong":
        t = "No room-rent cut applies to this line."
        if "Not reduced:" in why:
            head = why.split("Not reduced:")[1].split(" is excluded")[0].strip()
            t = {"pharmacy": "Medicines", "consumables": "Consumables", "diagnostics": "Diagnostics",
                 "implants": "Implants and devices"}.get(head, head.capitalize()) + " are exempt from the room-rent cut."
        if "within the policy limit" in why:
            t = f"The room was within the {_indian(r['policy']['room_limit_per_day'])} a day limit."
        return f"<span class='mark'><b>Should be {_indian(l['policy_payable'])}.</b> {E(t)}</span>"
    if l["verdict"] == "unverifiable":
        return "<span class='mark q'>Not shown on its own line: asked the insurer.</span>"
    return f"<span class='mark ok'>✓ {E((l.get('reasons') or ['Correct'])[0])}</span>"


def _doc(text: str) -> str:
    """A drafted letter as HTML: paragraphs, its markdown table as a table, the quoted clause as a quote."""
    out, tbl = [], []
    def flush():
        if tbl:
            rows = [[c.strip() for c in t.strip("|").split("|")] for t in tbl if not set(t) <= set("|- ")]
            out.append("<table><tr>" + "".join(f"<th>{E(c)}</th>" for c in rows[0]) + "</tr>"
                       + "".join("<tr>" + "".join(f"<td>{E(c)}</td>" for c in r) + "</tr>" for r in rows[1:]) + "</table>")
            tbl.clear()
    for l in text.split("\n"):
        if l.startswith("|"):
            tbl.append(l)
            continue
        flush()
        if not l.strip():
            continue
        if l.startswith("The policy wording states:"):
            out.append(f"<blockquote>{E(l)}</blockquote>")
        elif l.startswith(("To:", "Subject:", "COMPLAINT TO", "Status:")):
            out.append(f"<p><b>{E(l)}</b></p>")
        else:
            out.append(f"<p>{E(l)}</p>")
    flush()
    return "<div class='sheet'>" + "".join(out) + "</div>"


NAMES = {"claim_form": "Claim form, signed", "id_proof": "Patient's photo ID", "admission_advice": "Doctor's note advising admission",
         "hospital_bill": "Final hospital bill", "pharmacy_bill": "Pharmacy bill", "payment_receipt": "Payment receipts",
         "discharge_summary": "Discharge summary", "investigation_reports": "Test reports", "ot_notes": "Operation notes",
         "implant_invoice": "Implant sticker or invoice", "mlr_fir": "MLC / FIR copy", "bank_details": "Cancelled cheque",
         "kyc": "Proposer's KYC", "legal_heir": "Legal heir certificate"}


def render_docs(r: dict, seconds: float) -> tuple[str, str, str, str]:
    """Case 6 (before filing) and case 7 (the insurer's query letter)."""
    if r["kind"] == "pre_filing":
        c = r["checklist"]
        rows = "".join(f"<tr class='{'wrong' if i['applies'] == 'yes' and not i['received'] else ''}'><td>{E(NAMES.get(i['kind'], i['kind']))}</td>"
                       f"<td>{'yes' if i['applies'] == 'yes' else 'only if made' if i['applies'] == 'ask' else 'no'}: {E(i['why'])}</td>"
                       f"<td>{('✓ ' + E(i['received'])) if i['received'] else ('<b>missing</b>' if i['applies'] == 'yes' else '–')}</td></tr>" for i in c["items"])
        files = "".join(f"<li>{E(f['file'])}: {E(NAMES.get(f['kind'], 'not sure, asks the family') if f['kind'] else 'not sure, asks the family')} ({f['score']:.2f})</li>" for f in c["files"])
        head = (f"<div class='sub'>Not filed yet</div><div class='owed'>File by {E(c['deadline'] or '')}</div>"
                f"<div class='sub'>{c['deadline_days']} days after discharge, as the policy wording says; {c['days_left']} days left. "
                f"{len(r['missing'])} papers the policy asks for are missing.</div><p class='sub'>What each file is (SIE bge-m3 + Qwen3-Reranker-4B, score):</p><ul>{files}</ul>")
        table = f"<table><tr><th>Document (the policy's list)</th><th>Needed for this claim?</th><th>Status</th></tr>{rows}</table>"
    else:
        rows = "".join(f"<tr class='{'' if e['on_policy_list'] else 'wrong'}'><td>{E(e['asked'])}</td>"
                       f"<td>{('yes: ' + E(NAMES.get(e['kind'], e['kind']))) if e['on_policy_list'] else '<b>no</b>: ask the insurer why'}</td>"
                       f"<td class='n'>{e['score']:.2f}</td><td>{E(e['where'] or '–')}</td></tr>" for e in r["requests"])
        head = (f"<div class='sub'>The insurer's query letter</div><div class='owed'>{sum(e['on_policy_list'] for e in r['requests'])} of {len(r['requests'])}</div>"
                f"<div class='sub'>requests are on the policy's list of claim documents. Reply asked within {r.get('reply_within_days') or '?'} days.</div>")
        table = f"<table><tr><th>The insurer asks for</th><th>On the policy's list?</th><th>Score</th><th>Where to get it</th></tr>{rows}</table>"
    m = r["messages"][0]
    msg = (f"<div class='haq'><p class='msg'>{E(m['text'])}</p><p class='sub'>{E(m['english'])}</p>"
           f"<p class='sub'>Checks: {E('; '.join(m['checks'] or m['hold_reasons']))}. Waiting for approval; nothing is sent.</p></div>")
    s = r["sie"]
    log = f"<div class='haq'><p class='sub'>{s['total_calls']} SIE calls ({s['cached_calls']} from cache), {seconds:.0f} s.</p></div>"
    return f"<div class='haq'>{head}{table}</div>", msg, "", log


def render(r: dict, seconds: float) -> tuple[str, str, str, str]:
    if r.get("kind") in ("pre_filing", "insurer_query"):
        return render_docs(r, seconds)
    if r.get("status") == "needs_sum_insured":
        m = r["messages"][0]
        card = ("<div class='haq'><div class='sub'>No amount worked out</div><h3>Haq needs the sum insured</h3>"
                "<p>The letter does not show the policy’s sum insured, and the room-rent limit is a share of it. "
                "Enter it in the box above the button and run again.</p></div>")
        return card, f"<div class='haq'><p class='msg'>{E(m['text'])}</p><p class='sub'>{E(m['english'])}</p></div>", "", f"{seconds:.0f} s"
    if r.get("status") == "needs_clearer_photo":
        u = r["unreadable"]
        m = r["messages"][0]
        card = (f"<div class='haq'><div class='sub'>No amount worked out</div><h3>Haq needs a clearer photo of the bill</h3>"
                f"<p>Haq checks that the rows it reads add up to the bill’s own Total before it audits anything. Here {E(u['why'])}, "
                f"so it stopped rather than guess.</p></div>")
        return card, f"<div class='haq'><p class='msg'>{E(m['text'])}</p><p class='sub'>{E(m['english'])}</p></div>", "", f"{seconds:.0f} s"
    a = r["audit"]
    rows = "".join(
        f"<tr class='{l['verdict']}'><td>{E(l['description'])}</td><td class='n'>{_indian(l['billed'])}</td>"
        f"<td class='n'><span class='paid'>{'not shown' if l['insurer_paid'] is None else _indian(l['insurer_paid'])}</span></td><td>{_note(l, r)}</td></tr>"
        for l in a["lines"])
    qs = "".join(f"<p class='q'><b>Asked before claiming:</b> {E(q)}</p>" for q in a.get("questions") or [])
    lr = a.get("lowest_room_question")
    if lr:
        qs += (f"<p class='q'><b>Also ask the hospital:</b> {E(lr['ask'])} "
               + "; ".join(f"Case No. {E(x['case_no'])} ({E(x['award_date'])}): “{E(x['quote'])}”" for x in lr["cites"]) + "</p>")
    summary = (f"<div class='haq'><div class='sub'>Owed to the family</div><div class='owed'>{_indian(a['recoverable_from_insurer'])}</div>"
               f"<div class='sub'>Insurer admitted {_indian(a['insurer_admitted'])}, less {a['copay']['policy_pct']:g}% co-payment "
               f"{_indian(a['copay']['insurer_deducted'] or 0)}, paid {_indian(a['insurer_paid'])} of a {_indian(a['billed'])} bill. "
               + (f"Cataract sub-limit: the insurer used {_indian(a['sublimit']['insurer_admitted'])}; the wording sets {E(a['sublimit']['basis'])} = {_indian(a['sublimit']['policy_cap'])}. "
                  if (a.get('sublimit') or {}).get('excess') else "")
               + f"Room limit read from the wording: {_indian(r['policy']['room_limit_per_day'] or 0)} a day.</div>"
               f"<table><tr><th>Line</th><th>Billed</th><th>Insurer</th><th>Haq’s check</th></tr>{rows}</table>{qs}</div>")
    msgs = "".join(
        f"<div class='msg'><div lang='{E(m['language'])}'>{E(m['text'])}</div>"
        + (f"<div class='sub' style='font-size:14px;margin-top:6px'>{E(m['english'])}</div>" if m['language'] != 'en' else "")
        + "<div>" + " ".join(f"<span class='chk'>✓ {E(c)}</span>" for c in m['checks'])
        + " ".join(f"<span class='bad'>Held: {E(h)}</span>" for h in m['hold_reasons']) + "</div>"
        + f"<div class='sub' style='font-size:13px'>Status: {E(m['status']).replace('_', ' ')}: nothing is sent from this demo.</div></div>"
        for m in r["messages"])
    voice = "".join(f"<p class='sub'><b>Voice note heard:</b> <span lang='hi'>{E(v['transcript'])}</span></p>" for v in r.get("voice") or [])
    p = r.get("precedents") or {}
    cited = ("".join(f"<li>Complaint No. {E(x['complaint_no'])}, {E(x['award_date'] or '')}: “{E(x['outcome'])}”</li>" for x in p.get("awards") or []))
    prec = (f"<p class='sub'>Real Ombudsman awards cited (found on SIE with bge-m3 and Qwen3-Reranker-4B; in {p['stats']['family_got_money']} of "
            f"{p['stats']['decided']} published room-rent awards the insurer was told to pay):</p><ul>{cited}</ul>" if cited else "")
    letter = (f"<div class='haq'>{prec}{_doc(r['grievance_draft'])}<h3>Next step: complaint to the Insurance Ombudsman (held until the 30 days are up)</h3>{_doc(r.get('ombudsman_draft') or '')}</div>" if r.get("grievance_draft")
              else "<div class='haq'><p>No letter: every deduction follows the policy.</p></div>")
    s = r["sie"]
    calls = "".join(f"<tr><td>{E(m)}</td><td class='n'>{v['calls']}</td><td class='n'>{v['seconds']:.1f}</td><td class='n'>{v['credits']:.0f}</td></tr>"
                    for m, v in s["by_model"].items())
    log = (f"<div class='haq'><p class='sub'>{s['total_calls']} SIE calls in {seconds:.0f} s, {s['total_credits']:.0f} credits "
           f"({s['cached_calls']} served from cache).</p><table><tr><th>Model on SIE</th><th>Calls</th><th>Seconds</th><th>Credits</th></tr>{calls}</table>"
           f"<details><summary>Full result JSON</summary><pre>{E(json.dumps(r['audit'], ensure_ascii=False, indent=1)[:20000])}</pre></details></div>")
    return summary, f"<div class='haq'>{voice}{msgs}</div>", letter, log


def run(bill, pharmacy, letter_file, voice, language, si_given=None, request: gr.Request = None):
    if not bill or not letter_file:
        raise gr.Error("Upload at least the hospital bill photo and the insurer's settlement letter, or pick a sample claim.")
    fwd = (request.headers.get("x-forwarded-for", "") if request else "").split(",")[0].strip()   # behind Render's proxy
    ip = fwd or (request.client.host if request and request.client else "unknown")
    msg = _allowed(ip)
    if msg:
        raise gr.Error(msg)
    with LOCK, tempfile.TemporaryDirectory() as tmp:  # noqa: SIM117
        case = Path(tmp) / "your_claim"
        inp = case / "inputs"
        inp.mkdir(parents=True)
        _jpg(bill, inp / "hospital_bill_photo.jpg")
        if pharmacy:
            _jpg(pharmacy, inp / "pharmacy_bill_photo.jpg")
        _letter(letter_file, inp)
        vn = []
        if voice:
            v = Path(tmp) / ("voice" + (Path(voice).suffix or ".wav"))
            shutil.copy(voice, v)
            vn = [v]
        sie.LEDGER.calls.clear()
        t = time.time()
        sie.WRITE_CACHE = False   # someone's own medical documents: no model response about them is kept on disk
        try:
            r = run_case(case, WORDING, date.today(), family_lang="hi" if language.startswith("H") else "en", voice_notes=vn,
                         sum_insured_given=int(si_given) if si_given else None)
        except ValueError as e:
            raise gr.Error(f"Haq could not read these documents: {e}. It expects a hospital bill with a description and an amount "
                           f"column, and a settlement letter with claimed and approved (or deducted) amounts per head, like the samples.")
        finally:
            sie.WRITE_CACHE = True
        return render(r, time.time() - t)


def sample(name, request: gr.Request = None):
    fwd = (request.headers.get("x-forwarded-for", "") if request else "").split(",")[0].strip()
    ip = "sample:" + (fwd or (request.client.host if request and request.client else "unknown"))
    q = RECENT.setdefault(ip, deque())
    now = time.time()
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= 30:
        raise gr.Error("Too many sample runs from here in the last hour. Try again later.")
    q.append(now)
    cid = SAMPLES[name]
    d = ROOT / "samples" / cid
    with LOCK:
        sie.LEDGER.calls.clear()
        t = time.time()
        voice = [ROOT / "samples/voice/vn1_elevenlabs_pratima.mp3"] if cid == "c1_kavita" else None
        lang = json.loads((d / "case.json").read_text())["family"]["language"]
        if cid in ("c6_sunita", "c7_imran"):
            from haq import documents
            fn = documents.pre_filing if cid == "c6_sunita" else documents.insurer_query
            r = fn(d, WORDING, date(2026, 12, 7), lang)
        else:
            r = run_case(d, WORDING, date(2026, 12, 7), family_lang=lang, voice_notes=voice)
        return render(r, time.time() - t)


def files_of(name):
    d = ROOT / "samples" / SAMPLES[name] / "inputs"
    return [str(f) for f in sorted(d.iterdir())]


# Uploaded files are deleted from Gradio's temp folder within ten minutes (they are copied to a temporary folder for the
# run, which is removed when the run ends).
with gr.Blocks(title="Haq: a health claim, from admission to Ombudsman", delete_cache=(600, 600)) as demo:
    gr.Markdown("# Haq <span lang='hi'>हक़</span>\nThe claims desk for insurance advisors: Haq goes with a family's health claim from the admission desk to the Ombudsman. "
                "Here you can run its main step live on Superlinked SIE: check a short settlement against the policy. "
                "The policy is Go Digit's Arogya Sanjeevani wording (UIN GODHLIP24179V022324). Sample claims are synthetic. "
                "Nothing is sent to anyone. [Code](https://github.com/oscarosk/haq-claim-agent) · "
                "[On Telegram: @haq_claim_bot](https://t.me/haq_claim_bot) · [The claim, start to end](https://oscarosk.github.io/haq-claim-agent/) · [Claims desk demo](https://oscarosk.github.io/haq-claim-agent/#c1_kavita)")
    with gr.Tab("Try a sample claim"):
        pick = gr.Dropdown(list(SAMPLES), value=list(SAMPLES)[0], label="Sample claim")
        go_s = gr.Button("Audit this claim", variant="primary")
        dl = gr.Files(label="The sample's documents (download them, edit them, upload them in the next tab)")
    with gr.Tab("Upload your own documents"):
        gr.Markdown("Upload a hospital bill photo and the settlement letter. Haq works best on documents laid out like the samples "
                    "(a bill table with Particulars / Amount, a letter table with Head / Claimed / Approved). Real bills vary; "
                    f"if it cannot read them it will say so rather than guess. Live runs are limited to {PER_IP_PER_HOUR} an hour per visitor.")
        with gr.Row():
            bill = gr.Image(type="filepath", label="Hospital bill (photo)")
            pharm = gr.Image(type="filepath", label="Pharmacy bill (photo, optional)")
        letter = gr.File(label="Insurer's settlement letter (PDF or photo)", file_types=[".pdf", ".jpg", ".jpeg", ".png"], type="filepath")
        with gr.Row():
            voice = gr.Audio(sources=["microphone", "upload"], type="filepath", label="Voice note in Hindi or Hinglish (optional)")
            lang = gr.Radio(["Hindi", "English"], value="Hindi", label="Reply to the family in")
            si_in = gr.Number(label="Sum insured in rupees (only if the letter doesn't show it)", value=None, precision=0)
        go_u = gr.Button("Audit my claim", variant="primary")
    with gr.Row():
        with gr.Column(scale=3):
            out_sum = gr.HTML(label="Settlement, checked")
        with gr.Column(scale=2):
            out_msg = gr.HTML(label="Reply to the family")
    with gr.Accordion("Letter to the insurer, and the Ombudsman complaint", open=False):
        out_letter = gr.HTML()
    with gr.Accordion("Every SIE call in this run", open=False):
        out_log = gr.HTML()
    outs = [out_sum, out_msg, out_letter, out_log]
    go_s.click(sample, pick, outs)
    pick.change(files_of, pick, dl)
    demo.load(files_of, pick, dl)
    go_u.click(run, [bill, pharm, letter, voice, lang, si_in], outs)

def serve_with_telegram(port: int) -> None:
    """The same web app, plus the Telegram webhook. Used only when TELEGRAM_BOT_TOKEN is set."""
    import sys

    import uvicorn
    from fastapi import FastAPI

    import telegram_bot as tg
    tg.APP = sys.modules[__name__]
    api = FastAPI()

    @api.post("/telegram/{secret}")
    async def telegram(secret: str, request: Request):
        if secret != tg.SECRET or request.headers.get("x-telegram-bot-api-secret-token") != tg.SECRET:
            return {"ok": False}
        tg.on_update(await request.json())
        return {"ok": True}

    demo.queue(default_concurrency_limit=1, max_size=20)
    app = gr.mount_gradio_app(api, demo, path="/", css=CSS, theme=gr.themes.Soft(primary_hue="blue"))
    url = os.environ.get("HAQ_PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL", "")
    threading.Thread(target=tg.register, args=(url,), daemon=True).start()
    uvicorn.run(app, host="0.0.0.0", port=port)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7860))
    if os.environ.get("TELEGRAM_BOT_TOKEN"):
        serve_with_telegram(port)
    else:
        demo.queue(default_concurrency_limit=1, max_size=20).launch(server_name="0.0.0.0", server_port=port, css=CSS, theme=gr.themes.Soft(primary_hue="blue"))
