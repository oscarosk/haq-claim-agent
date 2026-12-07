"""Write eval/bakeoff/RESULTS.md from results_<step>.json (no model calls)."""
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
L = lambda n: json.loads((HERE / f"results_{n}.json").read_text())
KEEP = {"GODHLIP24179V022324", "IRDAI", "NPPA"}
latin = lambda t: sum(1 for w in re.findall(r"[A-Za-z]{3,}", t) if w not in KEEP and not w.isupper())

o, tr, it = L("ocr"), L("translate"), L("intent")
out = ["# Model bake-off, per step (live SIE Serverless, cache off)", "",
       "Same inputs, same prompts, same parsers and thresholds as the product; only the model changes. Inputs are Haq's own",
       "synthetic cases, so read this as a comparison between models on this job, not a general benchmark.", "",
       "## Reading bill and pharmacy photos (10 photos, 159 fields)", "",
       "| Model | Fields right | Seconds (10 photos) | Credits | Per photo |", "|---|---|---|---|---|"]
for m, r in o.items():
    out.append(f"| `{m}` | {r['fields_right']}/{r['fields']} | {r['seconds']} | {r['credits']:,} | {r['credits'] / 10:.0f} cr |")
out += ["", "**Decision:** `zai-org/GLM-OCR` is now the first reader: the same 159/159 at about a fifth of the credits and a",
        "fifth of the time. It writes tables without outer pipes, so the table parser was taught that form first; that fix",
        "is what took it from 108 to 159. If the rows do not add up to the document's own Total (or, for the pharmacy bill,",
        "to the pharmacy line of the hospital bill), Haq re-reads the photo with `lightonai/LightOnOCR-3-4B`. In the five",
        "demo cases the fallback was never needed for the hospital bill; for one tilted pharmacy bill neither model read the",
        "Total line, and the cross-check against the hospital bill passed.", "",
        f"## Hindi replies ({next(iter(tr.values()))['messages']} English messages Haq sent in the demo runs)", "",
        "Meaning = bge-m3 cosine between the English and the Hindi directly (no back-translator that could favour one model).",
        "English words left = Latin-script words of 3+ letters left in the Hindi, ignoring the policy code.", "",
        "| Model | Numbers kept | Hindi script | Meaning (mean) | English words left | Seconds | Credits | Per message |",
        "|---|---|---|---|---|---|---|---|"]
for m, r in tr.items():
    rows = [x for x in r["rows"] if "hi" in x]
    lat = sum(latin(x["hi"]) for x in rows)
    out.append(f"| `{m.split(':')[0]}` | {r['numbers_ok']}/{r['messages']} | {r['hindi_script']}/{r['messages']} | {r['mean_sim']} | "
               f"{lat} | {r['seconds']} | {r['credits']:,} | {r['credits'] / r['messages']:.0f} cr |")
out += ["", "**Decision: keep `tencent/Hy-MT2-1.8B`, and record the trade-off.** All four keep every number but one (madlad",
        "dropped one) and all write Hindi script. Gemma-4-31B scores highest on meaning and costs about a sixth as much, but",
        "leaves English phrases in the reply (\"Pharmacy and Medical\", \"Operation theatre charges\"), which suits a",
        "Hinglish speaker and not every family. Qwen3.5-4B costs a sixth as much and made small errors (\"फार्मासी\", a garbled",
        "last sentence). madlad400 is",
        "limited to 512 tokens and lost a number. Hy-MT2's seconds include one 139-second cold start. Swapping is one line in",
        "`rules.yaml` (`models.translate`).", "",
        "## Family message → intent (16 messages, hand-labelled, 0.3 floor)", "",
        "| Model | Right | Seconds | Credits |", "|---|---|---|---|"]
for m, r in it.items():
    out.append(f"| `{m}` | {r['right']}/{r['messages']} | {r['seconds']} | {r['credits']} |")
miss = [x for x in it["Qwen/Qwen3-Reranker-0.6B"]["rows"] if x["got"] not in x["want"]]
out += ["", "0.6B misses: " + "; ".join(f"\"{x['text'][:40]}…\" → {x['got']} ({x['score']})" for x in miss), "",
        "**Decision: keep `Qwen/Qwen3-Reranker-4B`.** The 0.6B model costs less than half, but three of its four misses are",
        "confident (0.82-0.98): a documents request read as a medical question, the first message read as a question about",
        "items. A confident wrong intent sends the wrong reply, which the 0.3 floor cannot catch. Nine of the 16 messages were",
        "written for this bake-off, after the floor was set."]
(HERE / "RESULTS.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
