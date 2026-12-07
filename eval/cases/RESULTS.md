# Same claim, three ways

Four synthetic cases (photos of bills, PDFs of the discharge summary and settlement letter), each with a
hand-worked answer. c3 is a case where the insurer was right and nothing should be claimed back.

Recoverable amount found (expected in the header); lines with the right verdict in brackets.

| Arm | c1_kavita (₹11,495) | c2_meena (₹9,183) | c3_suresh (₹0) | c4_farida (₹18,881) | exact cases |
|---|---|---|---|---|---|
| haq | ₹11,495 (9/9) | ₹9,183 (7/7) | ₹0 (8/8) | ₹18,881 (8/8) | 4/4 |
| sie_llm | ₹19,900 (6/9) | ₹11,266 (7/7) | ₹0 (7/8) | ₹19,250 (8/8) | 1/4 |
| sonnet_1 | ₹11,495 (9/9) | ₹9,183 (7/7) | ₹0 (8/8) | ₹18,881 (8/8) | 4/4 |
| sonnet_2 | ₹11,495 (9/9) | ₹9,183 (7/7) | ₹0 (8/8) | not run (API credit ran out) | 3/3 run |
| sonnet_3 | ₹11,495 (9/9) | ₹9,183 (7/7) | ₹0 (8/8) | not run (API credit ran out) | 3/3 run |
| opus_1 | ₹11,495 (9/9) | ₹9,183 (7/7) | ₹0 (8/8) | ₹18,881 (8/8) | 4/4 |

Arms: `haq` = SIE reads the documents, SIE models classify and match lines, Python applies the rules read from the
policy wording. `sie_llm` = SIE reads the documents and finds the 5 most relevant wording passages
(bge-m3 + Qwen3-Reranker-4B), then `Qwen/Qwen3.8-27B-FP8` on SIE does the audit. `sonnet_*` / `opus_1` = claude-sonnet-5-5 /
claude-opus-5-5 given the original photos and PDFs plus the full 25-page wording.

## What we learned (honestly)

**1. A frontier model found a rule we had missed.** Our first run asked for "how much the insurer wrongly deducted".
Sonnet's answers were off from ours by exactly 5% in every case, and they were right: Arogya Sanjeevani has a mandatory
5% co-payment on every claim (Digit wording GODHLIP24179V022324, section c "Co-payment"). Haq now reads that clause from
the wording (`haq/policy_text.py`, quote verified word for word), takes it off the recoverable amount, checks the
co-payment the insurer itself deducted, and has tests for both. The synthetic settlement letters were regenerated to
show the co-payment the way real letters do.

First run, before the fix and with the looser question (expected values then ignored the co-pay):

| Arm | c1 (₹12,100) | c2 (₹9,666) | c3 (₹0) | c4 (₹19,875) |
|---|---|---|---|---|
| haq (no co-pay yet) | ₹12,100 | ₹9,666 | ₹0 | ₹19,875 |
| sonnet ×3 | ₹10,285 | ₹5,316 | ₹0 | ₹17,225 / ₹17,168 |
| opus | ₹12,100 | ₹5,316 | ₹0 | ₹19,875 |

Opus applied the co-pay in one case and not the other three: the same model, on the same kind of document, read the
same clause differently from one case to the next. Haq applies a rule it has read the same way every time, and when it
cannot find a clause it says so in `policy.notes` rather than assuming one.

**2. On clean documents, a frontier model alone now gets these right.** With the fixed question, Sonnet and Opus match
the hand-worked answers on every case they ran. We do not claim Haq is more accurate than a frontier model on these
four synthetic cases. Haq's claim is different. Every rupee comes from code you can read. Every clause it cites is
checked word for word against the wording. It runs on open models that can be self-hosted, which matters for a
family's medical bills. And the same input always gives the same answer.

**3. "Everything on SIE, let the LLM do the maths" does not work.** The 27B model on SIE got 1 of 4 right (c3,
by luck: it said ₹0 overall while marking a line wrong). It paid room rent at the cap times the days even when the room
cost less (₹20,000 "payable" on an ₹18,000 room line in c2), used the wrong proportion in c1, and ignored the co-payment. Its context is
8,192 tokens, so it cannot even see the whole wording. Small models on SIE are good at reading, matching and
translating. Python does the arithmetic. That split is the design.

## Cost per case

| Arm | Per case | Seconds |
|---|---|---|
| haq | 337–744 SIE credits, ~15 SIE calls (uncached) | 2–10 s cached; ~150 s cold, mostly OCR provisioning |
| sie_llm | 185–273 SIE credits for the LLM call, plus the same reading | ~11 s |
| sonnet | ~44,300 input + ~2,400 output tokens ≈ $0.11 at $2 / $10 per M | 13–22 s |
| opus | ~44,300 input + ~1,200 output tokens ≈ $0.20 at $4 / $20 per M | 8–16 s |

We have not found a published dollar price per SIE credit, so we report credits as measured from `GET /v1/usage`.
