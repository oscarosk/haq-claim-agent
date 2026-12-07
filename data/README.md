# Data sources

Everything here is public or synthetic.

| Source | What we use it for | How to get it |
|---|---|---|
| Council for Insurance Ombudsmen, mediclaim award compilations (`cioins.co.in/GIC/...`) | Ground truth: real short-settlement disputes, the policy clause applied, the Ombudsman's verdict and amount | `python scripts/fetch_ombudsman_awards.py` (raw PDFs are not committed; they are large and fetched from the official site) |
| IRDAI list of non-medical (non-payable) items | Labels for bill line items | added in `data/reference/` |
| NPPA ceiling prices of scheduled formulations (DPCO 2013) | Legal price limits for medicines on hospital bills | added in `data/reference/` |
| Arogya Sanjeevani policy wording, Go Digit, UIN GODHLIP24179V022324 (public PDF from the insurer) | The policy every case is audited against | text in `data/reference/policy_wordings/` |

Demo bills, discharge summaries and settlement letters are synthetic (`scripts/make_cases.py`, `scripts/make_demo_docs.py`) and stamped as such. Voice notes in `data/voice/` are synthetic voices (ElevenLabs) reading scripts we wrote. No real patient data is used.

Award compilations are older (mostly 2012–2018). For those cases Haq applies the policy clause quoted in the award itself, not today's wording.
