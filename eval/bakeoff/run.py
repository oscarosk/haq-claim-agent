"""Model bake-off per step, on Haq's own inputs, live on SIE Serverless (cache off for honest timings).

  ocr        bill and pharmacy photos of the 5 cases -> haq.pipeline parsers -> fields right vs case.json
  translate  every English reply Haq sent in the demo runs -> Hindi; numbers kept, Devanagari, meaning
             (bge-m3 cross-lingual cosine between the English and the Hindi: no back-translator to favour anyone)
  intent     16 family messages with a hand label -> reranker intent with the 0.3 floor

Only one thing changes per row: the model. Prompts, parsers and thresholds are the ones in the product.
Writes eval/bakeoff/results_<step>.json and eval/bakeoff/RESULTS.md.

    HAQ_NO_CACHE=1 python eval/bakeoff/run.py [ocr|translate|intent ...]
"""
from __future__ import annotations

import glob
import io
import json
import re
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv  # noqa: E402
load_dotenv(ROOT / ".env")
from sie_sdk.types import Item  # noqa: E402

from haq import sie  # noqa: E402
from haq.conversation import INTENTS  # noqa: E402
from haq.messages import _numbers, glossary_for  # noqa: E402
from haq.pipeline import parse_bill, parse_pharmacy  # noqa: E402
from haq.read import _png  # noqa: E402

HERE = Path(__file__).parent
RUN = Path(sorted(glob.glob(str(ROOT / "runs/*/")))[-1])
CASES = ["c1_kavita", "c2_meena", "c3_suresh", "c4_farida", "c5_rohan"]
norm = lambda s: re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def timed(op, model, *a, **k):
    n = len(sie.LEDGER.calls)
    t = time.time()
    r = sie.call(op, model, *a, **k)
    c = sie.LEDGER.calls[n:]
    return r, time.time() - t, sum((x.credits or x.note_credits or 0) for x in c)


# --- OCR --------------------------------------------------------------------------------------------

def ocr_text(r: dict) -> str:
    ents = r.get("entities") or []
    for e in ents:
        if e.get("label") == "markdown" and e.get("text"):
            return e["text"]
    if ents and ents[0].get("text"):
        return "\n".join(e.get("text", "") for e in ents)
    d = r.get("data") or {}
    return d.get("markdown") or d.get("text") or ""


def ocr(models):
    out = {}
    for m in models:
        right = total = 0
        secs = cred = 0.0
        errs = []
        for cid in CASES:
            case = json.loads((ROOT / "data/cases" / cid / "case.json").read_text())
            inp = ROOT / "data/cases" / cid / "inputs"
            for photo, want in (("hospital_bill_photo.jpg", case["bill"]), ("pharmacy_bill_photo.jpg", case["pharmacy_items"])):
                try:
                    r, s, c = timed("extract", m, Item(images=[_png(inp / photo)]))
                    secs += s
                    cred += c
                    md = ocr_text(r)
                    rows = parse_bill(md) if photo.startswith("hospital") else parse_pharmacy(md)
                except Exception as e:
                    rows = []
                    errs.append(f"{cid}/{photo}: {type(e).__name__}: {str(e)[:80]}")
                for i, w in enumerate(want):
                    g = rows[i] if i < len(rows) else {}
                    fields = [(norm(w["description"]), norm(g.get("description", "")))]
                    if photo.startswith("hospital"):
                        fields.append((w["amount"], g.get("amount")))
                    else:
                        fields += [(float(w["qty"]), float(g["qty"]) if g.get("qty") is not None else None),
                                   (float(w["rate"]), float(g["rate"]) if g.get("rate") is not None else None)]
                    for a, b in fields:
                        total += 1
                        right += a == b
        out[m] = {"fields_right": right, "fields": total, "seconds": round(secs, 1), "credits": round(cred), "errors": errs}
        print("ocr", m, out[m])
    return out


# --- translation ------------------------------------------------------------------------------------

def sources() -> list[str]:
    s = []
    for cid in CASES:
        r = json.loads((RUN / cid / "result.json").read_text())
        s += [m["english"] for m in r["messages"] if m["language"] == "hi"]
        th = RUN / cid / "thread.json"
        if th.exists():
            s += [t["reply"]["english"] for t in json.loads(th.read_text())]
    return list(dict.fromkeys(s))


def prompt(text):
    return (f"Translate the following text into Hindi. Keep every number exactly as written. {glossary_for(text)} "
            f"Use everyday spoken Hindi. Output only the translation.\n\n{text}")


def to_hindi(model, text):
    if model.startswith("google/madlad"):
        r, s, c = timed("generate", model, "<2hi> " + text, max_new_tokens=400)
        return str(r.get("text", "")).strip(), s, c
    kw = {"max_completion_tokens": 900, "temperature": 0.0}
    r, s, c = timed("chat_completions", model, [{"role": "user", "content": prompt(text)}], **kw)
    out = r["choices"][0]["message"]["content"] or ""
    out = re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip()
    return out, s, c


def cosine(a, b):
    v = sie.call("encode", "BAAI/bge-m3", [Item(text=a), Item(text=b)], use_cache=True)
    x, y = (np.array(z["dense"], dtype=np.float32) for z in v)
    return float(x @ y / (np.linalg.norm(x) * np.linalg.norm(y)))


