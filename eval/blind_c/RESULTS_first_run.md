# Blind held-out set C: 10 more claims Haq's builder did not write

Written by a separate agent from the policy wording and the IRDAI list only, without access to Haq's code, demo cases
or results (`data/blind_c/README.md` has what each case tests and the hand-worked answer). Haq ran on them unchanged.

**5/10 recoverable amounts exact.**

| Case | Hand-worked | Haq | Lines with the right verdict | Questions and conditional amounts Haq raised |
|---|---|---|---|---|
| b11_meenakshi | ₹0 | ₹0 ✓ | 7/7 | – |
| b12_harpreet | ₹23,342 | ₹23,342 ✓ | 8/8 | – |
| b13_lalitha | ₹5,700 | ₹0 ✗ | 6/7 |  If no room-category billing: ₹18,050 |
| b14_rajesh | ₹45,421 | ₹45,421 ✓ | 7/7 |  If no room-category billing: ₹91,021 |
| b15_farida | ₹3,918 | ₹0 ✗ | 7/7 | – |
| b16_suresh | ₹2,380 | ₹0 ✗ | 8/11 | – |
| b17_kavya | ₹4,037 | ₹2,280 ✗ | 8/9 |  If no room-category billing: ₹15,580 |
| b18_gopal | ₹0 | ₹0 ✓ | 8/8 |  If no room-category billing: ₹9,595 |
| b19_anjali | ₹3,467 | ₹3,466 ✗ | 5/7 |  If no room-category billing: ₹20,960 |
| b20_thomas | ₹13,775 | ₹13,775 ✓ | 8/8 | – |
