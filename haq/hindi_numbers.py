"""Turn spoken Hindi/Hinglish amounts into integers, deterministically.

Speech models write Hindi amounts as words, and often misspell them
("एक लाग बारा हजार" for एक लाख बारह हज़ार). Money must never depend on a model's
spelling, so this module parses amounts in code and reports what it could not read.

parse_amounts(text) -> list of Amount(value, span, source_text)
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# 0–99 in Hindi, with the misspellings and romanised forms we have seen from Whisper.
_UNITS: dict[int, list[str]] = {
    0: ["शून्य", "zero", "shunya"],
    1: ["एक", "ek"],
    2: ["दो", "do"],
    3: ["तीन", "teen"],
    4: ["चार", "char", "chaar"],
    5: ["पाँच", "पांच", "पाच", "paanch", "panch"],
    6: ["छह", "छः", "छे", "छै", "chhah", "chhe", "che"],
    7: ["सात", "saat"],
    8: ["आठ", "aath"],
    9: ["नौ", "nau"],
    10: ["दस", "das"],
    11: ["ग्यारह", "ग्यारा", "gyarah", "gyara"],
    12: ["बारह", "बारा", "barah", "bara"],
    13: ["तेरह", "तेरा", "terah", "tera"],
    14: ["चौदह", "चौदा", "chaudah", "chauda"],
    15: ["पंद्रह", "पन्द्रह", "पंद्रा", "pandrah", "pandra"],
    16: ["सोलह", "सोला", "solah", "sola"],
    17: ["सत्रह", "सत्रा", "satrah", "satra"],
    18: ["अठारह", "अठारा", "atharah", "athara"],
    19: ["उन्नीस", "unnis", "unnees"],
    20: ["बीस", "bees", "bis"],
    21: ["इक्कीस", "ikkis"],
    22: ["बाईस", "bais"],
    23: ["तेईस", "teis"],
    24: ["चौबीस", "चौबी", "chaubis", "chaubees"],
    25: ["पच्चीस", "pachchis", "pachis"],
    26: ["छब्बीस", "chhabbis"],
    27: ["सत्ताईस", "sattais"],
    28: ["अट्ठाईस", "अठाईस", "atthais"],
    29: ["उनतीस", "untis"],
    30: ["तीस", "tees", "tis"],
    31: ["इकतीस", "iktis"],
    32: ["बत्तीस", "battis"],
    33: ["तैंतीस", "taintis"],
    34: ["चौंतीस", "chauntis"],
    35: ["पैंतीस", "paintis"],
    36: ["छत्तीस", "chhattis"],
    37: ["सैंतीस", "saintis"],
    38: ["अड़तीस", "अड़तिस", "adtis"],
    39: ["उनतालीस", "untalis"],
    40: ["चालीस", "chalis"],
    41: ["इकतालीस", "iktalis"],
    42: ["बयालीस", "bayalis"],
    43: ["तैंतालीस", "taintalis"],
    44: ["चवालीस", "chavalis"],
    45: ["पैंतालीस", "paintalis"],
    46: ["छियालीस", "chhiyalis"],
    47: ["सैंतालीस", "saintalis"],
    48: ["अड़तालीस", "adtalis"],
    49: ["उनचास", "unchas"],
    50: ["पचास", "pachas"],
    51: ["इक्यावन", "ikyavan"],
    52: ["बावन", "bavan"],
    53: ["तिरेपन", "tirepan"],
    54: ["चौवन", "chauvan"],
    55: ["पचपन", "pachpan"],
    56: ["छप्पन", "chhappan"],
    57: ["सत्तावन", "sattavan"],
    58: ["अट्ठावन", "अठावन", "atthavan", "athavan"],
    59: ["उनसठ", "unsath"],
    60: ["साठ", "saath"],
    61: ["इकसठ", "iksath"],
    62: ["बासठ", "basath"],
    63: ["तिरसठ", "tirsath"],
    64: ["चौंसठ", "chaunsath"],
    65: ["पैंसठ", "painsath"],
    66: ["छियासठ", "chhiyasath"],
    67: ["सड़सठ", "sadsath"],
    68: ["अड़सठ", "adsath"],
    69: ["उनहत्तर", "unhattar"],
    70: ["सत्तर", "sattar"],
    71: ["इकहत्तर", "ikhattar"],
    72: ["बहत्तर", "bahattar"],
    73: ["तिहत्तर", "tihattar"],
    74: ["चौहत्तर", "chauhattar"],
    75: ["पचहत्तर", "pachhattar"],
    76: ["छिहत्तर", "chhihattar"],
    77: ["सतहत्तर", "sathattar"],
    78: ["अठहत्तर", "athhattar"],
    79: ["उन्यासी", "unyasi"],
    80: ["अस्सी", "assi"],
    81: ["इक्यासी", "ikyasi"],
    82: ["बयासी", "bayasi"],
    83: ["तिरासी", "tirasi"],
    84: ["चौरासी", "chaurasi"],
    85: ["पचासी", "pachasi"],
    86: ["छियासी", "chhiyasi"],
    87: ["सत्तासी", "sattasi"],
    88: ["अट्ठासी", "atthasi"],
    89: ["नवासी", "navasi"],
    90: ["नब्बे", "nabbe"],
    91: ["इक्यानवे", "ikyanve"],
    92: ["बानवे", "banve"],
    93: ["तिरानवे", "tiranve"],
    94: ["चौरानवे", "chauranve"],
    95: ["पचानवे", "pachanve"],
    96: ["छियानवे", "chhiyanve"],
    97: ["सत्तानवे", "sattanve"],
    98: ["अट्ठानवे", "atthanve"],
    99: ["निन्यानवे", "ninyanve"],
}

# Multipliers, with Whisper's misspellings ("लाग" for लाख).
_SCALES: dict[int, list[str]] = {
    100: ["सौ", "so", "sau"],
    1000: ["हज़ार", "हजार", "hazaar", "hazar", "hajar", "thousand"],
    100000: ["लाख", "लाग", "लाक", "lakh", "lac", "lakhs", "lacs", "laakh"],
    10000000: ["करोड़", "करोड", "crore", "karod", "crores"],
}

_WORD_TO_VALUE: dict[str, int] = {}
for _v, _words in _UNITS.items():
    for _w in _words:
        _WORD_TO_VALUE[_w] = _v
_WORD_TO_SCALE: dict[str, int] = {}
for _v, _words in _SCALES.items():
    for _w in _words:
        _WORD_TO_SCALE[_w] = _v

# "आठ-नौ हज़ार" (eight-nine thousand) is a range, not a number.
_RANGE_SEP = re.compile(r"^[-–—/]$|^या$|^ya$|^se$|^से$")
_DIGITS = re.compile(r"^\d[\d,]*(?:\.\d+)?$")
_TOKEN = re.compile("\\d[\\d,]*(?:\\.\\d+)?|[\u0900-\u0963\u0966-\u097F\u200c\u200d]+|[A-Za-z]+|[-\u2013\u2014/]")


@dataclass(frozen=True)
class Amount:
    value: int | None          # None when the amount is a range or unreadable
    low: int | None            # for ranges ("आठ-नौ हज़ार" -> 8000..9000)
    high: int | None
    text: str                  # the words it came from
    is_range: bool = False


def _norm(token: str) -> str:
    token = unicodedata.normalize("NFC", token.lower())
    # Nukta and chandrabindu variants that Whisper mixes freely.
    return token.replace("़", "").replace("ँ", "ं")


_NORM_UNITS = {_norm(k): v for k, v in _WORD_TO_VALUE.items()}
_NORM_SCALES = {_norm(k): v for k, v in _WORD_TO_SCALE.items()}


# Valid digit groupings: Indian (1,12,000 / 12,34,567) or Western (112,000).
_INDIAN = re.compile(r"^\d{1,2}(?:,\d{2})*,\d{3}$")
_WESTERN = re.compile(r"^\d{1,3}(?:,\d{3})+$")


class BadGrouping(ValueError):
    """Digits with commas in neither Indian nor Western grouping, e.g. Whisper's "2,00,00,00"."""


