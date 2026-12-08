# What SIE adds: Haq with and without it

The same 55 claims (the five demo cases, the 20 blind claims of sets B and C, and the 30 messy-photo runs), three ways.
Only the reading and the matching change; the rules, the arithmetic, the photo check and the questions are the same code
([`run.py`](run.py)). The arm without SIE makes no SIE call at all: the runner fails if one is made.

| | Haq (SIE reads and matches) | SIE reads, fuzzy matching | No SIE (Tesseract, pdftotext, fuzzy matching) |
|---|---|---|---|
| demo cases (5) | **5 exact** | 1 exact, 4 wrong | 0 exact, 5 asked for a clearer photo |
| blind claims (20) | **16 exact** | 10 exact, 10 wrong | 0 exact, 20 asked for a clearer photo |
| messy photos (30) | **30 exact** | 6 exact, 24 wrong | 0 exact, 30 asked for a clearer photo |
| **all 55** | **51 exact**, 4 wrong (two by ₹1) | 17 exact, **38 wrong** | 0 exact, 55 asked |

**SIE's reading.** Tesseract 5, even run the way a careful engineer would (grayscale, upscaled, thresholded, sparse-text
mode, rows rebuilt from the word positions), merges and drops rows of these photographed bill tables. Not one of the 55
bills added up to its own Total, so the photo check stopped every claim and asked for a clearer photo. That is safe, but
it means no claim gets checked. With SIE's GLM-OCR (and LightOnOCR as the fallback) every bill is read.

**SIE's matching.** With SIE's reading kept but the IRDAI matching done by fuzzy string matching, 38 of 55 amounts
are wrong: 36 claim too much and 2 too little. In 10 claims the insurer was right, and this arm
would still send it a complaint asking for money. The reason is lines like "Attendant food (3 days)": fuzzy matching
does not connect it to the IRDAI item for food other than the patient's diet, so it treats the charge as payable. In
case c3 that becomes a demand for ₹1,140 the family is not owed. bge-m3 with Qwen3-Reranker-4B matches by meaning and
gets these right ([matching eval](../matching/RESULTS.md): 0 costly errors).

**What this test found in Haq itself.** Blind claim b14's bill has the line "Implant - Total knee prosthesis 1,18,000".
Haq's check for the bill's own Total took that line for the Total row, so the rows (₹3,23,040) did not "add up" and the
new photo check refused a readable bill. Now only a row whose first word is Total (or Grand, Net or Bill Total) counts,
with a test. Both blind sets are back to 8/10.

Messages are skipped in the two comparison arms, because no amount depends on them; with SIE they are translated,
back-translated and guarded as in the rest of the repo.
