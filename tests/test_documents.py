from datetime import date
from pathlib import Path

from haq import documents as D

WORDINGS = Path(__file__).resolve().parents[1] / "data/reference/policy_wordings"
DIGIT = (WORDINGS / "digit_arogya_sanjeevani_GODHLIP24179V022324.txt").read_text()
SBI = next(WORDINGS.glob("sbi*.txt")).read_text()
KINDS = ["claim_form", "id_proof", "admission_advice", "hospital_bill", "payment_receipt", "discharge_summary",
         "investigation_reports", "ot_notes", "implant_invoice", "mlr_fir", "bank_details", "kyc", "legal_heir", "other"]


def test_both_wordings_give_the_fourteen_documents():
    assert [k for k, _ in D.wording_list(DIGIT)] == KINDS
    assert [k for k, _ in D.wording_list(SBI)] == KINDS


def test_time_limit_comes_from_the_wording():
    assert D.time_limit(DIGIT)[0] == 15
    assert D.time_limit(SBI)[0] == 30
    assert "condoned on merit" in D.time_limit(DIGIT)[1]


def test_which_documents_apply_is_decided_by_code():
    f = D._facts({"bill": "1 Operation theatre charges 30,000\n2 Implant - knee prosthesis 82,500\n3 Laboratory 6,500\nTotal 1,97,600",
                  "summary": "| Date of discharge | 30/11/2026 |\nProcedure: Total knee replacement"})
    assert f["discharged"] == date(2026, 11, 30) and f["billed"] == 197600
    assert f["surgical"] and f["implant"] and f["diagnostics"] and not f["accident"] and not f["death"]


def test_query_letter_items():
    text = "We require the following:\n1. Indoor case papers\n2. First consultation prescription\n(3) Implant invoice\nPolicy No: X"
    assert D.requests(text) == ["Indoor case papers", "First consultation prescription", "Implant invoice"]
