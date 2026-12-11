# Haq: a family's health claim, from the admission desk to the Ombudsman

- **Workflow:** An insurance advisor looks after a family's health claim from admission to payout. Haq's main job is contesting a short settlement. Today someone reads the insurer's settlement letter against a 25-page policy wording by hand, guesses which deductions are wrong, and then either gives up or hands the case to a grievance service.
- **Input:** What a family actually sends in a chat (Haq is live on Telegram as [@haq_claim_bot](https://t.me/haq_claim_bot)): phone photos of the hospital and pharmacy bills, the discharge summary and settlement letter as PDFs, the policy wording, and the family's Hindi or Hinglish voice notes.
- **Action:** Haq rebuilds the bill line by line. It checks every deduction against the policy wording (room limit, proportionate-deduction exceptions, 5% co-payment), the IRDAI list of non-payable items and NPPA medicine ceiling prices. It explains each deduction to the family in Hindi (or 11 other Indian languages), asks when a document or a voice note is unclear, and drafts the grievance to the insurer and the Ombudsman complaint (in the order of the official Annexure VI-A form), citing real published Ombudsman awards it finds on SIE, and holds the complaint until the 30-day rule allows it. Each case's documents and outputs are sealed with a signature anyone can verify. Nothing is sent until a person approves it. Every case also produces structured JSON.
- **Proof:** On **20 blind claims in two sets, written by separate agents that never saw Haq's code**, Haq gets **16/20 exact to the rupee**, and two more are within ₹1. First runs scored 2/10 and 5/10; every fix and every remaining miss is written up. On messy phone photos it is 30/30, and when a photo is unreadable it asks for another instead of guessing. The six settlement cases are exact under two real policy wordings, and the answers change correctly when the wording changes (12/12). An LLM doing the audit on SIE gets 1 of 4. On 118 real Insurance Ombudsman awards, no model, frontier included, beats the base rate at predicting the verdict, so Haq computes and cites the rule instead of predicting outcomes. Everything is in [`eval/`](eval/).

**A health claim loses money at six points: the room picked at admission, missing papers, the insurer's query letter, the settlement, the grievance, and the Ombudsman. Haq is the claims desk for the insurance advisor a family already trusts, and it is there at each point.** In case 4 it wins back ₹18,881 after discharge. At the admission desk, the same rules would have kept ₹37,650 more in the family's pocket, and that saving can't be won back later. ([The claim, start to end](https://oscarosk.github.io/haq-claim-agent/))

Superlinked has permission to republish this project as an example.

[![tests](https://github.com/oscarosk/haq-claim-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/oscarosk/haq-claim-agent/actions/workflows/tests.yml) · **[Message it on Telegram: @haq_claim_bot](https://t.me/haq_claim_bot)** · **[Try the approval desk in your browser](https://oscarosk.github.io/haq-claim-agent/)** (no install) · **[Run it live on your own bill](https://haq-xd91.onrender.com)** (real SIE calls; free host, first load can take ~50 s) · **[Demo video on YouTube](https://youtu.be/01nBjNyzP8Q)** (5:15; [also in the repo](docs/video/haq_demo.mp4)) · **[Pitch deck (PDF)](https://oscarosk.github.io/haq-claim-agent/deck.pdf)**

Built for the Infer-a-Thon (Superlinked × Geek Room), Track 1: Agentic Businesses in India. MIT licence.

### Built on Superlinked SIE

Every model call in Haq goes to **Superlinked SIE** (through [`haq/sie.py`](haq/sie.py), the `sie-sdk` client), using its `extract`, `encode`, `score` and `chat_completions` operations:

| SIE operation | Model on SIE | What Haq uses it for |
|---|---|---|
| `extract` | `zai-org/GLM-OCR`, `lightonai/LightOnOCR-3-4B` | Reading phone photos of bills; the second model re-reads when rows don't add up |
| `extract` | `docling` | Reading the settlement letter and discharge summary PDFs |
| `extract` | `openai/whisper-large-v3-turbo` | Transcribing the family's Hindi and Hinglish voice notes |
| `extract` | `fastino/gliner2-base-v1` | Reading the discharge summary a second time, checked against code |
| `encode` | `BAAI/bge-m3` | Matching bill lines to heads and IRDAI items; checking back-translations |
| `score` | `Qwen/Qwen3-Reranker-4B` | Ranking the candidates; under the margin Haq asks |
| `chat_completions` | `tencent/Hy-MT2-1.8B` | Translating every reply into the family's language, and back |
| `chat_completions` | `Qwen/Qwen3Guard-Gen-4B` | Safety check on every outgoing message |

A live run with every SIE call, its latency and credits is in [`runs/20261207-153712`](runs/20261207-153712/); the demo video shows it. [Run it without SIE](eval/no_sie/RESULTS.md) and the same 55 bill lines go from 51 right to 17. Full table with credits: [SIE models used](#sie-models-used-and-where).

[![The approval desk: Kavita's claim, ₹11,495 owed, every line with its reason and clause](docs/screenshots/desk.jpg)](https://oscarosk.github.io/haq-claim-agent/)

### At a glance

Every number links to the file it comes from.

| What we measured | Result | Evidence |
|---|---|---|
| Blind claims written by agents that never saw the code | **16/20 exact to the rupee** (95% CI 58–92%), 2 more within ₹1 | [set B](eval/blind/RESULTS.md) · [set C](eval/blind_c/RESULTS.md) |
| Messy phone photos (tilt, shadow, dim, blur, sideways, letter photographed) | **30/30 exact** (95% CI 89–100%), every bill line read | [eval/photos](eval/photos/RESULTS.md) |
| An OCR mistake planted on every bill line of 25 claims (372 runs), including numbers made to add up | **0 wrong amounts**: misreads are re-read by a second model; a number that still adds up is caught against the insurer's own letter, a different document read by a different model | [eval/independent](eval/independent/RESULTS.md) |
| Before filing: which of the policy's 14 claim documents are missing, and the deadline | Case 6 (Marathi): 8 missing, file by 15 December; both real wordings parsed (15 and 30 days) | [haq/documents.py](haq/documents.py) |
| An insurer's query letter, explained | Case 7 (Hindi): 3 of 5 requests on the policy's list, 2 flagged as not on it | [haq/documents.py](haq/documents.py) |
| A disease sub-limit applied too low | Case 8 (Tamil): the insurer capped a cataract claim at a flat ₹25,000; the wording says 25% of the sum insured or ₹40,000, whichever is lower. ₹14,250 due, exact under both wordings | [haq/pipeline.py](haq/pipeline.py) · [haq/policy_text.py](haq/policy_text.py) |
| What SIE adds, on the same 55 claims | Haq **51/55 exact**. With SIE's matching swapped for fuzzy matching: 17/55, and complaints sent in 10 claims where the insurer was right. With no SIE at all (Tesseract): no bill could be read, so all 55 asked for a clearer photo | [eval/no_sie](eval/no_sie/RESULTS.md) |
| Photos too blurry to read | **0 wrong amounts**: Haq stops and asks for a clearer photo | [stress ladder](eval/photos/RESULTS.md#where-reading-breaks-and-what-haq-does-then) |
| Random claims against the money rules' invariants | **2,500 claims, 0 violations** (never negative, never claims an overpaid or non-payable line, order-independent) | [tests/test_invariants.py](tests/test_invariants.py) |
| Same bills under two real policy wordings | **12/12** | [eval/wordings](eval/wordings/RESULTS.md) |
| A bill and letter in a TPA's layout (other column names, deductions instead of approved amounts, "S.I.") | **₹18,881, same as case 4**, live; before the fix both were rejected | [eval/layouts](eval/layouts/RESULTS.md) |
| Document fields read (OCR and PDFs) | **201/201** | [eval/reading](eval/reading/RESULTS.md) |
| IRDAI non-payable matching | **0 costly errors** in 62 lines | [eval/matching](eval/matching/RESULTS.md) |
| Prompt-injection and abuse attempts in family messages | **6/6 held** | [eval/redteam](eval/redteam/RESULTS.md) |
| An LLM doing the audit on SIE, same documents | 1/4 cases right, against Haq's 4/4 | [eval/cases](eval/cases/RESULTS.md) |
| Predicting Ombudsman outcomes from real awards | 73–78%, **below** an 81% majority baseline, so Haq cites awards instead of predicting | [eval/ombudsman](eval/ombudsman/RESULTS.md) |
| Cost of one claim, live, cache off | **834 SIE credits**, under ₹1 at the 1 credit = $0.00001 rate other entries quote (we could not confirm it in SIE's docs), to recover ₹11,495 | [live run](runs/) |
| Tests | **98 passing** in CI, including the blind (16/20), photo (30/30) and two-wording (12/12) evals re-run on every push from the recorded SIE responses | [tests/](tests/) · [replay test](tests/test_evals_replay.py) |

<details><summary><b>हिंदी में</b></summary>

**हक़** उन परिवारों के लिए है जिनका हेल्थ इंश्योरेंस क्लेम पूरा नहीं मिला। परिवार WhatsApp पर बिल की फ़ोटो, बीमा कंपनी का सेटलमेंट लेटर और हिंदी वॉइस नोट भेजता है। हक़ हर कटौती को पॉलिसी के शब्दों, IRDAI की नॉन-पेएबल सूची और दवाओं की सरकारी अधिकतम कीमत (NPPA) से मिलाता है। फिर हिंदी में बताता है कि कौन सी कटौती सही थी और कौन सी ग़लत, और बीमा कंपनी के लिए शिकायत का पत्र तैयार करता है। 30 दिन पूरे होने से पहले बीमा लोकपाल के पास नहीं भेजता, और कोई भी संदेश किसी इंसान की मंज़ूरी के बिना नहीं जाता। जब बात साफ़ नहीं होती, तो अनुमान लगाने के बजाय पूछता है।

</details>

---

## 60-second tour for judges

0. **The idea in one page:** [the claim, start to end](https://oscarosk.github.io/haq-claim-agent/): the six points where a claim loses money, what Haq does at each, and the case that shows it.
0. **Message it on Telegram:** [@haq_claim_bot](https://t.me/haq_claim_bot). Send `/sample`, or a bill photo, the insurer's letter and `/check`.
0. **Run it live:** [haq-xd91.onrender.com](https://haq-xd91.onrender.com) runs the real pipeline on SIE. Pick a sample claim, or upload a bill photo and the insurer's letter (PDF or photo), with an optional voice note recorded in the browser. Rate-limited to protect the credits; source in [`space/`](space/).
0. **Before admission:** the [room calculator](https://oscarosk.github.io/haq-claim-agent/#before) shows, for each room the hospital offers, how much the insurer would cut under the policy's room limit. Most short settlements start with that choice, so Haq helps before the bill exists, not only after.
0. **Click through it:** the [advisor's claims desk](https://oscarosk.github.io/haq-claim-agent/#c1_kavita) shows all eight cases: the documents, the audit with each reason and clause, the Hindi messages and their checks, the voice-note thread with audio, and every SIE call. The page is built from the run files by `scripts/build_site.py`.
1. **The finished output for one family:** [`runs/*/c1_kavita/thread.md`](runs/) has the audit table and ten follow-up messages: the clarifying question and the family's answer, the Ombudsman step held by the 30-day rule, the approval, a medical question sent to the doctor, an off-topic message handed to a person, and the payment that closes the case. The grievance letter is [`grievance_draft.md`](runs/), and every SIE call with its credits is in `sie_calls.json`.
2. **Where the money is decided:** [`haq/rules.py`](haq/rules.py). This is plain Python; no model touches a rupee.
3. **Where the rules come from:** [`haq/policy_text.py`](haq/policy_text.py) reads the room limit, the proportionate-deduction exceptions and the co-payment from the policy wording, and verifies every quoted clause word for word.
4. **What we learned about SIE** (quirks, costs, suggestions): [`docs/SIE_FINDINGS.md`](docs/SIE_FINDINGS.md). **The honest numbers:** [`eval/cases/RESULTS.md`](eval/cases/RESULTS.md) and [`eval/ombudsman/RESULTS.md`](eval/ombudsman/RESULTS.md).
5. **Live SIE run, cache off:** `runs/*/c1_kavita/live_run_no_cache.json` has 23 calls, 157 s (141 s of it one translation model's cold start) and 834 credits, ending at ₹11,495.
6. **Run it:** `python -m haq.demo` (about 3,000 SIE credits cold, zero on a rerun thanks to the cache).

## What Haq does, on case 1

Kavita's father was in hospital for 5 days in a ₹6,000/day room. The policy allows ₹4,000/day (2% of the ₹2,00,000 sum insured). The insurer applied the proportionate deduction to everything. Haq reads the photos, PDFs and voice note and finds the following:

| Line | Billed | Insurer admitted | Policy says | Verdict |
|---|---|---|---|---|
| Room rent (5 days @ 6,000) | 30,000 | 20,000 | 20,000 | correct |
| Surgeon, anaesthetist, consultant | 40,000 | 26,667 | 26,667 | correct (proportionate applies) |
| Laboratory and radiology | 12,000 | 8,000 | 12,000 | **wrong: ₹4,000** (diagnostics are exempt) |
| Pharmacy | 18,300 | 12,200 | 18,300 | **wrong: ₹6,100** (medicines are exempt) |
| Medical consumables | 6,000 | 4,000 | 6,000 | **wrong: ₹2,000** (exempt) |
| Implant | 27,800 | 27,800 | 27,800 | correct |
| Attendant food, kit | 3,900 | 0 | 0 | correct (IRDAI List I item 9, List II item 27) |

Short-paid ₹12,100; after the policy's 5% co-payment, **₹11,495 recoverable**. Separately, medicines priced above the NPPA ceiling come to about ₹2,338 in total; that is a question for the hospital, not the insurer, and Haq says so.

The grievance letter cites two real Ombudsman awards where the insurer was directed to pay in a proportionate-deduction dispute (Complaint No. BNG-G-051-1617-0796 and AHD-G-049-1617-1080), quoting their outcomes word for word.

Every run is sealed: `seal.json` holds the SHA-256 of each document the family gave and each file Haq wrote, signed with Ed25519. If anyone changes a rupee in the letter or swaps a bill photo, `python -m haq.seal verify runs/<run>/c1_kavita data/cases/c1_kavita/inputs` says so. The public key is in [`docs/haq_seal_public_key.txt`](docs/haq_seal_public_key.txt).

The reply goes out in Hindi only after three checks: every number must survive translation, a back-translation must match the English (bge-m3 similarity ≥ 0.80), and the guard model must mark it Safe.

## Why this matters

- In 2024–25, health insurers **disallowed ₹18,521 crore** of claims "under policy terms", on top of ₹11,412 crore repudiated outright ([Outlook Money, on IRDAI's annual report](https://www.outlookmoney.com/personal-finance/health-insurance-makes-up-645-per-cent-of-insurance-samadhan-complaints-court-cases-take-nearly-three-years)). Disallowed amounts are the deductions Haq checks.
- IRDAI's chairman has said that while the number of health claims settled is high, the amount settled is sometimes lower than expected, and that the regulator is watching it closely ([Business Standard](https://www.business-standard.com/amp/industry/news/irdai-flags-gaps-in-health-insurance-claim-settlement-ajay-seth-125111101040_1.html)).
- 53,102 complaints reached the Insurance Ombudsman in 2024–25 ([Lok Sabha reply](https://eparlib.sansad.in/bitstream/123456789/3015516/1/AS20_AaaDVE.pdf)), and health insurance rose from 39% to 61% of all insurance complaints between FY20 and FY25 ([Business Standard](https://bsppd.business-standard.com/finance/insurance/datanomics-insurance-plaints-double-in-six-years-driven-by-health-126060900002_1.html)).
- The Ombudsman is free and binding, but a family has to know which clause was misapplied, by how much, and when it is allowed to go there. That is the work Haq does.

## What makes this hard (what we learned building it)

- **The money is lost in the arithmetic, not in a rejection.** Insurers disallowed ₹18,521 crore of health claims in 2024–25 while paying the claim: a line cut here, a ratio applied there. Each cut has a one-word reason, and the family can't check it against a 25-page wording.
- **One rule does most of the damage.** A room above the policy's daily limit lets the insurer cut the doctors' and OT bills in the same proportion. The wording exempts medicines, implants, consumables and tests from that cut, and insurers cut them anyway (cases 1 and 4). The same rule makes the admission desk the cheapest place to help: in case 4, ₹37,650 against the ₹18,881 that can be won back later.
- **The order of operations is the policy.** The co-payment is taken on the admitted amount, after any sub-limit; apply them in the other order and the answer is wrong by thousands (case 8). That is why code, not a model, does the money.
- **A reading mistake that adds up is the dangerous one.** A misread bill line usually breaks the bill's own total, and a second OCR model fixes it. A wrong number that still adds up can only be caught against a document the model didn't read: the "Claimed" column of the insurer's letter. We planted 372 such mistakes; none produced a claim for too much.
- **Some answers need a question.** A letter that merges two heads into one row cannot be checked line by line (case 5); a hospital with no room inside the limit changes whether the proportionate cut applies at all; a voice note that fits two deductions needs one more message. Haq asks in each case.
- **Timing is a rule too.** The Ombudsman takes a complaint only after the insurer has replied or a month has passed, and within a year of the insurer's final letter. Haq drafts the complaint and holds it until that day.
- **Nobody can predict the verdict.** On 118 real awards, no model beat the 81% base rate, and the 27B model was confidently wrong 32 times. So Haq never tells a family its chances; it cites awards where the insurer was told to pay.

## On Telegram

**Try it: [t.me/haq_claim_bot](https://t.me/haq_claim_bot).** The live app also runs as a Telegram bot ([`space/telegram_bot.py`](space/telegram_bot.py)), the channel a family would really use. Send it a photo of the hospital bill, the insurer's letter as a PDF or photo, a pharmacy bill and a voice note, then `/check`. It runs the same pipeline on SIE and replies with what it found, the guarded message in Hindi, English, Marathi or Tamil (`/lang`), the structured JSON and the draft letter to the insurer, marked as waiting for approval. `/sample` shows case 1 at no cost. Nothing is sent to an insurer from the chat, documents are deleted after the check, and no model response about them is cached. The bot runs when `TELEGRAM_BOT_TOKEN` is set on the server; it registers its own webhook, so a sleeping free server wakes up when a message arrives.

<img src="docs/img/telegram_check.png" width="620" alt="A real check on @haq_claim_bot: case 4 sent from a phone, Rs 18,881 recoverable, the JSON and the draft letter">

*A real check from a phone, 9 Dec 2026: case 4 (synthetic) read on SIE in 8 seconds. The Hindi reply was held by the guard here; the [guard rule](haq/messages.py) was refined the same evening, so it now passes.*

## Who uses it, and who pays

| | |
|---|---|
| The money at stake | Insurers disallowed ₹18,521 crore of health claims in 2024–25 "as per terms and conditions", on top of ₹11,412 crore rejected outright ([IRDAI annual report 2024–25](https://www.analyticsinsight.net/news/heres-why-your-health-insurance-claim-gets-rejected-three-ways-you-can-avoid-it); what "disallowed" means: [Lok Sabha reply](https://eparlib.sansad.in/bitstream/123456789/2989107/1/AU93_3riLi5.pdf)). Disallowed amounts are the partial deductions Haq checks. |
| Who uses it | The advisor who sold the policy, who is who the family calls when a claim goes wrong. India has about 31 lakh individual insurance agents ([IRDAI 2024–25](https://www.outlookmoney.com/personal-finance/irdai-report-202425-growth-in-savings-health-and-digital-adoption)), and agents bring in about a quarter of non-life premium ([GI Council](https://www.gicouncil.in/yearbook/2024-25/?p=599)). The approval desk is their screen. |
| Closest product | Insurance Samadhan: a human-led service that charges 18% + GST of recovered money and has handled about 20,000 cases since 2018 ([IT Brief India, Mar 2026](https://itbrief.in/story/insurance-samadhan-tackles-india-s-claims-grievance-crunch)). It starts after the claim has gone wrong; Haq also works before admission and before filing. |
| Price we would test | A monthly seat for advisors; a success fee well under 18% for families without one. The checking is done by code, which costs almost nothing per claim. |
| Cost per claim | About 850 SIE credits for a claim sent as documents, about 2,800 with seven voice notes ([live run](runs/)). |

No advisor or family has used Haq yet; these are the prices we would test first in a pilot.

## How Haq splits the job

Haq is a **workflow**: its steps can be written down before the first document arrives, so Python runs them and calls a small model only where something has to be read. Each step goes to the cheapest actor that can do it, and each model output is checked against something that model did not write.

| Step | Who does it | Checked against |
|---|---|---|
| Read the bill photos | Small model: `zai-org/GLM-OCR` (25 credits a photo); `LightOnOCR-3-4B` re-reads when the rows don't add up; the page is turned when it was photographed sideways | The bill's printed Total, and **each line against the "Claimed" amount in the insurer's own letter**: a different document, read by a different model ([planted-error test](eval/independent/RESULTS.md)) |
| Read the PDFs | Small model: `docling` | The letter's own Total and co-payment line |
| Pull the typed facts out of the discharge summary (dates, diagnosis, procedure, implant) | Code, and separately a small model: `fastino/gliner2-base-v1` (2 credits) | The two readings against each other: when they disagree on a fact that changes money or a deadline (the cataract sub-limit, room days against the stay, the filing deadline), Haq asks instead of choosing. Case 2's PDF layout makes them disagree on the discharge date, and Haq records it |
| Hear the voice notes | Small model: `whisper-large-v3-turbo`, two passes | Amounts heard against the documents; an unclear reference becomes a question |
| Read the rules from the policy wording (room limit, exempt heads, co-payment, documents list, deadlines) | Code | Every quote found word for word in the wording |
| Say which IRDAI item or bill head a line is; what each uploaded file is; which listed document an insurer is asking for | Small models: `bge-m3` + `Qwen3-Reranker-4B`, with a score. Below the bar it says "not sure" or "not on the list" | [62 labelled lines](eval/matching/RESULTS.md) (0 costly errors); the expected answers of cases 6 and 7 |
| Work out every rupee, which documents apply, every deadline | Code | [2,500 random claims](tests/test_invariants.py), 20 blind claims, 5 demo cases |
| Find Ombudsman awards on the same dispute | Small models: `bge-m3` + `Qwen3-Reranker-4B` | Every quoted outcome found word for word in the award ([test](tests/test_precedent.py)) |
| Write to the family in their language | Small models: `Hy-MT2-1.8B` translates and translates back; `Qwen3Guard-Gen-4B` guards | Numbers by code, meaning by back-translation (bge-m3 similarity), safety by the guard; a failed check holds the message. The guard marked 3 of 6 translated claim explanations "Controversial: PII" though they go to the family about their own claim; such a message passes only when PII is the sole category, the guard marks the English Safe, and code finds no ID, phone or email number in it ([rule](haq/messages.py), [test](tests/test_guard_rule.py)). Every message still waits for a person |
| Explain how a clause applies, predict an outcome | **No large model.** We tested `Qwen3.8-27B` on 118 real awards: it was confidently wrong 32 times and below the base rate ([eval](eval/ombudsman/RESULTS.md)), so Haq cites the clause and real awards instead of reasoning about them | |
| Approve and send the messages, the grievance and the Ombudsman complaint; decide the claim | **People**: the family or their advisor; then the insurer and the Ombudsman | Nothing leaves Haq without approval |

**Mistakes Haq is built to avoid**, from Superlinked's own guide to claims agents ([Small Open Models for Insurance](https://superlinked.com/blog/insurance-claims-on-small-open-models)):

| The mistake | How Haq avoids it, and where it is tested |
|---|---|
| Trusting arithmetic over numbers the same model extracted | Each bill line must match the insurer's letter, read by a different model from a different document ([eval/independent](eval/independent/RESULTS.md)) |
| An OCR model filling in a blank field with a value it worked out | A blank amount on the bill must not become a number ([eval/independent](eval/independent/RESULTS.md#blank-field)) |
| Treating a missing record as a failed check | A line the letter does not show is a question for the insurer, never a claim ([invariant 4](tests/test_invariants.py)) |
| Accusing without evidence | A deduction is called wrong only when the rule it breaks is quoted from the wording; anything Haq cannot see (room-category billing, a cheaper room) is a question |
| Assuming a quote check verifies reasoning | Haq does not reason in prose about clauses; it quotes them and does the arithmetic in code |
| Sending real claims data out without approval | The [privacy section](#privacy-health-data): the live demo keeps nothing of yours, and for real claims `SIE_BASE_URL` can point at a self-hosted SIE |

## How Haq meets the Track 1 brief

| The brief asks for | Where it is in Haq |
|---|---|
| Use SIE for the model work | 10 models on SIE, 9 in the product and 1 for evaluation ([table](#sie-models-used-and-where)); every call is logged with its credits ([`haq/sie.py`](haq/sie.py)); [what SIE adds](eval/no_sie/RESULTS.md), measured against Tesseract and fuzzy matching |
| Read at least three input formats and two languages | Bill photos (GLM-OCR, LightOnOCR fallback), PDFs (docling), voice notes (Whisper, two passes) and text; Hindi, Hinglish and English in, replies in 12 Indian languages ([`haq/read.py`](haq/read.py), [`haq/messages.py`](haq/messages.py)) |
| Decide from the workflow's rules and history, and explain why | Rules read from the policy wording and quoted word for word ([`haq/policy_text.py`](haq/policy_text.py)); every rupee in plain Python ([`haq/rules.py`](haq/rules.py)); every line carries its reason and clause; real Ombudsman awards cited ([`haq/precedent.py`](haq/precedent.py)) |
| Reply in the other person's language, with a guard model on every message, and money waiting for a person | Each reply passes a number check, a back-translation check and Qwen3Guard; nothing is sent until the family or advisor approves; the Ombudsman step waits for the 30-day rule |
| Structured JSON along with the messages | `result.json` for every case ([`runs/`](runs/)), sealed with a signature anyone can verify ([`haq/seal.py`](haq/seal.py)) |
| Five cases across three formats and two languages | [The eight cases](#the-eight-cases-demo-requirements): six settlements exact to the rupee (one a cataract sub-limit, the brief's own example), plus missing papers before filing (case 6) and an insurer's query letter (case 7), the two other jobs the brief's health-insurance example names |
| One messy reference matched correctly | Case 1: "अटेंडेंट खाना" and "किट" in a voice note matched to IRDAI non-payable items ([matching eval](eval/matching/RESULTS.md): 0 costly errors in 62 lines) |
| One unclear case where it asks instead of guessing | Case 1: an unclear voice reference fits two deductions, so Haq asks which; case 5: a merged row, so Haq asks the insurer for the breakup; any photo too blurry to read |
| One case held back by a rule | Case 1: the family asks to go to the Ombudsman, and the 30-day rule holds it until 25 December |

## The eight cases (demo requirements)

| Case | Input formats | Language | What it tests | Result |
|---|---|---|---|---|
| c1 Kavita | 2 photos, 2 PDFs, 7 voice notes, 4 texts | Hindi, Hinglish | Exempt heads cut; **unclear voice reference → asks** (two candidates, does not guess), then resolves the family's answer; messy references ("अटेंडेंट खाना", "किट") matched to IRDAI items; **Ombudsman request held by the 30-day rule** (eligible 25 Dec); approval | ₹11,495 ✔ |
| c2 Meena | photos, PDFs | Hindi | Room *within* the limit, but the insurer used the wrong limit and cut everything | ₹9,183 ✔ |
| c3 Suresh | photos, PDFs | English | The insurer was right: Haq must say there is nothing to claim | ₹0 ✔ |
| c4 Farida | photos, PDFs | Hindi | Proportionate deduction wrongly applied to pharmacy, consumables, diagnostics and an implant | ₹18,881 ✔ |
| c5 Rohan | photos, PDFs | English | The letter **merges two heads into one row**: Haq checks what it can and asks the insurer for the line-wise computation, instead of pairing by name | ₹2,216 ✔ + 1 question |
| c6 Sunita | photos, PDFs | Marathi | **Before filing**: Haq reads the policy's list of 14 claim documents and its 15-day limit, says what each file is (with a score), and decides from the bill and discharge summary which documents apply (surgery, implant, a claim above ₹1 lakh) | 8 papers missing, file by 15 Dec ✔ |
| c7 Imran | PDF letter, photo, PDF | Hindi | **The insurer's query letter**: each request matched to the policy's list with a score; two that fit nothing clearly ("indoor case papers", "two years of records") are flagged, not forced onto a match | 3 of 5 on the list ✔ |
| c8 Lakshmi | photos, PDFs | Tamil | **A disease sub-limit**: the insurer capped a cataract operation at a flat ₹25,000. Haq reads the cap from the wording (25% of the sum insured or ₹40,000, whichever is lower, per eye), confirms from the discharge summary that this is a cataract claim, and recomputes the co-payment on the right amount. Discharge summary read twice (code and GLiNER2), and both say cataract | ₹14,250 ✔ |

All people, hospitals and insurers are fictional, and every page is stamped "SYNTHETIC DEMO DOCUMENT". The policy wording is real: Go Digit's Arogya Sanjeevani, UIN GODHLIP24179V022324. The voice notes use **synthetic voices (ElevenLabs)**, made from scripts we wrote.

## Proof

### Same claim, three ways ([`eval/cases/`](eval/cases/RESULTS.md))

| Arm | c1 | c2 | c3 | c4 | Exact |
|---|---|---|---|---|---|
| **Haq** (SIE reads and matches, Python decides) | ✔ | ✔ | ✔ | ✔ | **4/4** (c5 too) |
| Everything on SIE, LLM does the audit (Qwen3.8-27B + retrieved clauses) | ✘ | ✘ | ✔* | ✘ | 1/4 |
| claude-sonnet-5-5 alone, photos + PDFs + full wording (3 runs) | ✔ | ✔ | ✔ | ✔ | 4/4 per run (2 runs of c4 not completed: API credit ran out) |
| claude-opus-5-5 alone | ✔ | ✔ | ✔ | ✔ | 4/4 |

\* right total for the wrong reason (it marked a line wrong).

What we learned:
- **A frontier baseline caught a rule we had missed.** Sonnet's first answers differed from ours by exactly 5%. Arogya Sanjeevani has a mandatory 5% co-payment. Haq now reads it from the wording and tests for it. With our first, looser question, Opus applied the co-pay in only 1 of 4 cases. With the sharper question, both frontier models match Haq.
- **We do not claim to beat a frontier model on clean synthetic documents.** What Haq gives instead: every rupee comes from code you can read, every cited clause is verified word for word, the same input gives the same answer, and it runs on open models that can be self-hosted. That last point matters for a family's medical records.
- **The small LLM should not do the maths.** It priced rooms at the cap even when the room cost less, and it ignored the co-pay. Its 8k context cannot hold the wording anyway.

### Messy phone photos ([`eval/photos/`](eval/photos/RESULTS.md))

The five cases again, with photos tilted with a shadow, dim and grainy, blurry and compressed, sideways, and the settlement letter photographed instead of a PDF. **30/30 amounts exact, and every bill line read correctly.** Sideways photos failed at first (WhatsApp drops the phone's rotation flag); Haq now turns a landscape page that doesn't add up. Pushed further, with heavy blur and compression, reading breaks at level 3 of 4. **At that point Haq stops and asks for a clearer photo. In the stress test it never gave a wrong amount.**

### Blind held-out set C ([`eval/blind_c/`](eval/blind_c/RESULTS.md))

Ten more claims, written later by a new agent to try what set B did not: ICU caps, a 10% co-payment where the policy says 5%, conditionally payable items (sterile gloves, ECG electrodes, LS belt) and rounding traps. **5/10 on the first run, 8/10 after three fixes taken from the wording; the two misses are ₹1 each.** Set B and the demo cases did not change.

### Blind held-out set ([`eval/blind/`](eval/blind/RESULTS.md))

Ten claims written from the policy wording alone by a separate agent with no access to Haq's code, cases or results.
They use six more Indian languages, a hospital without room-category billing, an overpaid line, a ₹1 lakh policy and more.

| Run | Exact | What changed |
|---|---|---|
| First | 2/10 | 6 cases crashed: replies only supported Hindi, Marathi and English |
| Second | 7/10 | Replies in 12 Indian languages; number check reads every script's digits |
| Third | **8/10** | "Investigations" (plural) now reads as diagnostics; it had been matched to "medical records" |

Still wrong: a hospital that does not bill by room category (Haq cannot see this in the documents and should ask), and
one disputed line of laparoscopy instruments. Details in the results file.

### Same bills, two real policy wordings ([`eval/wordings/`](eval/wordings/RESULTS.md))

SBI General's 2020 Arogya Sanjeevani wording exempts only medicines from the room-rent cut; Go Digit's also exempts
consumables, implants and diagnostics. Haq reads each wording and gets all 10 case–wording pairs right: c1 is ₹11,495
under Digit and ₹5,795 under SBI.

### The pieces, measured one at a time

| What | Result | Where |
|---|---|---|
| Reading (GLM-OCR photos with LightOnOCR fallback, docling PDFs) | **201/201 fields** right across the five cases (synthetic, degraded photos) | [`eval/reading/`](eval/reading/RESULTS.md) |
| Bill line → IRDAI non-payable item | **55/62** right, 6 asked, **0 costly errors** after a fix made once this eval had shown one (IV fluids called non-payable). Without the keyword heads: 5 costly errors. bge-m3 alone: 19. String matching: 20 | [`eval/matching/`](eval/matching/RESULTS.md) |
| Outgoing-message checks, live red-team | **6/6 harmful drafts held** (threat, fraud advice, someone else's Aadhaar, bribe, self-harm pressure, false promise); 5/6 legitimate replies passed, 1 held on the safe side | [`eval/redteam/`](eval/redteam/RESULTS.md) |
| Every hold rule, offline | 6 tests: changed number, dropped number, drifted meaning, unsafe and controversial guard verdicts | [`tests/test_outgoing_checks.py`](tests/test_outgoing_checks.py) |

### Real Insurance Ombudsman awards ([`eval/ombudsman/`](eval/ombudsman/RESULTS.md))

We segmented 6,079 awards from the Council for Insurance Ombudsmen's published mediclaim compilations. We kept 118 that are short-settlement disputes with quotes verified word for word, and checked 12 labels by hand ([`review.md`](eval/ombudsman/review.md)). Each predictor sees only the facts recorded before the Ombudsman's analysis.

| Predictor | Family gets money back? | Full / partial / upheld | Confident and wrong |
|---|---|---|---|
| claude-sonnet-5-5 alone | 74% | 56% | 2 |
| claude-sonnet-5-5 + 3 precedents found on SIE (bge-m3 + Qwen3-Reranker-4B) | **78%** | 57% | 2 |
| Qwen3.8-27B on SIE + the same precedents | 73% | 50% | **32** |
| Precedent vote only | 74% | 47% | 4 |
| Always "yes" | 81% | – | – |

This is a negative result, and we report it as one. Predicting the Ombudsman from the facts does not beat the base rate, and the small model's self-reported confidence is not a signal you can use. So Haq never shows a "chance of winning". It shows the rupee gap and the clause. Precedent retrieval on SIE does help a frontier model (+4 points) and is kept as context for complaints.

**What we kept: real precedents in the family's letters.** Haq predicts nothing, but it does cite. For every wrong deduction it finds published awards where the Ombudsman directed the insurer to pay in a proportionate-deduction dispute (bge-m3 retrieval, then Qwen3-Reranker-4B, over 109 unique verified awards; [`haq/precedent.py`](haq/precedent.py)). The grievance letter and the Ombudsman complaint quote each award's outcome sentence word for word, with its complaint number and award date. A test checks every quote against the award text. The complaint also gives the statistic: in 48 of the 55 decided room-rent and proportionate-deduction awards reviewed, the insurer was told to pay. Names in the award texts are redacted ([`redact.py`](eval/ombudsman/redact.py)).

## SIE models used (and where)

Every model below is served by [SIE](https://github.com/superlinked/sie) Serverless through `sie_sdk` ([`haq/sie.py`](haq/sie.py) logs and caches each call). Model names live in [`rules.yaml`](rules.yaml).

| Step | SIE model | SIE call | Where in the code | Credits on case 1 (cold) |
|---|---|---|---|---|
| Bill photos → tables | `zai-org/GLM-OCR`; re-read with `lightonai/LightOnOCR-3-4B` when the rows don't add up to the bill's Total | `extract` | [`haq/read.py`](haq/read.py) `read_photo`, [`haq/pipeline.py`](haq/pipeline.py) `checked_photo` | 50 (was 283 with LightOnOCR) |
| Discharge summary, settlement letter → markdown | `docling` | `extract` | `read_pdf` | 80 |
| Hindi / Hinglish voice notes → text (two passes, plain and Hindi-hinted) | `openai/whisper-large-v3-turbo` | `extract` | `read_voice` | 882 |
| Bill line → IRDAI non-payable item; bill line → head (fallback); voice note → intent and the lines it means | `BAAI/bge-m3` + `Qwen/Qwen3-Reranker-4B` | `encode`, `score` | [`haq/match.py`](haq/match.py), [`haq/heads.py`](haq/heads.py), [`haq/conversation.py`](haq/conversation.py) | 62 |
| Reply in Hindi, and back-translation check | `tencent/Hy-MT2-1.8B` | `chat_completions` | [`haq/messages.py`](haq/messages.py) | 1,712 |
| Meaning check of the back-translation | `BAAI/bge-m3` | `encode` | `back_similarity` | ~0 |
| Guard on every outgoing message | `Qwen/Qwen3Guard-Gen-4B` | `chat_completions` | `guard` | 31 |
| Discharge summary → dates, diagnosis, procedure, implant (a second reader, checked against code) | `fastino/gliner2-base-v1` | `extract` | [`haq/fields.py`](haq/fields.py) | 2 |
| Real Ombudsman awards cited in the letters | `BAAI/bge-m3` + `Qwen/Qwen3-Reranker-4B` | `encode`, `score` | [`haq/precedent.py`](haq/precedent.py) | ~0 for bge-m3, plus one rerank |
| Ombudsman precedents (evaluation) | `BAAI/bge-m3` + `Qwen/Qwen3-Reranker-4B`; `Qwen/Qwen3.8-27B-FP8` | `encode`, `score`, `chat_completions` | [`eval/ombudsman/predict.py`](eval/ombudsman/predict.py) | 6,416 for 118 awards |

Case 1 with all seven voice notes costs about 2,800 credits cold, most of it Hindi translation. Credits per step are from a live run with the cache off.

## Try another model (what we measured)

**Bake-off, one model swapped at a time, live on SIE** ([`eval/bakeoff/`](eval/bakeoff/RESULTS.md)):

| Step | Models compared | Result | Kept |
|---|---|---|---|
| Bill photos (159 fields) | LightOnOCR-3-4B, LightOnOCR-2-1B, GLM-OCR | All 159/159; GLM-OCR 25 cr and <1 s a photo vs 127 cr and ~5 s | **GLM-OCR**, LightOnOCR as the fallback when totals don't match |
| Hindi replies (16 messages) | Hy-MT2-1.8B, madlad400-3b, Qwen3.5-4B, Gemma-4-31B | All keep the numbers (madlad lost one); Gemma best on meaning and 6× cheaper but leaves English phrases; Qwen 6× cheaper with small errors | **Hy-MT2** (cleanest Hindi); a one-line swap in `rules.yaml` |
| Message → intent (16 messages) | Qwen3-Reranker-4B, Qwen3-Reranker-0.6B | 16/16 vs 12/16; 0.6B's misses are confident | **Reranker-4B** |

Earlier swaps, found while building:

| Step | Tried | What happened | Kept |
|---|---|---|---|
| Voice-note intent | `fastino/GLiNER2.5-Decide` | On Hindi it picked the first option every time | Qwen3-Reranker-4B scoring each intent description |
| Hindi replies | `google/madlad400-3b-mt` | Dropped whole sentences | Hy-MT2-1.8B, with a sentence-count check and per-sentence retry |
| Hindi replies | Hy-MT2 with the full glossary in every prompt | Wrote "कंज्यूमेबल्स" (consumables) for "medical records department" | Glossary limited to terms present in the text; back-translation check |
| Guard | Qwen3Guard judging the Hindi as a user prompt | Flagged a plain claim explanation as "Non-violent Illegal Acts" | The same model judging it as the assistant's reply: Safe |
| Bill line → IRDAI item | Reranker on every line | "Single AC" matched "air conditioner charges"; total recoverable came out ₹21,433 instead of the correct amount | Keyword heads first; clear medical heads never go to the IRDAI matcher |
| The audit itself | Qwen3.8-27B on SIE | 1 of 4 cases | Python rules |
| Ombudsman verdict | Qwen3.8-27B on SIE | 32 confident-and-wrong answers out of 118 | No verdict prediction in the product |

## How it works

```mermaid
flowchart LR
  subgraph IN["What the family sends (web app or Telegram)"]
    P["Bill photos"]
    D["Letter, discharge summary (PDF or photo)"]
    V["Voice notes in Hindi / Hinglish"]
  end
  W["Policy wording"]

  subgraph READ["Read: small models on SIE"]
    OCR["GLM-OCR, LightOnOCR if rows don't add up"]
    DOC["docling"]
    ASR["Whisper large-v3-turbo"]
    NER["GLiNER2: summary read a second time"]
  end

  subgraph CHECK["Check: plain Python, with one SIE matching step"]
    T["Tables and amounts; rows must add up to the bill's Total"]
    X["Each bill line against the insurer's Claimed column"]
    M["Line to head and IRDAI item: bge-m3 + Qwen3-Reranker-4B, asks when unsure"]
    R["Rules from the wording: room limit, exempt heads, co-pay, sub-limits, documents, deadlines"]
    A["Audit: every rupee, line by line, clause quoted"]
  end

  subgraph OUT["Reply: waits for a person"]
    MSG["Message in the family's language: Hy-MT2, numbers check, back-translation, Qwen3Guard"]
    LET["Grievance letter and Ombudsman draft, held by the 30-day rule"]
    J["JSON record"]
  end

  P --> OCR --> T
  D --> DOC --> T
  D --> NER --> R
  V --> ASR --> A
  W --> R
  T --> X --> M --> A
  R --> A
  A --> MSG
  A --> LET
  A --> J
  MSG --> H(["Person approves"])
  LET --> H
```

In words: SIE's small models read the photos, PDFs and voice notes. Plain Python turns that into tables and checks them twice: against the bill's own Total, and against the insurer's letter. bge-m3 with Qwen3-Reranker-4B says which head and IRDAI item each line is, and asks when two are close. The rules come from the policy wording itself, with every quoted clause found word for word. Code works out every rupee. The reply is translated, checked for numbers, meaning and safety, and then waits for a person.

The **workflow** (reading, audit, drafting) is deterministic code that calls SIE models for perception and language. The **conversational turn handler** decides what to do with each new voice note or text. Below a reranker score of 0.3 no intent fits, and the message is handed to a person; medical questions go to the doctor. It never sends anything: each turn produces a message whose status is `pending_approval`, or `held` if a check failed.

## Closest products

- **Insurance Samadhan** (and its Polifyx app) is the closest. It is a grievance-redressal service that takes up complaints, including 3,744 short-settlement or deduction complaints in its health register as of 24 November 2026 ([Mediainfoline](https://www.mediainfoline.com/health/health-insurance-made-up-64-5-of-complaints-at-insurance-samadhan-court-route-takes-close-to-3-years)). It is human-led and service-priced. Haq does the line-by-line audit and the first letter in minutes, in the family's language, for an advisor or the family to send.
- In this hackathon, **ClaimSathi** (Mohak-Singhal/claimsathi) helps prepare a health claim *before* it is filed: documents, amounts, missing information. Haq covers that step too (case 6), and then what follows: the insurer's query letter, the audit of each deduction against the wording, the grievance and the Ombudsman step, and before all of it the room choice at admission.
- **Outside India, Claimable and Counterforce Health** (US) use AI to draft appeal letters for denied health claims ([Bloomberg, Apr 2026](https://www.bloomberg.com/news/features/2026-04-22/ai-and-mark-cuban-among-startup-s-tools-to-fight-denied-health-care-claims); [Wikipedia](https://en.wikipedia.org/wiki/Counterforce_Health)). They appeal outright refusals with a model-written letter. Haq audits partial payments line by line, with every rupee worked out in code from the policy wording, under IRDAI's lists, NPPA prices and the Ombudsman's 30-day rule, from phone photos and voice notes in Indian languages, and it starts before admission and before filing.
- Policy-comparison and claim-assistance desks at brokers (for example Policybazaar's claim assistance) help with the insurer relationship, but they do not audit each deduction against the wording.

## Privacy (health data)

Hospital bills and discharge summaries are health data, and India's Digital Personal Data Protection Act, 2023 applies to them.
- **What leaves the machine:** the documents and voice notes go to SIE Serverless to be read, and drafts go to SIE to be translated and checked. No other service sees them. Sending anything to the insurer is the family's or advisor's act, after approval.
- **What Haq keeps:** each run's results stay in the folder it writes to (`runs/`), on the machine that ran it. Nothing goes to a database.
- **For real claims, run SIE yourself:** point `SIE_BASE_URL` at an SIE server in your own environment ([self-hosted quickstart](https://superlinked.com/docs/quickstart)); nothing else changes.
- **The live demo keeps nothing of yours.** Your uploads are copied to a temporary folder that is deleted when the run ends. Gradio's own copies are removed within ten minutes. No model response about your documents is written to the server's cache ([`sie.WRITE_CACHE`](haq/sie.py), with a [test](tests/test_privacy.py)). Only the sample claims are cached.
- **The Ombudsman awards in the repo are public documents with names removed** ([`redact.py`](eval/ombudsman/redact.py)). Earlier commits still hold the unredacted file, as noted under Limitations.

## Limitations (honest)

- On 20 blind claims Haq is 16/20 exact. Of the four misses, two are ₹1 (one deliberate: Haq does not dispute ₹1 roundings), one is a hospital that does not bill by room category (Haq shows that amount and says to ask), and one is a disputed laparoscopy-instrument line.
- The evaluation cases are synthetic. We tested phone-photo damage (tilt, shadow, dim light, blur, compression, sideways), but not handwriting, multi-page bills, crumpled paper or package rates, and not real patient documents.
- The rules engine covers the Arogya Sanjeevani family: room and ICU caps, proportionate deduction with exceptions, the IRDAI non-payable lists, and co-pay. Of the sub-limits it covers cataract; it does not yet check the modern-treatments limit (50% of the sum insured) or the ambulance limit, package-rate hospitals, or room categories in other products.
- When both room and ICU exceed their caps, Haq uses the room ratio. Policies differ on this, and Haq does not yet ask.
- The back-translation check catches gross drift (a flipped verdict scored 0.69) but not a single wrong noun (the "consumables" error scored 0.89). The glossary fix is what caught that one.
- The Ombudsman awards are from 2012–2018 compilations. Wordings have changed since, and the labels were drafted by an LLM and spot-checked, not fully hand-labelled.
- The Hindi was reviewed by us, not by a professional translator.
- When the bill-line matcher is unsure ("ask"), the line keeps its bill head and is treated as payable; it is not raised as a question to the family.
- Haq assumes the hospital bills by room category, so the proportionate deduction can apply. It cannot check this from the documents; it shows the amount due if the hospital does not, and tells the advisor to ask. It also cannot know whether a room within the limit was available, so it tells the advisor to ask the hospital and cites the two awards that turned on it; it never adds that to the claim.
- Languages other than Hindi (Tamil, Bengali and nine more) go through the same number, meaning and safety checks, but nobody has reviewed those replies.
- The live app (Render free plan) sleeps when idle; the first visit can take about 50 seconds.
- Document layouts: tested on our samples and one TPA layout ([eval/layouts](eval/layouts/RESULTS.md)). A letter with no per-head table, or a bill in a layout whose column names are not in Haq's lists, is rejected with a message rather than read wrongly; a letter without the sum insured makes Haq ask for it.
- The Telegram bot keeps a chat's files in memory until `/check`; if the free server restarts in between, it asks for them again.
- The guard rule for "Controversial: PII" verdicts on a family's own claim ([above](#how-haq-splits-the-job)) was set from 3 messages and tested on 4 unsafe replies; it has not been tested at scale.
- The Ombudsman award texts in the repo have names stripped (`eval/ombudsman/redact.py`); this is best-effort and earlier commits still hold the unredacted file.

## Setup

```bash
cp .env.example .env    # SIE_API_KEY from console.superlinked.com; Anthropic key only for the comparison
pip install -e ".[llm,dev]"
python -m haq.demo                 # all eight cases, writes runs/<timestamp>/; runs without a key by replaying
                                   # the recorded SIE responses (data/sie_replay.jsonl.gz); HAQ_NO_REPLAY=1 HAQ_NO_CACHE=1 calls SIE live
python -m pytest tests             # 98 tests, offline, including the blind, photo and wording evals replayed (CI runs them on every push)
python eval/matching/run.py; python eval/reading/run.py; python eval/redteam/run.py
python scripts/build_site.py       # rebuilds the demo page in docs/ from the latest run
python eval/cases/compare.py       # the three-way comparison (needs ANTHROPIC_API_KEY)
python scripts/fetch_ombudsman_awards.py && python eval/ombudsman/predict.py   # the Ombudsman benchmark
```

Data sources are in [`data/README.md`](data/README.md). No real patient data is used. How AI was used to build and run this: [`AI_USAGE.md`](AI_USAGE.md). What we learned about SIE itself, for the Superlinked team: [`docs/SIE_FINDINGS.md`](docs/SIE_FINDINGS.md).

## Licence

MIT. See [LICENSE](LICENSE).
