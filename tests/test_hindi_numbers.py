"""Amounts as Whisper actually wrote them in our voice notes (see data/README.md)."""

import pytest

from haq.hindi_numbers import parse_amounts

CASES = [
    # (transcript fragment, expected (value, low, high, is_range))
    ("एक लाग बारा हजार", (112000, 112000, 112000, False)),      # Whisper's spelling of एक लाख बारह हज़ार
    ("एक लाग अठावन हजार", (158000, 158000, 158000, False)),
    ("एक लाख अट्ठावन हज़ार।", (158000, 158000, 158000, False)),  # correct spelling, with danda
    ("छे हजार रुपे रोस का", (6000, 6000, 6000, False)),
    ("चौबी सौ रुपे", (2400, 2400, 2400, False)),                  # चौबीस सौ, final स dropped
    ("दो लाग का", (200000, 200000, 200000, False)),
    ("ek lakh barah hazaar", (112000, 112000, 112000, False)),
    ("₹1,12,000", (112000, 112000, 112000, False)),
    ("Rs 1,58,000 total", (158000, 158000, 158000, False)),
    ("आठ-नौ हज़ार", (None, 8000, 9000, True)),                    # a range is not a number
    ("8-9000 का", (None, 8000, 9000, True)),
    ("2,00,00,00 का", (None, None, None, False)),                  # garbled grouping: unreadable, never guessed
]


@pytest.mark.parametrize("text,expected", CASES)
def test_first_amount(text, expected):
    a = parse_amounts(text)[0]
    assert (a.value, a.low, a.high, a.is_range) == expected


def test_no_amount():
    assert parse_amounts("ये क्या चीज है और कहां से मिलेगी?") == []
