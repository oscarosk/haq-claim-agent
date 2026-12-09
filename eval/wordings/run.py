"""Same bills, two real policy wordings: the rules come from the wording, so the answer changes with it.

SBI General's Arogya Sanjeevani (SBIHLIP20180V011920, 2020) exempts only "cost of medicines" from the proportionate
deduction; Go Digit's (GODHLIP24179V022324) also exempts consumables, implants and diagnostics. Expected values
are worked by hand below. Writes eval/wordings/RESULTS.md.
"""
import os
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv  # noqa: E402
load_dotenv(ROOT / ".env")
from haq.pipeline import run_case  # noqa: E402

W = {"Go Digit GODHLIP24179V022324": ROOT / "data/reference/policy_wordings/digit_arogya_sanjeevani_GODHLIP24179V022324.txt",
     "SBI General SBIHLIP20180V011920": ROOT / "data/reference/policy_wordings/sbi_arogya_sanjeevani_SBIHLIP20180V011920.txt"}
# Hand-worked under SBI: only the pharmacy line is exempt, so only its cut is wrong.
#  c1: pharmacy 18,300 - 12,200 = 6,100 x 0.95 = 5,795     c4: pharmacy 16,000 - 10,000 = 6,000 x 0.95 = 5,700
#  c2: room within the limit, every cut wrong whatever the exemptions: 9,183 (same as Digit)
#  c8: the cataract clause is the same in both wordings: 40,000 cap -> 14,250
#  c3: insurer right: 0                                     c5: lab cut is now correct; pharmacy merged -> asked: 0 + 1 question
EXPECTED = {"Go Digit GODHLIP24179V022324": {"c1_kavita": 11495, "c2_meena": 9183, "c3_suresh": 0, "c4_farida": 18881, "c5_rohan": 2216, "c8_lakshmi": 14250},
            "SBI General SBIHLIP20180V011920": {"c1_kavita": 5795, "c2_meena": 9183, "c3_suresh": 0, "c4_farida": 5700, "c5_rohan": 0, "c8_lakshmi": 14250}}
rows = []
for name, path in W.items():
    for cid, want in EXPECTED[name].items():
        c = json.loads((ROOT / "data/cases" / cid / "case.json").read_text())
        r = run_case(ROOT / "data/cases" / cid, path, date(2026, 12, 7), family_lang=c["family"]["language"])
        got = r["audit"]["recoverable_from_insurer"]
        rows.append((name, cid, ", ".join(r["policy"]["proportionate_excluded"]), want, got, len(r["audit"]["questions"])))
        print(name, cid, want, got)
out = ["# Same bills, two real policy wordings", "",
       "Haq reads the proportionate-deduction exceptions from each wording (quotes verified word for word), so the same",
       "settlement can be right under one insurer's wording and wrong under another's.", "",
       "| Wording | Case | Exempt from the room-rent cut (read from the wording) | Hand-worked | Haq | Questions |", "|---|---|---|---|---|---|"]
out += [f"| {n} | {c} | {e} | ₹{w:,} | ₹{g:,} {'✓' if w == g else '✗'} | {q} |" for n, c, e, w, g, q in rows]
ok = sum(w == g for _, _, _, w, g, _ in rows)
out += ["", f"**{ok}/{len(rows)} match.** Under SBI's 2020 wording only medicines are exempt, so the lab, consumables and implant cuts in "
        "c1, c4 and c5 become correct and Haq stops claiming them."]
if os.environ.get("HAQ_EVAL_DRY"):   # CI: check the headline number, write nothing
    print(f"EVAL {ok}/{len(rows)}")
    raise SystemExit(0)
(Path(__file__).parent / "RESULTS.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