def _digits(token: str) -> int | None:
    if not _DIGITS.match(token):
        return None
    whole = token.split(".")[0]
    if "," in whole and not (_INDIAN.match(whole) or _WESTERN.match(whole)):
        raise BadGrouping(token)
    try:
        return int(float(token.replace(",", "")))
    except ValueError:
        return None


def _combine(parts: list[tuple[str, int]]) -> int | None:
    """Indian place value: (unit|digits) followed by scales, largest first."""
    total, current = 0, 0
    seen_any = False
    for kind, value in parts:
        if kind == "num":
            current += value
            seen_any = True
        else:  # scale
            if current == 0:
                current = 1
            if value == 100:
                current *= 100
            else:
                total += current * value
                current = 0
            seen_any = True
    return total + current if seen_any else None


def parse_amounts(text: str) -> list[Amount]:
    """Find every money-like amount in a transcript. Ranges are kept as ranges."""
    tokens = _TOKEN.findall(text)
    out: list[Amount] = []
    i = 0
    while i < len(tokens):
        parts: list[tuple[str, int]] = []
        start = i
        range_low: list[tuple[str, int]] | None = None
        while i < len(tokens):
            tok = tokens[i]
            n = _norm(tok)
            try:
                d = _digits(tok)
            except BadGrouping:
                if parts:
                    break
                out.append(Amount(None, None, None, tok))
                i += 1
                break
            if d is not None:
                parts.append(("num", d))
            elif n in _NORM_UNITS:
                parts.append(("num", _NORM_UNITS[n]))
            elif n in _NORM_SCALES and parts:
                parts.append(("scale", _NORM_SCALES[n]))
            elif _RANGE_SEP.match(n) and parts and range_low is None and i + 1 < len(tokens):
                nxt = _norm(tokens[i + 1])
                if nxt in _NORM_UNITS or _digits(tokens[i + 1]) is not None:
                    range_low = parts
                    parts = []
                else:
                    break
            else:
                break
            i += 1
        if parts:
            words = " ".join(tokens[start:i])
            if range_low is not None:
                # The scale after the second number applies to both: "आठ-नौ हज़ार".
                trailing = [p for p in parts if p[0] == "scale"]
                low = _combine(range_low + trailing)
                high = _combine(parts)
                # "8-9000" means 8,000 to 9,000: give the low end the high end's magnitude.
                if low is not None and high is not None and not trailing and 0 < low < high:
                    while low * 10 <= high:
                        low *= 10
                out.append(Amount(None, low, high, words, is_range=True))
            else:
                value = _combine(parts)
                # A lone small unit ("तीन दिन", "दो") is a count, not money; callers decide by context.
                out.append(Amount(value, value, value, words))
        else:
            i += 1
    return out


def largest_amount(text: str) -> int | None:
    values = [a.value for a in parse_amounts(text) if a.value is not None]
    return max(values) if values else None
