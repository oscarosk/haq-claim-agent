# Does Haq catch an OCR mistake, and against what?

One planted mistake at a time, on every line of the hospital bill as read from the photo, in all 25 claims (the five
demo cases and the 20 blind claims): 372 runs ([`run.py`](run.py)). Each outcome is compared with Haq's own answer on
the same claim with no mistake planted.

- **misread**: one line's amount is read wrong. The bill's own Total no longer matches its rows.
- **invented**: one line's amount is wrong *and* the Total is changed to match, as if the OCR model made its numbers
  agree. A check of the rows against the Total cannot see this, because the model wrote both numbers.

| Planted mistake | Runs | Same answer as with no mistake | Changed line held back as a question to the insurer | Claimed more |
|---|---|---|---|---|
| misread | 186 | 186 | 0 | **0** |
| invented | 186 | 149 | 37 | **0** |

**What caught each one.** A *misread* breaks the bill's arithmetic, so Haq has the photo read again by a second
model (LightOnOCR-3-4B); that reading adds up, and the claim comes out as before. An *invented* number passes the
arithmetic. What catches it is the independent check: every bill line must equal the amount the insurer itself printed
as "Claimed" in its settlement letter, a different document read by a different model (docling). The changed line no
longer matches, so Haq does not claim it. It asks the insurer about it instead, and claims only what it can confirm.

## What this test found in Haq, now fixed

1. **The second model could never rescue a photo.** LightOnOCR returns the bill as an HTML table with the Total in
   `<strong>` tags on separate lines, and the check for the bill's Total did not read that. Every misread ended in
   "send a clearer photo". Fixed, with a test.
2. **Even when the re-read added up, Haq still refused the bill.** The check kept the first model's failure. Fixed.
3. **One invented number paired with the wrong letter row.** In case 5 the letter merges two heads into one row,
   "Pharmacy and consumables ₹15,000". A consumables line misread as ₹15,000 matched that row by amount and was
   claimed. Now a letter row that names two heads never pairs with a single bill line. Before the fix: 1 run of 372
   claimed more; after: 0.

## Blank field

Superlinked's insurance guide warns that some OCR models fill a blank field with a value they worked out. We blanked
the amount of "Laboratory and radiology" on case 1's bill, kept the Total, and read the photo with both models. Neither
invented a number: both left the line without an amount. Haq then sees that two different readings agree but do not
add up to the Total, so the photo is not the problem: it tells the family, in Hindi, that the line 'Laboratory and
radiology' has no amount, asks them to get a corrected bill from the hospital, and works out no amount.
