# Haq: get back what your health insurer wrongly cut

- **Workflow:** A family, or the insurance advisor who handles their claims, contests a health-insurance short settlement. Today they read the insurer's settlement letter against a 40-page policy by hand, guess which deductions are wrong, and either give up or pay a recovery service up to 15% of what it gets back.
- **Input:** What actually arrives over WhatsApp: the insurer's settlement or query letter, photos of hospital bills, the discharge summary PDF, the policy PDF, and the family's Hindi or Hinglish voice notes and messages.
- **Action:** Haq rebuilds the bill line by line, checks every deduction against the policy wording, the IRDAI list of non-payable items, the proportionate-deduction rule and NPPA medicine ceiling prices, explains each correct deduction in the family's language, and drafts a grievance to the insurer (then a Bima Bharosa or Insurance Ombudsman complaint) for the wrong ones. Nothing is sent until a person approves it. Every case also produces structured JSON.
- **Proof:** Checked against the Insurance Ombudsman's own published awards: for each real dispute, does Haq reach the Ombudsman's verdict and amount? Compared with a frontier LLM alone on the same cases. *(Evaluation in progress; numbers will appear here only once they are measured.)*

Superlinked has permission to republish this project as an example.

Built for the Infer-a-Thon (Superlinked × Geek Room), Track 1: Agentic Businesses in India.

---

## Status

Work in progress. This section is updated as each part lands.

| Part | State |
|---|---|
| Repo, licence, structure | ✅ |
| Public data sources (Ombudsman awards, IRDAI list, NPPA prices) | in progress |
| Core pipeline (read → extract → match → rules → reply → guard → approval) | in progress |
| Ombudsman reproduction harness | planned |
| Comparison with a frontier LLM alone | planned |
| Demo cases and video | planned |

## SIE models used (and where)

Filled in as each step is wired to a live SIE call. Every model below is served by [SIE](https://github.com/superlinked/sie) Serverless.

| Step | SIE model | SIE call | Where in the code |
|---|---|---|---|
| Bill photos, scans → text | `lightonai/LightOnOCR-3-4B` | `extract` | planned |
| Policy and discharge PDFs → text | `docling` | `extract` | planned |
| Hindi voice notes → text | `openai/whisper-large-v3-turbo` | `extract` | planned |
| Bill fields and line items | `fastino/gliner2-large-v1` | `extract` | planned |
| Bill line → IRDAI item / policy clause / NPPA medicine | `BAAI/bge-m3`, `Qwen/Qwen3-Reranker-4B` | `encode`, `score` | planned |
| Ask-or-decide routing | `fastino/GLiNER2.5-Decide` | `extract` | planned |
| Medical-data redaction | `superlinked/pii-redact` | `extract` | planned |
| Reply in Hindi | `tencent/Hy-MT2-1.8B` | `chat_completions` | planned |
| Guard on every outgoing message | `Qwen/Qwen3Guard-Gen-4B` | `chat_completions` | planned |

## Data

All data is public or synthetic. See [`data/README.md`](data/README.md) for sources and how to fetch them. No real patient data is used; demo bills are synthetic and labelled as such.

## Setup

```bash
cp .env.example .env    # add SIE_API_KEY (console.superlinked.com) and optional LLM keys
pip install -e .
python scripts/fetch_ombudsman_awards.py   # downloads the public award compilations
```

## Licence

MIT. See [LICENSE](LICENSE).
