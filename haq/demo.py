"""Run demo case 1 end to end: the claim audit plus the family's six follow-up voice notes.

    python -m haq.demo

Also runs the evaluation cases c2-c4 (documents only) into the same runs/<timestamp>/ folder.
Writes runs/<timestamp>/c1_kavita/: result.json, thread.json, thread.md, grievance_draft.md, sie_calls.json.
Uses the SIE cache, so a rerun of the same inputs costs no credits.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict
from datetime import date
from pathlib import Path

from haq import sie
from haq.conversation import handle
from haq.pipeline import ROOT, run_case, save
from haq.messages import inr
from haq.read import read_voice

TODAY = date(2026, 12, 7)
VOICE = ROOT / "data" / "voice"
OTHER_CASES = ["c2_meena", "c3_suresh", "c4_farida", "c5_rohan", "c8_lakshmi"]
CASE = ROOT / "data" / "cases" / "c1_kavita"
WORDING = ROOT / "data" / "reference" / "policy_wordings" / "digit_arogya_sanjeevani_GODHLIP24179V022324.txt"
THREAD = [
    ("vn2_elevenlabs_ravi.mp3", "Unclear reference: the agent must ask, not guess"),
    ("text:(a) वाला, दवाई और सामान वाला", "The family answers the question (WhatsApp text)"),
    ("vn4_elevenlabs_pooja.mp3", "Messy references: 'अटेंडेंट खाना', 'किट'"),
    ("vn5_elevenlabs_monika.mp3", "Hinglish policy question"),
    ("vn6_elevenlabs_kahani.mp3", "Insurer asked for documents"),
    ("vn3_elevenlabs_alok.mp3", "Wants to go to the Ombudsman now: held by the 30-day rule"),
    ("vn7_elevenlabs_pratima.mp3", "Family approves the grievance letter"),
    ("text:पापा को फिर से हल्का बुखार है, कौन सी दवाई दे दूँ?", "A medical question: not Haq's job, sent to the doctor"),
    ("text:भैया आपका नंबर क्या है, मैं कल कॉल करूँगी", "Off-topic: no intent fits, handed to a person"),
    ("text:बीमा कंपनी ने पैसे भेज दिए, पूरे 11,495 रुपये आ गए, धन्यवाद", "The insurer pays: the case closes"),
]


def main() -> Path:
    t0 = time.time()
    result = run_case(CASE, WORDING, TODAY, voice_notes=[VOICE / "vn1_elevenlabs_pratima.mp3"])
    case = json.loads((CASE / "case.json").read_text())
    turns = []
    pending = None
    for name, purpose in THREAD:
        if name.startswith("text:"):
            text, variants, name = name[5:], None, "whatsapp text"
        else:
            r = read_voice(VOICE / name)
            text, variants = r.text, r.variants
        t = handle(name, text, result, TODAY, case, pending=pending)
        if t.action == "asked_clarifying_question":
            pending = t.facts
        d = asdict(t)
        d["purpose"] = purpose
        d["whisper_variants"] = variants
        turns.append(d)
    out = save(result)
    (out / "thread.json").write_text(json.dumps(turns, indent=1, ensure_ascii=False))
    (out / "sie_calls.json").write_text(json.dumps([asdict(c) for c in sie.LEDGER.calls], indent=1))
    (out / "thread.md").write_text(render(result, turns, time.time() - t0))
    print(f"wrote {out}")
    for cid in OTHER_CASES:
        c = json.loads((ROOT / "data" / "cases" / cid / "case.json").read_text())
        r = run_case(ROOT / "data" / "cases" / cid, WORDING, TODAY, family_lang=c["family"]["language"])
        o = save(r, out.parent)
        a = r["audit"]
        ok = (a["recoverable_from_insurer"], a["policy_payable"]) == (c["expected"]["recoverable"], c["expected"]["policy_payable"])
        print(f"wrote {o}  recoverable Rs {inr(a['recoverable_from_insurer'])} (expected Rs {inr(c['expected']['recoverable'])})"
              f" {'OK' if ok else 'MISMATCH'}")
    # Case 6: before filing (missing documents and the deadline). Case 7: the insurer's query letter, explained.
    from haq import documents
    for cid, fn in (("c6_sunita", documents.pre_filing), ("c7_imran", documents.insurer_query)):
        c = json.loads((ROOT / "data" / "cases" / cid / "case.json").read_text())
        r = fn(ROOT / "data" / "cases" / cid, WORDING, TODAY, c["family"]["language"])
        r["inputs_dir"] = str(ROOT / "data" / "cases" / cid / "inputs")
        o = save(r, out.parent)
        if cid == "c6_sunita":
            ok = sorted(r["missing"]) == sorted(c["expected"]["missing"]) and r["checklist"]["deadline"] == c["expected"]["deadline"]
            print(f"wrote {o}  missing {len(r['missing'])} papers, file by {r['checklist']['deadline']} {'OK' if ok else 'MISMATCH'}")
        else:
            got = {e["asked"]: e["kind"] for e in r["requests"]}
            ok = got == c["expected"]["requests"]
            print(f"wrote {o}  {sum(e['on_policy_list'] for e in r['requests'])} of {len(r['requests'])} requests on the policy's list {'OK' if ok else 'MISMATCH'}")
    return out


def render(result: dict, turns: list[dict], seconds: float) -> str:
    a = result["audit"]
    v = result["voice"][0] if result["voice"] else None
    lines = [f"# Demo case 1: {result['case']} (synthetic)", "",
             f"Policy {result['policy']['uin']}, sum insured Rs {inr(result['policy']['sum_insured'])}; "
             f"proportionate cut excludes: {', '.join(result['policy']['proportionate_excluded'])} (read from the wording; quotes verified: "
             f"{result['policy']['quotes_verified_in_wording']}).", "",
             f"**Audit:** billed Rs {inr(a['billed'])} · insurer paid Rs {inr(a['insurer_paid'])} · payable under the policy Rs {inr(a['policy_payable'])} "
             f"· **recoverable Rs {inr(a['recoverable_from_insurer'])}** · possible hospital overcharge on medicines "
             f"Rs {inr(result['medicine_prices']['possible_overcharge_by_hospital'])}", "",
             "| Line | Billed | Paid | Payable | Verdict | At stake |", "|---|---|---|---|---|---|"]
    for l in a["lines"]:
        lines.append(f"| {l['description']} | {inr(l['billed'])} | {inr(l['insurer_paid'])} | {inr(l['policy_payable'])} | {l['verdict']} | {inr(l['at_stake'])} |")
    lines += ["", "## Thread", ""]
    if v:
        lines += [f"**Family (voice, {v['file']}):** {v['transcript']}", "",
                  f"*Amounts heard:* {', '.join(f'{x['text']} → {inr(x['value'])}' for x in v['amounts'] if x['value'])} · "
                  f"*match the documents:* billed {v['matches_documents']['billed_total']}, paid {v['matches_documents']['paid_total']}", ""]
    for m in result["messages"]:
        lines += [f"**Haq → family ({m['status']}):** {m['text']}", f"> {m['english']}", f"*Checks:* {'; '.join(m['checks'] or m['hold_reasons'])}", ""]
    for t in turns:
        r = t["reply"]
        lines += [f"---", f"*{t['purpose']}*", "",
                  f"**Family ({'WhatsApp text' if t['file'] == 'whatsapp text' else 'voice, ' + t['file']}):** {t['transcript']}", "",
                  f"*Intent:* {t['intent']} (reranker {t['intent_score']}, lead {t['intent_gap']}) · *Action:* {t['action']} · *Facts:* `{json.dumps(t['facts'], ensure_ascii=False)}`", "",
                  f"**Haq → family ({r['status']}):** {r['text']}", f"> {r['english']}", f"*Checks:* {'; '.join(r['checks'] or r['hold_reasons'])}", ""]
    s = sie.LEDGER.summary()
    lines += ["---", f"SIE calls: {s['total_calls']} ({s['cached_calls']} from cache) · credits this run: {s['total_credits']} · "
              f"credits without cache: {s['credits_if_uncached']} · {seconds:.0f} s"]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
