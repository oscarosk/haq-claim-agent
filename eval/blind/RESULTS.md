# Blind held-out set: 10 claims Haq's builder did not write

Written by a separate agent from the policy wording and the IRDAI list only, without access to Haq's code, demo cases
or results (`data/blind/README.md` has what each case tests and the hand-worked answer). Haq ran on them unchanged.

**8/10 recoverable amounts exact** after two fixes; **2/10 on the first run.**

| Case | Hand-worked | Haq | Lines with the right verdict | Questions and conditional amounts Haq raised |
|---|---|---|---|---|
| b01_anita | ₹4,845 | ₹3,705 ✗ | 5/6 |  If no room-category billing: ₹14,228 |
| b02_ramesh | ₹18,050 | ₹18,050 ✓ | 6/6 | – |
| b03_kamala | ₹0 | ₹0 ✓ | 7/7 | – |
| b04_suresh | ₹6,080 | ₹0 ✗ | 5/7 |  If no room-category billing: ₹6,080 |
| b05_farida | ₹12,825 | ₹12,825 ✓ | 7/7 |  If no room-category billing: ₹38,475 |
| b06_gopal | ₹1,520 | ₹1,520 ✓ | 7/7 |  If no room-category billing: ₹6,745 |
| b07_joseph | ₹0 | ₹0 ✓ | 7/7 |  If no room-category billing: ₹7,410 |
| b08_meera | ₹1,900 | ₹1,900 ✓ | 6/6 |  If no room-category billing: ₹4,180 |
| b09_harish | ₹6,460 | ₹6,460 ✓ | 8/8 | – |
| b10_vikram | ₹4,750 | ₹4,750 ✓ | 7/7 |  If no room-category billing: ₹12,350 |

## What happened, honestly

**First run: 2/10.** Six cases crashed: the writer gave the families Tamil, Telugu, Kannada, Malayalam, Bengali and
Gujarati, and Haq only knew Hindi, Marathi and English. Fixed: replies now go out in 12 Indian languages, and the
number check reads every script's digits. First-run table: `RESULTS_first_run.md`.

**Second run: 7/10.** One real bug: a line called "Investigations (CBC, RFT, ECG, USG...)" did not match the diagnostics
keyword (singular "investigation" only), went to the IRDAI matcher, and was matched to "Medical records", so Haq agreed
with a wrong cut. Fixed (plural forms) and a test added. **Third run: 8/10.**

The two that still differ:

- **b04, the hospital does not bill by room category.** The policy then forbids the proportionate cut on other heads.
  Nothing in the bill or the letter says how the hospital bills, so Haq assumes it does and finds nothing wrong. Haq now
  also works out the amount due if the hospital does *not* bill by room category, quotes note 3 of the wording, and tells
  the advisor to ask the hospital. For b04 that conditional amount is ₹6,080, the hand-worked answer. We still count b04
  as a miss, because Haq's headline answer was ₹0.
- **b01, "Surgical consumables (trocar, clip applier...)".** Haq matched the line to IRDAI List III item 10
  ("arthroscopy and endoscopy instruments"), which are not payable separately. The writer treated it as consumables,
  which are exempt from the room-rent cut and payable. The writer flagged this kind of item as arguable; a real dispute
  would turn on the hospital's itemised list. We record it as a disagreement, not a win.

Both fixes made during this test are in the product now, and the demo cases still come out exact.
