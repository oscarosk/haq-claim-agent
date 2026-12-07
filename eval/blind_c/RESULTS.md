# Blind held-out set C: 10 more claims Haq's builder did not write

Written by a separate agent from the policy wording and the IRDAI list only, without access to Haq's code, demo cases
or results (`data/blind_c/README.md` has what each case tests and the hand-worked answer). Haq ran on them unchanged.

**8/10 recoverable amounts exact** after three fixes; **5/10 on the first run** ([`RESULTS_first_run.md`](RESULTS_first_run.md)). The two remaining misses are ₹1 each.

| Case | Hand-worked | Haq | Lines with the right verdict | Questions and conditional amounts Haq raised |
|---|---|---|---|---|
| b11_meenakshi | ₹0 | ₹0 ✓ | 7/7 | – |
| b12_harpreet | ₹23,342 | ₹23,342 ✓ | 8/8 | – |
| b13_lalitha | ₹5,700 | ₹5,700 ✓ | 7/7 |  If no room-category billing: ₹23,750 |
| b14_rajesh | ₹45,421 | ₹45,421 ✓ | 7/7 |  If no room-category billing: ₹91,021 |
| b15_farida | ₹3,918 | ₹3,917 ✗ | 7/7 | – |
| b16_suresh | ₹2,380 | ₹2,380 ✓ | 11/11 | – |
| b17_kavya | ₹4,037 | ₹4,037 ✓ | 9/9 |  If no room-category billing: ₹17,337 |
| b18_gopal | ₹0 | ₹0 ✓ | 8/8 |  If no room-category billing: ₹9,595 |
| b19_anjali | ₹3,467 | ₹3,466 ✗ | 5/7 |  If no room-category billing: ₹20,960 |
| b20_thomas | ₹13,775 | ₹13,775 ✓ | 8/8 | – |

## What the first run exposed, and what we changed

Set C was written after set B, by a new agent, to try cases set B did not: ICU caps, an insurer that over-paid, a
co-payment taken twice, conditionally payable items and rounding traps. The first run scored 5/10. Each fix comes from
the policy wording, not from the answer key. All three are now in the product, with tests, and the demo cases and
set B are unchanged (5/5 and 8/10).

- **b13: "SICU charges" was not seen as ICU.** The ICU pattern knew "ICU", "ICCU" and "NICU" but not "SICU", so the
  line was matched to an IRDAI room-charge item and treated as not payable. It now also recognises SICU, MICU, PICU, CCU,
  HDU and "critical care".
- **b16 and b17: items the wording makes payable under a condition.** The IRDAI list only says "GLOVES", "ECG ELECTRODES",
  "URINE BAG" and "LUMBO SACRAL BELT". The policy's own list adds the conditions: sterile gloves are payable, up to 5 ECG
  electrodes for an OT or ICU case, one urine bag per 24 hours, and an LS belt after lumbar spine surgery. Haq now reads
  these conditions from the wording ([`haq/conditions.py`](../../haq/conditions.py)). It checks them against the bill
  line and the discharge summary, and quotes the condition as its reason. Any condition it cannot check leaves the item
  not payable, as before.
- **b15: a co-payment above the policy's.** The insurer took 10% "for age above 60"; the wording sets 5%. Haq used to
  flag the mismatch but did not add it to the amount due. Now the difference is added, and the letter quotes the
  co-payment clause.
- **Rounding:** line amounts and the co-payment now round half up, as claim computations do. Python's `round()` sends
  2,252.5 to 2,252.

The two that still differ, both by ₹1:

- **b15 (₹3,917 against ₹3,918).** The insurer's letter itself gives two co-payment figures, ₹7,834 in the table and
  ₹7,835 in the reason. Haq uses the table.
- **b19 (₹3,466 against ₹3,467).** The insurer truncated two lines (17,187.5 to 17,187 and 2,252.5 to 2,252). Haq does
  not claim differences of ₹1 or less per line, so it skips those. This is deliberate: a letter that disputes ₹1 roundings
  weakens the real claim.
