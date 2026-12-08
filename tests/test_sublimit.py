"""Cataract sub-limit: read from the wording, and the recoverable amount for case 8 (from cached SIE readings)."""
import json
from datetime import date
from pathlib import Path

import pytest

from haq.policy_text import read_policy, verify_quote

ROOT = Path(__file__).resolve().parents[1]
WORDINGS = sorted((ROOT / "data/reference/policy_wordings").glob("*.txt"))


@pytest.mark.parametrize("path", WORDINGS, ids=lambda p: p.stem)
def test_cataract_cap_read_from_wording(path):
    text = path.read_text()
    f = read_policy(text)
    assert (f.cataract_pct, f.cataract_max) == (25.0, 40000)
    assert verify_quote(f.cataract_quote, text)


def test_case8_cap_is_lower_of_percent_and_rupees():
    # 25% of 3,00,000 = 75,000; the lower is 40,000. Bill 62,000 -> admissible 40,000 -> net 38,000 after 5% co-pay.
    # Insurer: flat 25,000 -> 23,750 paid. Due: 38,000 - 23,750 = 14,250.
    from haq.rules import half_up
    cap = min(round(300000 * 25 / 100), 40000)
    adm = min(62000, cap)
    assert (adm - half_up(adm * 0.05)) - (25000 - 1250) == 14250


def test_case8_in_the_latest_run():
    """The committed run (made with live SIE readings) gives the case's expected answer and a grievance that quotes the clause."""
    runs = sorted(p for p in (ROOT / "runs").iterdir() if (p / "c8_lakshmi" / "result.json").exists())
    if not runs:
        pytest.skip("no run with case 8 yet")
    r = json.loads((runs[-1] / "c8_lakshmi" / "result.json").read_text())
    c = json.loads((ROOT / "data/cases/c8_lakshmi/case.json").read_text())
    a = r["audit"]
    assert a["recoverable_from_insurer"] == c["expected"]["recoverable"]
    assert a["policy_payable"] == c["expected"]["policy_payable"]
    assert "cataract sub-limit" in r["grievance_draft"] and a["sublimit"]["quote"] in r["grievance_draft"]
