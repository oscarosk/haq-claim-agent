"""Render every still of the demo video at 1920x1080."""
import base64
import glob
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

R = Path("/home/claude/haq-claim-agent")
OUT = Path("/home/claude/video/png")
OUT.mkdir(exist_ok=True)
RUN = Path(sorted(glob.glob(str(R / "runs/*/c1_kavita")))[-1])
res = json.loads((RUN / "result.json").read_text())
thread = json.loads((RUN / "thread.json").read_text())
live = json.loads(Path(R / "scratch/live_c1.json").read_text()) if (R / "scratch/live_c1.json").exists() else None


def img(p):
    ext = "png" if str(p).endswith("png") else "jpeg"
    return f"data:image/{ext};base64," + base64.b64encode(Path(p).read_bytes()).decode()


CSS = """
*{box-sizing:border-box}body{margin:0;width:1920px;height:1080px;background:#0e1621;color:#e8edf3;
font-family:'Poppins','Noto Sans Devanagari',sans-serif;overflow:hidden}
.wrap{padding:80px 110px;height:100%;display:flex;flex-direction:column}
.k{color:#f5a524;font-weight:600;letter-spacing:.14em;text-transform:uppercase;font-size:24px;margin-bottom:18px}
h1{font-size:66px;line-height:1.12;margin:0 0 28px;font-weight:600}
p{font-size:30px;line-height:1.5;color:#b9c4d0;margin:0 0 18px}
.hi{font-family:'Noto Sans Devanagari','Poppins';}
.card{background:#162232;border:1px solid #24364b;border-radius:18px;padding:30px 36px}
.row{display:flex;gap:36px}
table{border-collapse:collapse;width:100%;font-size:27px}
td,th{padding:13px 18px;border-bottom:1px solid #24364b;text-align:left}th{color:#8fa3b8;font-weight:500;font-size:22px;text-transform:uppercase;letter-spacing:.06em}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.ok{color:#3ecf8e}.bad{color:#ff6b6b}.amber{color:#f5a524}
tr.w td{background:rgba(255,107,107,.08)}
.pill{display:inline-block;padding:6px 18px;border-radius:999px;font-size:22px;font-weight:600;margin-right:10px}
.pg{background:rgba(62,207,142,.15);color:#3ecf8e}.pa{background:rgba(245,165,36,.15);color:#f5a524}.pr{background:rgba(255,107,107,.15);color:#ff6b6b}
.mono{font-family:'DejaVu Sans Mono',monospace}
.foot{position:absolute;bottom:34px;left:110px;font-size:20px;color:#5f7389}
"""


def page(body, foot="Haq · synthetic demo case · Superlinked SIE"):
    return f"<html><head><style>{CSS}</style></head><body><div class='wrap'>{body}</div><div class='foot'>{foot}</div></body></html>"


S = {}
a = res["audit"]

S["s01"] = page("""<div style='margin:auto 0'><div class='k'>Infer-a-Thon · Track 1 · Agentic Businesses in India</div>
<h1 style='font-size:150px;margin-bottom:10px'>Haq <span class='hi amber' style='font-size:120px'>हक़</span></h1>
<p style='font-size:40px;color:#e8edf3'>Get back what your health insurer wrongly cut.</p>
<p>Reads the bills, checks every deduction against the policy, explains it in Hindi,<br>and drafts the grievance — nothing is sent until a person approves.</p></div>""", "Built on Superlinked SIE · MIT licence")

