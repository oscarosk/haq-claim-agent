# Ombudsman verdict reproduction

118 real Insurance Ombudsman awards on partly-paid health claims (deduction disputes).
Each predictor sees only the facts recorded before the Ombudsman's own analysis.

| Arm | Binary accuracy (family gets money back or not) | 3-way accuracy | Confident and wrong (conf >= 0.8) | No answer |
|---|---|---|---|---|
| frontier | 87/118 (74%) | 66/118 (56%) | 2 | 0 |
| frontier_precedents | 92/118 (78%) | 67/118 (57%) | 2 | 0 |
| sie_precedents | 86/118 (73%) | 59/118 (50%) | 32 | 0 |
| precedent_vote | 87/118 (74%) | 55/118 (47%) | 4 | 0 |

Majority baseline (always 'family gets money back'): 96/118 (81%).
SIE credits for the sie_precedents arm: 6,416; frontier tokens in/out: 82,389/18,781.

## What this shows

**Nobody predicts the Ombudsman well from the facts, a frontier model included.** Every arm is below the trivial
"always say the family wins" baseline (81%), because 96 of 118 complaints got at least some money back. The
3-way split (full vs partial) is where all arms are weakest: a frontier model alone calls 14 "full" wins "partial".

Three things follow, and they shaped Haq's design:

1. **Haq does not predict verdicts.** It computes what the policy says should have been paid, line by line, and
   cites the clause, the IRDAI list item or the NPPA price. The arithmetic is checkable; a verdict guess is not.
2. **Precedents help a frontier model** (+4 points binary, 74% → 78%), so retrieval of similar awards with
   `BAAI/bge-m3` + `Qwen/Qwen3-Reranker-4B` on SIE is useful context for the family's complaint letter.
3. **The 27B model on SIE is badly over-confident** here: 32 answers at confidence ≥ 0.8 were wrong, against 2 for
   the frontier model. A self-reported confidence from a small model is not a signal to act on. Requiring the
   SIE LLM and the precedent vote to agree before saying anything gives 71/87 correct (82%) and stays silent
   on 31 cases. Haq therefore never shows a "chance of winning"; it shows the rupee gap and the rule.

## Labels

Labels were drafted by `claude-sonnet-5-5` from the award text (`label.py`) and kept only when both the
facts boundary and the outcome sentence were found word for word in the award. See `review.md` for a hand check.
