# AI use

## In the product (what runs when Haq handles a claim)

Only open models served by Superlinked SIE. No frontier LLM is called in the product.

| Model on SIE | Where | What it does |
|---|---|---|
| `lightonai/LightOnOCR-3-4B` | `haq/read.py` | Bill and pharmacy photos to markdown tables |
| `docling` | `haq/read.py` | Settlement letter and discharge summary PDFs to markdown |
| `openai/whisper-large-v3-turbo` | `haq/read.py` | Hindi / Hinglish voice notes to text (two passes) |
| `BAAI/bge-m3` + `Qwen/Qwen3-Reranker-4B` | `haq/match.py`, `haq/heads.py`, `haq/conversation.py` | Bill line → IRDAI item; line → head; message → intent and the lines it means |
| `tencent/Hy-MT2-1.8B` | `haq/messages.py` | Replies in Hindi, and the back-translation check |
| `Qwen/Qwen3Guard-Gen-4B` | `haq/messages.py` | Safety verdict on every outgoing message |

No model decides money: `haq/rules.py` computes every rupee, every message waits for a person's approval, and a
message that fails any check is held.

## In building and evaluating it

- Code, tests, synthetic case generators, documentation, the demo page and the deck were written with Claude
  (Claude Opus 5.5), directed and reviewed by the author.
- Ombudsman award labels (`eval/ombudsman/label.py`) were drafted by `claude-sonnet-5-5`, kept only when both quoted
  sentences are found word for word in the award, and 12 were checked by hand (`eval/ombudsman/review.md`).
- The frontier baselines in `eval/cases/` and `eval/ombudsman/` call `claude-sonnet-5-5` and `claude-opus-5-5`.
- Voice notes in `data/voice/` are synthetic voices (ElevenLabs) reading scripts we wrote. The demo video's narration
  is a synthetic voice (OpenAI TTS).
- All people, hospitals and insurers in the cases are fictional. The policy wording is a real public document
  (Go Digit Arogya Sanjeevani, GODHLIP24179V022324).
