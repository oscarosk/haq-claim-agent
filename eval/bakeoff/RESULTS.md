# Model bake-off, per step (live SIE Serverless, cache off)

Same inputs, same prompts, same parsers and thresholds as the product; only the model changes. Inputs are Haq's own
synthetic cases, so read this as a comparison between models on this job, not a general benchmark.

## Reading bill and pharmacy photos (10 photos, 159 fields)

| Model | Fields right | Seconds (10 photos) | Credits | Per photo |
|---|---|---|---|---|
| `lightonai/LightOnOCR-3-4B` | 159/159 | 49.0 | 1,266 | 127 cr |
| `lightonai/LightOnOCR-2-1B` | 159/159 | 88.3 | 2,000 | 200 cr |
| `zai-org/GLM-OCR` | 159/159 | 8.5 | 250 | 25 cr |

**Decision:** `zai-org/GLM-OCR` is now the first reader: the same 159/159 at about a fifth of the credits and a
fifth of the time. It writes tables without outer pipes, so the table parser was taught that form first; that fix
is what took it from 108 to 159. If the rows do not add up to the document's own Total (or, for the pharmacy bill,
to the pharmacy line of the hospital bill), Haq re-reads the photo with `lightonai/LightOnOCR-3-4B`. In the five
demo cases the fallback was never needed for the hospital bill; for one tilted pharmacy bill neither model read the
Total line, and the cross-check against the hospital bill passed.

## Hindi replies (16 English messages Haq sent in the demo runs)

Meaning = bge-m3 cosine between the English and the Hindi directly (no back-translator that could favour one model).
English words left = Latin-script words of 3+ letters left in the Hindi, ignoring the policy code.

| Model | Numbers kept | Hindi script | Meaning (mean) | English words left | Seconds | Credits | Per message |
|---|---|---|---|---|---|---|---|
| `tencent/Hy-MT2-1.8B` | 16/16 | 16/16 | 0.873 | 0 | 189.3 | 2,102 | 131 cr |
| `google/madlad400-3b-mt` | 15/16 | 16/16 | 0.872 | 2 | 26.4 | 918 | 57 cr |
| `Qwen/Qwen3.5-4B` | 16/16 | 16/16 | 0.863 | 0 | 29.5 | 373 | 23 cr |
| `google/gemma-4-31B-it` | 16/16 | 16/16 | 0.884 | 26 | 21.8 | 320 | 20 cr |

**Decision: keep `tencent/Hy-MT2-1.8B`, and record the trade-off.** All four keep every number but one (madlad
dropped one) and all write Hindi script. Gemma-4-31B scores highest on meaning and costs about a sixth as much, but
leaves English phrases in the reply ("Pharmacy and Medical", "Operation theatre charges"), which suits a
Hinglish speaker and not every family. Qwen3.5-4B costs a sixth as much and made small errors ("फार्मासी", a garbled
last sentence). madlad400 is
limited to 512 tokens and lost a number. Hy-MT2's seconds include one 139-second cold start. Swapping is one line in
`rules.yaml` (`models.translate`).

## Family message → intent (16 messages, hand-labelled, 0.3 floor)

| Model | Right | Seconds | Credits |
|---|---|---|---|
| `Qwen/Qwen3-Reranker-4B` | 16/16 | 3.0 | 90 |
| `Qwen/Qwen3-Reranker-0.6B` | 12/16 | 3.7 | 40 |

0.6B misses: "एक और बात, बिल में लिखा है अटेंडेंट खाना…" → asks_about_deduction (0.8233); "पिटा, बीमा कंपनी वालों का फॉन आया था, बो…" → medical_question (0.9789); "नमस्ते भाईया, मैं कविता बोल रही हूँ. पाप…" → asks_about_bill_items (0.9822); "claim ka paisa aa gaya account mein, tha…" → out_of_scope (0.1307)

**Decision: keep `Qwen/Qwen3-Reranker-4B`.** The 0.6B model costs less than half, but three of its four misses are
confident (0.82-0.98): a documents request read as a medical question, the first message read as a question about
items. A confident wrong intent sends the wrong reply, which the 0.3 floor cannot catch. Nine of the 16 messages were
written for this bake-off, after the floor was set.