S["s02"] = page(f"""<div class='k'>Input · what arrives on WhatsApp</div><h1>Kavita's father: 5 days in hospital, ₹1,58,000 bill</h1>
<div class='row' style='flex:1;align-items:flex-start'>
<div style='text-align:center'><img src='{img("bill.jpg")}' style='height:500px;border-radius:10px;transform:rotate(-2deg)'><p style='font-size:22px'>hospital bill · phone photo</p></div>
<div style='text-align:center'><img src='{img("pharm.jpg")}' style='height:500px;border-radius:10px;transform:rotate(1.5deg)'><p style='font-size:22px'>pharmacy bill · phone photo</p></div>
<div style='text-align:center'><img src='{img("letter-1.png")}' style='height:500px;border-radius:10px'><p style='font-size:22px'>settlement letter · PDF</p></div>
<div class='card' style='width:400px;flex-shrink:0;height:500px'><div class='k' style='font-size:20px'>🎙 Voice note · Hindi</div>
<div style='display:flex;gap:5px;align-items:center;height:80px'>{''.join(f"<div style='width:9px;height:{18+((i*37)%60)}px;background:#f5a524;border-radius:4px'></div>" for i in range(30))}</div>
<p class='hi' style='font-size:25px;color:#e8edf3'>"बीमा कंपनी ने सिर्फ एक लाख बारह हज़ार दिये हैं… कमरा छे हजार रुपे रोज़ का था। क्या ये सही है?"</p></div></div>""")

v = res["voice"][0]
amts = "".join(f"<tr><td class='hi'>{x['text']}</td><td class='n amber'>{x['value']:,}</td></tr>" for x in v["amounts"])
S["s02b"] = page(f"""<div class='k'>Playing: Kavita's voice note (synthetic voice, ElevenLabs)</div>
<div class='card hi' style='font-size:36px;line-height:1.6;color:#e8edf3'>{v['transcript']}</div>
<div class='row' style='margin-top:36px'><div class='card' style='flex:1'><div class='k' style='font-size:20px'>Transcribed on SIE · openai/whisper-large-v3-turbo</div>
<p style='font-size:24px'>Hindi number words parsed in Python, misspellings included</p></div>
<div class='card' style='flex:1'><table>{amts}</table></div></div>""")