def translate(models):
    src = sources()
    out = {}
    for m in models:
        rows = []
        for e in src:
            try:
                hi, s, c = to_hindi(m, e)
            except Exception as ex:
                rows.append({"en": e, "error": f"{type(ex).__name__}: {str(ex)[:120]}"})
                continue
            letters = [ch for ch in hi if ch.isalpha()]
            deva = sum(1 for ch in letters if "ऀ" <= ch <= "ॿ") / max(1, len(letters))
            rows.append({"en": e, "hi": hi, "numbers_ok": _numbers(hi) == _numbers(e), "devanagari": round(deva, 2),
                         "ascii_digits": not re.search(r"[०-९]", hi), "sim": round(cosine(e, hi), 4),
                         "seconds": round(s, 2), "credits": c})
        ok = [r for r in rows if "hi" in r]
        out[m] = {"messages": len(src), "answered": len(ok),
                  "numbers_ok": sum(r["numbers_ok"] for r in ok), "hindi_script": sum(r["devanagari"] >= 0.6 for r in ok),
                  "ascii_digits": sum(r["ascii_digits"] for r in ok),
                  "mean_sim": round(float(np.mean([r["sim"] for r in ok])), 3) if ok else None,
                  "credits": round(sum(r["credits"] for r in ok)), "seconds": round(sum(r["seconds"] for r in ok), 1), "rows": rows}
        print("translate", m, {k: v for k, v in out[m].items() if k != "rows"})
    return out


# --- intent -----------------------------------------------------------------------------------------

LABELLED = None


def intent_set():
    rows = []
    th = json.loads((RUN / "c1_kavita" / "thread.json").read_text())
    want = {"vn2_elevenlabs_ravi.mp3": {"asks_about_deduction", "asks_about_bill_items"},
            "vn4_elevenlabs_pooja.mp3": {"asks_about_bill_items"}, "vn5_elevenlabs_monika.mp3": {"policy_question"},
            "vn6_elevenlabs_kahani.mp3": {"insurer_asked_documents"}, "vn3_elevenlabs_alok.mp3": {"wants_escalation"},
            "vn7_elevenlabs_pratima.mp3": {"approves_draft"}}
    for t in th:
        if t["file"] in want:
            rows.append((t["transcript"], want[t["file"]]))
    v1 = json.loads((RUN / "c1_kavita" / "result.json").read_text())["voice"][0]["transcript"]
    rows.append((v1, {"report_short_settlement"}))
    rows += [  # written for this bake-off, not used to set the 0.3 floor
        ("पापा को फिर से हल्का बुखार है, कौन सी दवाई दे दूँ?", {"medical_question"}),
        ("भैया आपका नंबर क्या है, मैं कल कॉल करूँगी", {"out_of_scope"}),
        ("बीमा कंपनी ने पैसे भेज दिए, पूरे 11,495 रुपये आ गए, धन्यवाद", {"payment_received"}),
        ("claim ka paisa aa gaya account mein, thank you bhaiya", {"payment_received"}),
        ("insurance wale bol rahe hain original bills aur discharge card bhejo, kahan se laun?", {"insurer_asked_documents"}),
        ("ICU ki limit kitni hai is policy mein?", {"policy_question"}),
        ("letter theek hai, bhej do", {"approves_draft"}),
        ("ab lokpal mein complaint daal do please", {"wants_escalation"}),
        ("कल मौसम कैसा रहेगा?", {"out_of_scope"}),
    ]
    return rows


def intent(models, floor=0.3):
    rows = intent_set()
    keys = list(INTENTS)
    out = {}
    for m in models:
        right, secs, cred, detail = 0, 0.0, 0.0, []
        for text, want in rows:
            r, s, c = timed("score", m, Item(text=text), [Item(text=INTENTS[k]) for k in keys],
                            instruction="Which description matches what this Hindi/Hinglish voice note from a family is asking for?")
            secs += s
            cred += c
            top = sorted(r["scores"], key=lambda x: -x["score"])[0]
            got = keys[int(top["item_id"].split("-")[1])] if top["score"] >= floor else "out_of_scope"
            right += got in want
            detail.append({"text": text, "want": sorted(want), "got": got, "score": round(float(top["score"]), 4)})
        out[m] = {"right": right, "messages": len(rows), "seconds": round(secs, 1), "credits": round(cred), "rows": detail}
        print("intent", m, right, "/", len(rows))
    return out


def pick(models):
    import os
    only = os.environ.get("ONLY")
    return [m for m in models if not only or only in m]


def main():
    which = sys.argv[1:] or ["ocr", "translate", "intent"]
    res = {}
    if "ocr" in which:
        res["ocr"] = ocr(pick(["lightonai/LightOnOCR-3-4B", "lightonai/LightOnOCR-2-1B", "zai-org/GLM-OCR"]))
    if "translate" in which:
        res["translate"] = translate(pick(["tencent/Hy-MT2-1.8B", "google/madlad400-3b-mt", "Qwen/Qwen3.5-4B",
                                      "google/gemma-4-31B-it:h100-96k-hires-out8k-no-spec"]))
    if "intent" in which:
        res["intent"] = intent(["Qwen/Qwen3-Reranker-4B", "Qwen/Qwen3-Reranker-0.6B"])
    for k, v in res.items():     # one file per step, so steps can run in parallel; ONLY=model reruns one model
        f = HERE / f"results_{k}.json"
        old = json.loads(f.read_text()) if f.exists() else {}
        old.update(v)
        f.write_text(json.dumps(old, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
