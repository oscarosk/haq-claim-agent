"""The second reader of the discharge summary: how its spans become dates, stays and agreement rows."""
from datetime import date

from haq import fields


def test_dates_and_stay():
    m = {"date of admission": {"text": "20/11/2026", "score": 1}, "date of discharge": {"text": "21/11/2026", "score": 1}}
    assert fields.discharge_date(m) == date(2026, 11, 21)
    assert fields.stay_nights(m) == 1


def test_swapped_dates_give_no_stay():
    # Case 2's PDF layout put the admission date next to the name; the model then read the dates the wrong way round.
    m = {"date of admission": {"text": "01/11/2026"}, "date of discharge": {"text": "28/10/2026"}}
    assert fields.stay_nights(m) is None


def test_check_rows():
    assert fields.check("date of discharge", date(2026, 11, 1), date(2026, 10, 28))["agree"] is False
    assert fields.check("date of discharge", date(2026, 11, 1), None)["agree"] is None     # one reader only: unconfirmed
    assert fields.check("cataract treatment", True, True)["agree"] is True


def test_mentions():
    m = {"diagnosis": {"text": "Senile mature cataract"}, "procedure": {"text": "Phacoemulsification"}}
    assert fields.mentions(m, r"cataract|phaco") and not fields.mentions(m, r"cholecyst")
