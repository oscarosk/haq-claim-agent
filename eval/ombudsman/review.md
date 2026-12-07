# Hand check of 12 labels (random.seed(7))

Each row: award id, label, and the Ombudsman's own outcome sentence (shortened). Checked by reading the sentence.

| Award | Label | Outcome sentence (shortened) | OK? |
|---|---|---|---|
| 11a83a7434 | full, ₹7,400 | partial settlement set aside, directed to pay balance Rs. 7400 | yes |
| 9e0bb9198b | partial, ₹15,500 | directs the Respondent to pay Rs.15,500 | yes (full vs partial needs the claim amount) |
| 9bd3cc3558 | partial, ₹900 | directed to make the payment of RS 900 | yes |
| 32b085fdd8 | upheld | The complaint was dismissed. | yes |
| 644ecb0e2b | partial, ₹3,000 | concurred with insurer, ex gratia Rs.3000 awarded | yes |
| d783a3514b | partial, ₹7,700 | directed to pay Rs. 7,700 in addition to amount already paid | yes |
| 2b707b6738 | full, ₹15,000 | directed to settle the balance claim amount | yes |
| c04ed7873f | partial, ₹25,000 | directed to pay Rs.25,000 as an ex gratia | yes |
| 7bec926da5 | partial, ₹51,879 | complaint admitted to the claim amount of Rs.51,879 | yes |
| bd671158ed | partial | the complaint succeeds partially | yes |
| 2a788feac6 | partial | the complaint is allowed in part | yes |
| 5c0cdb0076 | full | claim was ALLOWED | yes |

12/12 consistent with the outcome sentence. The full-vs-partial boundary is the noisiest part of the labels
(it depends on what was claimed), which is one reason the binary metric is the headline.
