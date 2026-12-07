# Bill line → IRDAI non-payable item (62 labelled lines)

39 lines are IRDAI items, 23 are ordinary payable charges. Lines written after thresholds were frozen.

| Arm | Right | Asked | Payable called non-payable | IRDAI item missed or wrong |
|---|---|---|---|---|
| haq | 55/62 | 6 | 0 | 1 |
| no_keywords | 50/62 | 6 | 5 | 1 |
| embed_only | 43/62 | 0 | 10 | 9 |
| string | 42/62 | 0 | 5 | 15 |

## Where each arm went wrong

**haq**: Inj Ceftriaxone 1 g → ASK (want PAYABLE); IV fluids NS 500 ml → ASK (want PAYABLE); IV cannula 20G → II-24 (want I-68); Suture material (vicryl 2-0) → ASK (want PAYABLE); Oxygen charges (in ward, 2 days) → ASK (want PAYABLE); Blood transfusion - 2 units PRBC → ASK (want PAYABLE); Medical consumables → ASK (want PAYABLE)

**no_keywords**: Room rent - Deluxe AC (3 days) → II-23 (want PAYABLE); ICU charges (2 days) → II-31 (want PAYABLE); Nursing charges → I-52 (want PAYABLE); X-ray chest PA view → III-16 (want PAYABLE); Inj Ceftriaxone 1 g → ASK (want PAYABLE); IV fluids NS 500 ml → II-24 (want PAYABLE); IV cannula 20G → II-24 (want I-68); Suture material (vicryl 2-0) → ASK (want PAYABLE); Oxygen charges (in ward, 2 days) → ASK (want PAYABLE); Blood transfusion - 2 units PRBC → ASK (want PAYABLE); Intraocular lens (IOL) → ASK (want PAYABLE); Medical consumables → ASK (want PAYABLE)

**embed_only**: Attendant food charges (4 days) → I-24 (want I-9); Patient attendant meals → I-25 (want I-9); Diet for relative → PAYABLE (want I-9); Kit → PAYABLE (want I-58/II-27); Face mask N95 → PAYABLE (want I-60/II-15); Crepe bandage 10 cm → PAYABLE (want I-16); Walker charges → PAYABLE (want I-34); Misc. charges → III-11 (want II-35); Room rent - Deluxe AC (3 days) → II-31 (want PAYABLE); ICU charges (2 days) → II-31 (want PAYABLE); Nursing charges → I-21 (want PAYABLE); Surgeon fee → III-20 (want PAYABLE); Anaesthetist charges → III-15 (want PAYABLE); OT charges → I-24 (want PAYABLE); IV cannula 20G → PAYABLE (want I-68); Oxygen charges (in ward, 2 days) → II-31 (want PAYABLE); Intraocular lens (IOL) → I-18 (want PAYABLE); Pharmacy (see itemised bill) → III-14 (want PAYABLE); Medical consumables → I-31 (want PAYABLE)

**string**: Attendant food charges (4 days) → I-24 (want I-9); Patient attendant meals → I-24 (want I-9); Diet for relative → PAYABLE (want I-9); Kit → III-14 (want I-58/II-27); Ortho kit → IV-10 (want I-58); TV charges → III-6 (want I-22); Gloves (sterile) x 20 → I-15 (want I-56); Surgical gloves → III-20 (want I-56); Walker charges → II-5 (want I-34); Registration fee → I-63 (want IV-1); Documentation charges → IV-14 (want II-29); Misc. charges → I-23 (want II-35); Visitor pass → I-13 (want II-32); Dietician charges → II-28 (want IV-9); ICU charges (2 days) → I-23 (want PAYABLE); Nursing charges → I-28 (want PAYABLE); Anaesthetist charges → IV-14 (want PAYABLE); OT charges → I-33 (want PAYABLE); IV cannula 20G → PAYABLE (want I-68); Medical consumables → I-31 (want PAYABLE)


## Reading the table

- **"Asked"** is the matcher's own verdict: two items too close, or none clearly above the bar. Haq then does not treat
  the line as non-payable; it keeps it under its bill head (pharmacy, consumables...) and records the close candidates.
  All of Haq's "asked" lines are payable charges, so in the audit they end up right.
- **Before a fix made after this eval was first run: 1 costly error.** "IV fluids NS 500 ml" was matched to List II item
  24 ("IM IV injection charges"), so Haq would have agreed with an insurer that cut it. Fix: injections, tablets, syrups,
  IV fluids and saline now read as medicines before the IRDAI matcher sees them. **After: 0 costly errors, 61 of 62 lines
  with the right outcome.** The fix was made after seeing this result, so read the "after" number with that in mind; the
  blind set (`eval/blind/`) is the fairer test.
- The remaining error: "IV cannula 20G" was matched to List II item 24 instead of
  List I item 68 (Vasofix Safety, a cannula brand); both are non-payable, so only the citation is wrong.
- The keyword heads are what stop "Room rent – Deluxe AC" becoming "air conditioner charges" and "Nursing charges"
  becoming "private nurses": without them, 5 payable lines are called non-payable.
- Embedding similarity alone, or string matching, gets about 2 in 3 right and makes 15–20 costly errors.
- 62 lines labelled by us; small, and not independently written. Read it as a sanity check, not a benchmark.
