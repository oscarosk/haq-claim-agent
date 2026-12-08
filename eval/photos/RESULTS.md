# Messy phone photos

The five demo cases, rerun with their photos made to look like real phone shots ([`degrade.py`](degrade.py), fixed seeds).
Haq runs unchanged, with live OCR on SIE. Each run is checked for the amount due and for every bill line read.

**30/30 amounts exact, and every bill line read correctly in all of them.**

| Condition | What it simulates | Amounts exact | Bill lines read right | Sample |
|---|---|---|---|---|
| tilted with shadow | Shot at an angle on a table, with a shadow across the page | 5/5 | 39/39 | [photo](samples/tilted_with_shadow.jpg) |
| dim and grainy | Ward lighting: dark, low contrast, sensor noise | 5/5 | 39/39 | [photo](samples/dim_and_grainy.jpg) |
| blurry and compressed | Slight hand-shake blur, downscaled and sent through a messaging app's JPEG compression | 5/5 | 39/39 | [photo](samples/blurry_and_compressed.jpg) |
| sideways | Photographed in landscape, so the page is rotated 90 degrees | 5/5 | 39/39 | [photo](samples/sideways.jpg) |
| letter photographed | The settlement letter photographed at an angle, with a shadow, instead of a PDF | 5/5 | 39/39 | – |
| letter photographed sideways | The settlement letter photographed in landscape, so the page is rotated 90 degrees | 5/5 | 39/39 | – |

## What the first run exposed

Sideways photos failed in all five cases: the OCR read the rotated page, but there was no bill table to find. Phones
record the rotation in the photo's metadata, and WhatsApp removes it. Haq now uses the metadata when it is there.
Bills and letters are portrait pages, so when a landscape photo fails to add up, Haq turns it each way and reads it
again. Upright photos never pay for this. All five sideways cases are now exact, and so are photographed letters taken sideways.

## Where reading breaks, and what Haq does then

Blur, downscaling and JPEG compression in four steps on two cases ([`stress.py`](stress.py)). At every level Haq is
either exact or stops and asks the family for a clearer photo. **It never gave a wrong amount.**

| Level | Blur (sigma) | Scale | JPEG quality | Kavita (₹11,495) | Farida (₹18,881) |
|---|---|---|---|---|---|
| 1 | 1.6 | 0.55 | 35 | exact | exact |
| 2 | 2.5 | 0.45 | 25 | exact | exact |
| 3 | 3.5 | 0.35 | 18 | asked for a clearer photo | asked for a clearer photo |
| 4 | 5.0 | 0.28 | 12 | asked for a clearer photo | asked for a clearer photo |

Samples: [level 2, still exact](samples/stress_L2.jpg) · [level 3, Haq asks](samples/stress_L3.jpg).

The check that makes this safe: Haq accepts a bill reading only if its rows add up to the bill's own Total. Before this
test, a reading that failed that check was still audited. At level 3 the Kavita bill's rows added up to ₹1,27,900
against a Total of ₹1,58,200, so the audit would have run on wrong numbers. Now Haq writes no letter, works out no
amount, and sends the family one message (in their language, through the same translation checks) asking for the whole
page, flat, in good light. A pharmacy bill that cannot be read does not stop the audit, because the audit takes the
pharmacy amount from the hospital bill. It becomes a question, and medicine prices are not checked.
