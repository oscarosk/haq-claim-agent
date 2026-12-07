# What we learned using SIE Serverless (for the Superlinked team)

Everything here was hit while building Haq on `sie-sdk` 0.11.6 against `https://api.superlinked.com`, 1–7 Dec 2026.
Numbers are from our own runs (`eval/bakeoff/`, `runs/*/c1_kavita/live_run_no_cache.json`); where something is our
inference rather than a measurement, it says so.

## What worked well

- **One client for every step.** OCR, PDF parsing, speech, embeddings, reranking, translation, guarding and a 27B LLM
  all through `SIEClient` with the same call shape. That made the bake-off cheap to write: swapping a model is a string.
- **Usage on every response** (`credits_charged`, tokens). We log it per call (`haq/sie.py`) and could report cost per
  case without estimating. `GET /v1/usage` gave the balance.
- **`zai-org/GLM-OCR`**: 159/159 fields on our bill photos at 25 credits and under a second per photo, against 127
  credits and ~5 s for `lightonai/LightOnOCR-3-4B` with the same accuracy (`eval/bakeoff/RESULTS.md`).
- **`Qwen/Qwen3-Reranker-4B` as a zero-shot classifier on Hindi**, scoring a Hindi voice-note transcript against
  English intent descriptions: 16/16 on our labelled messages, with off-topic messages scoring 0.01–0.13. The same model
  also does bill line → IRDAI item, and line → bill head.
- **Clear errors.** `Qwen/Qwen3.8-27B-FP8` refused an over-long request with the exact arithmetic
  ("prompt_tokens (6598) + max_new_tokens (3000) = 9598 exceeds context_length (8192)"), which made the fix obvious.

## Things that cost us time

| Where | What happened | What we did | Suggestion |
|---|---|---|---|
| Cold starts | The first `tencent/Hy-MT2-1.8B` call of a session took **139 s**, the rest 1–2 s. Without `provision_timeout_s` the default wait was not enough | `provision_timeout_s=540` on every call | Say in the docs which models are usually warm, or offer a cheap warm-up call |
| `Qwen/Qwen3Guard-Gen-4B` | Given a plain Hindi claim explanation as a **user prompt**, it answered "Controversial · Non-violent Illegal Acts". Given the same text as the **assistant's reply** to the family's message, it answered Safe | Response moderation: `[user: family message, assistant: our reply]` | A note in the model card on prompt vs response moderation for non-English text |
| `fastino/GLiNER2.5-Decide` | On Hindi and Hinglish inputs it picked the **first option every time** (English was fine) | Replaced by the reranker for intent | Flag language coverage on the model page |
| `fastino/gliner2-large-v1` | `output_schema root type must be object` for a list-shaped schema | Wrapped the list in an object | Accept a list root, or show an example schema in the error |
| `google/madlad400-3b-mt` | `generate` needs a plain string prompt (an `Item` gives "'prompt' must be a string"); 512-token limit; dropped sentences on long messages and lost a number once | Per-sentence retry, then switched to Hy-MT2 | — |
| `zai-org/GLM-OCR` | Returns tables as `a \| b \| c` lines without outer pipes, and sometimes as plain lines, unlike LightOnOCR's HTML / pipe tables | Parser accepts all three; the bill's own Total decides whether to re-read with LightOnOCR | A note on each OCR model's output format would save a day |
| Output shapes | Text comes back in different places: `entities[label=markdown].text` (OCR), `data.markdown` (docling), `data.text` (Whisper), `choices[0].message.content` (chat), `text` (generate), `scores[].item_id = "item-N"` (score) | One small adapter per op | A shared `text` field on every response |
| Self-reported confidence | Asked for a confidence, `Qwen/Qwen3.8-27B-FP8` gave ≥ 0.8 on **32 wrong** Ombudsman verdict predictions out of 118 (a frontier model: 2) | We never act on a model's own confidence; the 0.3 floor uses reranker scores | — (a model trait, not an SIE issue) |
| `BAAI/bge-m3` | `credits_charged` came back 0 on our encode calls | Logged as reported | Our inference: either free or not metered yet; worth confirming in the docs |

## Costs we measured

- A documents-only claim (2 photos, 2 PDFs, audit, Hindi reply, guard): about 340–750 credits with LightOnOCR; the
  OCR share falls from ~250 to ~50 credits per claim with GLM-OCR.
- Case 1 with seven voice notes: ~3,000 credits, most of it Hindi translation (Hy-MT2 ~130 credits a message).
  Gemma-4-31B or Qwen3.5-4B would cut that by about six times, with the trade-offs in `eval/bakeoff/RESULTS.md`.
- The whole build, including the benchmarks, the bake-off and many cold reruns: 37,132 credits of the 2M granted (`GET /v1/usage`, 7 Dec).
