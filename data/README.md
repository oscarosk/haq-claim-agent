# Data sources

Everything here is public or synthetic.

| Source | What we use it for | How to get it |
|---|---|---|
| Council for Insurance Ombudsmen, mediclaim award compilations (`cioins.co.in/GIC/...`) | Ground truth: real short-settlement disputes, the policy clause applied, the Ombudsman's verdict and amount | `python scripts/fetch_ombudsman_awards.py` (raw PDFs are not committed; they are large and fetched from the official site) |
| IRDAI list of non-medical (non-payable) items | Labels for bill line items | added in `data/reference/` |
| NPPA ceiling prices of scheduled formulations (DPCO 2013) | Legal price limits for medicines on hospital bills | added in `data/reference/` |
| Arogya Sanjeevani standard policy wording | Reference policy for current-day cases | added in `data/reference/` |

Demo bills, discharge summaries and voice notes are synthetic and labelled as such. No real patient data is used.

Award compilations are older (mostly 2012–2018). For those cases Haq applies the policy clause quoted in the award itself, not today's wording.