# s03: live SIE run, progressive frames
calls = live["calls"] if live else json.loads((RUN / "sie_calls.json").read_text())[:23]
lines = []
for c in calls:
    cr = c["credits"] if not c["cached"] else c["note_credits"]
    lines.append(f"<div><span class='amber'>{c['op']:<17}</span> {c['model']:<34} <span class='ok'>{c['seconds']:>6.1f}s</span>{' <span style="color:#5f7389">(cold start)</span>' if c['seconds']>60 else '             '}  {cr or 0:>6.0f} cr</div>")
total_s = live["seconds"] if live else 0
total_cr = sum((c["credits"] or 0) for c in calls) if live else sum((c["note_credits"] or 0) for c in calls)
steps = [6, 12, 18, len(lines)]
for k, n in enumerate(steps):
    tail = (f"<div style='margin-top:16px;color:#e8edf3'>✔ {len(calls)} SIE calls · {total_s:.0f} s · {total_cr:,.0f} credits · "
            f"recoverable ₹{a['recoverable_from_insurer']:,}</div>") if n == len(lines) else "<div class='amber'>▌</div>"
    S[f"s03_{k}"] = page(f"""<div class='k'>Live run · every perception and language step on SIE Serverless</div>
<h1 style='font-size:48px'>python -m haq.demo &nbsp;<span style='color:#5f7389;font-size:30px'>(cache off)</span></h1>
<div class='card mono' style='font-size:22px;line-height:1.55;white-space:pre;flex:1;overflow:hidden'>{''.join(lines[max(0, n - 17):n])}{tail}</div>""",
                          "LightOnOCR · docling · Whisper · bge-m3 · Qwen3-Reranker · Hy-MT2 · Qwen3Guard")

S["s04"] = page("""<div class='k'>The rules come from the policy wording · Go Digit Arogya Sanjeevani GODHLIP24179V022324</div>
<h1>Read from the wording, quoted word for word</h1>
<div class='card' style='margin-bottom:22px'><span class='pill pg'>✔ verified</span><b>Room limit</b><p style='margin-top:12px'>"…up to 2% of the sum insured subject to maximum of Rs.5000/-, per day" → ₹4,000/day on ₹2,00,000</p></div>
<div class='card' style='margin-bottom:22px'><span class='pill pg'>✔ verified</span><b>Proportionate deduction — exceptions</b><p style='margin-top:12px'>"…with the exception of cost of pharmacy and consumables, cost of implants and medical devices and cost of diagnostics…"</p></div>
<div class='card'><span class='pill pg'>✔ verified</span><b>Co-payment</b><p style='margin-top:12px'>"Each and every claim under the Policy shall be subject to a Co-payment of 5%…"</p></div>""")

rows = ""
for l in a["lines"]:
    cls = " class='w'" if l["verdict"] == "wrong" else ""
    vv = f"<span class='bad'>wrong · ₹{l['at_stake']:,}</span>" if l["verdict"] == "wrong" else "<span class='ok'>correct</span>"
    rows += f"<tr{cls}><td>{l['description'].split('(')[0]}</td><td class='n'>{l['billed']:,}</td><td class='n'>{l['insurer_paid']:,}</td><td class='n'>{l['policy_payable']:,}</td><td>{vv}</td></tr>"
S["s05"] = page(f"""<div class='k'>Audit · plain Python decides every rupee (haq/rules.py)</div>
<table><tr><th>Line</th><th class='n'>Billed</th><th class='n'>Insurer</th><th class='n'>Policy says</th><th>Verdict</th></tr>{rows}</table>
<div class='row' style='margin-top:30px;align-items:center'><div style='font-size:34px'>Short-paid ₹{a['short_paid_before_copay']:,} − 5% co-pay =</div>
<div style='font-size:64px;font-weight:700' class='amber'>₹{a['recoverable_from_insurer']:,} recoverable</div></div>""")

m = res["messages"][0]
chk = "".join(f"<div style='font-size:26px;margin:8px 0'><span class='ok'>✔</span> {c}</div>" for c in m["checks"])
S["s06"] = page(f"""<div class='k'>Reply to the family · tencent/Hy-MT2-1.8B on SIE</div>
<div class='row' style='align-items:flex-start'><div class='card hi' style='flex:1.5;font-size:31px;line-height:1.65;color:#e8edf3'>{m['text']}</div>
<div style='flex:1'><div class='card' style='margin-bottom:24px'>{chk}</div>
<div class='card'><span class='pill pa'>pending_approval</span><p style='margin-top:14px;font-size:24px'>Nothing is sent until a person approves. Grievance letter drafted alongside.</p></div></div></div>""")

t2 = thread[0]
ta = thread[1]
S["s07"] = page(f"""<div class='k'>Unclear voice note · ask, don't guess</div>
<div class='card hi' style='font-size:28px;line-height:1.6;color:#e8edf3;margin-bottom:28px'>🎙 {t2['transcript']}</div>
<div class='row'><div class='card' style='flex:1'><p style='font-size:24px'>Qwen3-Reranker-4B: intent <b>asks_about_bill_items</b> · "8-9000" → range ₹8,000–9,000 · two combinations fit</p>
<p class='amber' style='font-size:28px'>(a) Pharmacy + consumables: ₹8,100 &nbsp; (b) OT + consumables: ₹8,667</p></div>
<div class='card hi' style='flex:1;font-size:27px;line-height:1.6'>{t2['reply']['text']}<br><span class='pill pa' style='margin-top:12px'>asked_clarifying_question</span></div></div>
<div class='row' style='margin-top:26px'><div class='card hi' style='flex:1;font-size:28px'>💬 {ta['transcript']}</div>
<div class='card hi' style='flex:2;font-size:26px;line-height:1.6'>{ta['reply']['text']} <span class='pill pg'>resolved_reference</span></div></div>""")

t3 = [t for t in thread if t["action"] == "held_by_rule"][0]
S["s08"] = page(f"""<div class='k'>Held by a rule · Insurance Ombudsman Rules, 2017</div>
<div class='card hi' style='font-size:32px;line-height:1.6;color:#e8edf3;margin-bottom:30px'>🎙 {t3['transcript']}</div>
<div class='row' style='align-items:center;margin-bottom:30px'>
<div class='card' style='flex:1;text-align:center'><div style='font-size:24px;color:#8fa3b8'>Grievance sent</div><div style='font-size:46px'>25 Nov</div></div>
<div style='font-size:40px' class='amber'>→ 12 days →</div>
<div class='card' style='flex:1;text-align:center'><div style='font-size:24px;color:#8fa3b8'>Today</div><div style='font-size:46px'>7 Dec</div></div>
<div style='font-size:40px' class='amber'>→</div>
<div class='card' style='flex:1;text-align:center;border-color:#f5a524'><div style='font-size:24px;color:#8fa3b8'>Ombudsman from</div><div style='font-size:46px' class='amber'>25 Dec</div></div></div>
<div class='card hi' style='font-size:27px;line-height:1.6'>{t3['reply']['text']} <span class='pill pr'>held_by_rule</span></div>
<p style='margin-top:22px;font-size:26px'>The Ombudsman complaint is already drafted with the particulars Rule 14 asks for, and held until 25 Dec.</p>""")

lim = [t for t in thread if t["action"] in ("redirected_to_doctor", "handed_to_person", "case_closed")]
pills = {"redirected_to_doctor": "pa", "handed_to_person": "pa", "case_closed": "pg"}
S["s08c"] = page("<div class='k'>Knows its limits</div><h1 style='font-size:54px'>Not every message is about the claim</h1>" + "".join(
    f"<div class='row' style='margin-bottom:22px'><div class='card hi' style='flex:1;font-size:27px'>💬 {t['transcript']}</div>"
    f"<div class='card' style='flex:1.4'><p class='hi' style='font-size:24px;color:#e8edf3;margin-bottom:10px'>{t['reply']['text']}</p>"
    f"<span class='pill {pills[t['action']]}'>{t['action']}</span><span style='font-size:20px;color:#8fa3b8'> intent score {t['intent_score']}</span></div></div>"
    for t in lim))

S["s09"] = page("""<div class='k'>Five cases · 3 formats (photo, PDF, voice) · 2 languages</div>
<table><tr><th>Case</th><th>What it tests</th><th class='n'>Recoverable</th><th></th></tr>
<tr><td>c1 Kavita</td><td>Exempt heads cut · ask · rule hold · approval (Hindi voice)</td><td class='n'>₹11,495</td><td class='ok'>✔ exact</td></tr>
<tr><td>c2 Meena</td><td>Room within limit, insurer used the wrong limit</td><td class='n'>₹9,183</td><td class='ok'>✔ exact</td></tr>
<tr><td>c3 Suresh</td><td>Insurer was right — nothing to claim (English)</td><td class='n'>₹0</td><td class='ok'>✔ exact</td></tr>
<tr><td>c4 Farida</td><td>Proportionate cut on pharmacy, diagnostics, implant</td><td class='n'>₹18,881</td><td class='ok'>✔ exact</td></tr>
<tr><td>c5 Rohan</td><td>Letter merges two heads → asks insurer for breakup</td><td class='n'>₹2,216 + 1 question</td><td class='ok'>✔ exact</td></tr></table>
<p style='margin-top:30px'>All people, hospitals and insurers fictional; policy wording real.</p>""")

S["s10"] = page("""<div class='k'>Proof · eval/</div>
<div class='row' style='flex:1'><div class='card' style='flex:1'><b style='font-size:30px'>20 blind claims, written without seeing our code</b>
<table style='margin-top:14px'><tr><td>Set B, first run</td><td class='n bad'>2/10</td></tr><tr><td>Set C, first run</td><td class='n bad'>5/10</td></tr>
<tr><td>Both, after the bugs they exposed were fixed</td><td class='n ok'>16/20</td></tr><tr><td>Within ₹1</td><td class='n ok'>+2</td></tr></table>
<p style='margin-top:16px;font-size:24px'>Messy phone photos (tilt, shadow, dim, blur, sideways): <span class='ok'>30/30</span>.<br>
Too blurry to read: <span class='ok'>0 wrong amounts</span> — Haq asks for another photo.</p></div>
<div class='card' style='flex:1'><b style='font-size:30px'>118 real Ombudsman awards</b>
<table style='margin-top:14px'><tr><td>Frontier alone</td><td class='n'>74%</td></tr><tr><td>Frontier + SIE precedents</td><td class='n'>78%</td></tr>
<tr><td>27B on SIE + precedents</td><td class='n'>73% · <span class='bad'>32 confident-wrong</span></td></tr><tr><td>Always "family wins"</td><td class='n amber'>81%</td></tr></table>
<p style='margin-top:18px;font-size:24px'>Nobody predicts verdicts. So Haq never guesses your chances — it shows the rupee gap and the clause.</p></div></div>""")

S["s10b"] = page(f"""<div class='k'>Beyond the audit</div>
<div class='row' style='align-items:flex-start'>
<div class='card' style='flex:1.1'><b style='font-size:29px'>Real awards, quoted exactly</b>
<p style='font-size:22px;margin-top:12px'>Found on SIE (bge-m3 → Qwen3-Reranker-4B) among 55 decided room-rent awards. In 48 the insurer was told to pay.</p>
<p style='font-size:23px;color:#e8edf3;margin-top:8px'><span class='mono amber'>BNG-G-051-1617-0796</span> · 10.05.2017<br>“Hence, claim was ALLOWED.”</p>
<p style='font-size:23px;color:#e8edf3'><span class='mono amber'>AHD-G-049-1617-1080</span> · 06/02/2017<br>“…the complaint was admitted to the claim amount of Rs.35,096/-…”</p></div>
<div class='card' style='flex:1'><b style='font-size:29px'>Sealed evidence</b>
<p style='font-size:22px;margin-top:12px'>SHA-256 of every document and every file Haq wrote, signed with Ed25519.</p>
<p class='mono' style='font-size:21px;color:#e8edf3;line-height:1.7'>$ python -m haq.seal verify c1_kavita<br><span class='ok'>intact and signed by Haq</span><br>
<span style='color:#8fa3b8'># change ₹11,495 → ₹21,495</span><br><span class='bad'>NOT VALID: grievance_draft.md changed</span></p></div>
<div class='card' style='flex:1.15'><b style='font-size:29px'>Before admission</b>
<p style='font-size:22px;margin:12px 0 6px'>Sum insured ₹3,00,000 → room limit ₹5,000 a day. Four days; ₹60,000 doctors and OT; ₹40,000 medicines and tests.</p>
<table style='font-size:23px'><tr><th>Room a day</th><th class='n'>You pay extra</th></tr>
<tr><td>₹2,500</td><td class='n ok'>nothing</td></tr><tr><td>₹4,500</td><td class='n ok'>nothing</td></tr>
<tr class='w'><td>₹6,000</td><td class='n bad'>₹14,000</td></tr><tr class='w'><td>₹9,000</td><td class='n bad'>₹42,667</td></tr></table>
<p style='font-size:20px;margin-top:12px'>A room ₹1,000 over the limit costs ₹14,000, because doctors and OT are cut in the same proportion.</p></div>
</div>""")

S["s11"] = page("""<div style='margin:auto 0'><h1 style='font-size:120px'>Haq <span class='hi amber' style='font-size:100px'>हक़</span></h1>
<p style='font-size:36px;color:#e8edf3' class='mono'>github.com/oscarosk/haq-claim-agent</p><p style='font-size:30px;color:#e8edf3'>Try it live: haq-xd91.onrender.com</p>
<p>MIT licence · Superlinked has permission to republish this project as an example.</p>
<p style='font-size:24px'>Narration: synthetic voice (OpenAI TTS). Voice notes: synthetic voices (ElevenLabs). All cases synthetic.</p></div>""", "Built on Superlinked SIE")

only = sys.argv[1:]
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome")
    pg = b.new_page(viewport={"width": 1920, "height": 1080})
    for k, html in S.items():
        if only and k not in only:
            continue
        pg.set_content(html)
        pg.wait_for_timeout(150)
        pg.screenshot(path=str(OUT / f"{k}.png"))
    b.close()
print("rendered", len(S))
