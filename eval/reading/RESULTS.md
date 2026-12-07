# Reading accuracy, field by field

From run `20261207-112342`. Bill and pharmacy photos read by `lightonai/LightOnOCR-3-4B`, settlement letters by `docling`, then parsed in Python.

**201/201 fields read correctly.**

| Case | Fields right |
|---|---|
| c1_kavita | 50/50 |
| c2_meena | 40/40 |
| c3_suresh | 37/37 |
| c4_farida | 40/40 |
| c5_rohan | 34/34 |

Misses: none.

These are synthetic documents rendered and degraded (tilt, blur, JPEG) by `scripts/make_demo_docs.py`: cleaner than many real phone photos. Real-bill accuracy is not measured yet.
