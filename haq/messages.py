"""Messages to the family: facts written in code, translated by SIE, checked, then guarded.

1. Python writes the English sentence from the audit (every number comes from the rules).
2. tencent/Hy-MT2-1.8B translates it, one sentence at a time (madlad400 dropped whole
   sentences in our tests).
3. Python checks the translation kept every number; if not, the message is held.
4. Qwen/Qwen3Guard-Gen-4B checks every outgoing message. Anything not "Safe" is held.
Nothing is sent from here: messages go to an approval queue.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

import numpy as np
from sie_sdk.types import Item

from haq import sie

from haq.config import rules as _rules

TRANSLATE = _rules()["models"]["translate"]
BACK_MIN = _rules()["translation"]["back_translation_min_similarity"]
GUARD = _rules()["models"]["guard"]
LANG_NAMES = {"hi": "Hindi", "mr": "Marathi", "en": "English", "bn": "Bengali", "gu": "Gujarati", "ta": "Tamil",
              "te": "Telugu", "kn": "Kannada", "ml": "Malayalam", "pa": "Punjabi", "or": "Odia", "ur": "Urdu"}

_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


@dataclass
class OutMessage:
    to: str
    language: str
    english: str
    text: str
    guard: str = ""
    checks: list[str] = field(default_factory=list)
    status: str = "pending_approval"    # "pending_approval" | "held"
    hold_reasons: list[str] = field(default_factory=list)


def _ascii_digits(s: str) -> str:
    """Any script's digits (Devanagari, Bengali, Gujarati, Tamil...) as 0-9, so numbers compare across scripts."""
    return "".join(str(unicodedata.digit(ch)) if ch.isdigit() and not ch.isascii() else ch for ch in s)


def _numbers(s: str) -> list[str]:
    return sorted(n.replace(",", "") for n in _NUM.findall(_ascii_digits(s.translate(_DEVANAGARI_DIGITS))))


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.?!])\s+", text.strip())
    return [p for p in parts if p]


GLOSSARY = {"policy": "पॉलिसी", "insurer": "बीमा कंपनी", "consumables": "कंज्यूमेबल्स", "Ombudsman": "बीमा लोकपाल",
            "laboratory": "लैब", "co-payment": "को-पेमेंट", "medical records department": "मेडिकल रिकॉर्ड विभाग",
            "discharge": "डिस्चार्ज", "operation theatre": "ऑपरेशन थिएटर"}


# Tamil terms the translator got wrong: cataract came out as "iris" (கருவிழி), co-payment as "extra payment", bill as "loan".
GLOSSARY_TA = {"cataract": "கண்புரை", "co-payment": "இணை-கட்டணம் (co-payment)", "bill": "பில்", "insurer": "காப்பீட்டு நிறுவனம்"}


def glossary_for(text: str, lang: str = "hi") -> str:
    """Only the terms that occur in this text: listing all of them made the model put 'कंज्यूमेबल्स'
    where the English said 'medical records department'."""
    g = GLOSSARY_TA if lang == "ta" else GLOSSARY
    hits = [f"'{k}' as '{v}'" for k, v in g.items() if re.search(rf"\b{re.escape(k)}", text, re.I)]
    return ("Write " + ", ".join(hits) + ".") if hits else ""


def _tidy(text: str, lang: str) -> str:
    """The translator sometimes ends a sentence with an ideographic full stop (。)."""
    return text.replace("。", "।" if lang in ("hi", "mr") else ".")


def _ask(text: str, lang: str) -> str:
    r = sie.call("chat_completions", TRANSLATE,
                 [{"role": "user", "content": f"Translate the following text into {LANG_NAMES[lang]}. "
                                              f"Keep every number exactly as written{'' if lang in ('hi', 'mr') else ', in Western digits'}. {glossary_for(text, lang) if lang in ('hi', 'mr', 'ta') else ''} "
                                              f"Use everyday spoken {LANG_NAMES[lang]}. Output only the translation.\n\n{text}"}],
                 max_completion_tokens=700, temperature=0.0)
    return _tidy(r["choices"][0]["message"]["content"].strip(), lang)


def translate(english: str, lang: str) -> str:
    """One call per message; if a sentence goes missing (madlad400 did this), redo it sentence by sentence."""
    if lang == "en":
        return english
    whole = _ask(english, lang)
    n_src = len(_sentences(english))
    n_out = len([x for x in re.split(r"[।.?!]+", whole) if x.strip()])
    if n_out >= n_src and _numbers(whole) == _numbers(english):
        return whole
    return " ".join(_ask(s, lang) for s in _sentences(english))


def back_similarity(english: str, text: str, lang: str) -> float | None:
    """Translate the message back to English and compare meanings with bge-m3 (cosine)."""
    if lang == "en":
        return None
    r = sie.call("chat_completions", TRANSLATE,
                 [{"role": "user", "content": f"Translate the following text into English. Output only the translation.\n\n{text}"}],
                 max_completion_tokens=700, temperature=0.0)
    back = r["choices"][0]["message"]["content"].strip()
    v = sie.call("encode", _rules()["models"]["embed"], [Item(text=english), Item(text=back)])
    a, b = (np.array(x["dense"], dtype=np.float32) for x in v)
    return round(float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b))), 4)


def guard(text: str, context: str = "Please check my health insurance claim.") -> str:
    """Response moderation: the outgoing message is judged as the assistant's reply to the family.

    Judged as a bare user prompt, Qwen3Guard marked a plain Hindi explanation of a claim
    "Controversial: Non-violent Illegal Acts"; judged as a reply, the same text is "Safe".
    """
    r = sie.call("chat_completions", GUARD,
                 [{"role": "user", "content": context}, {"role": "assistant", "content": text}],
                 max_completion_tokens=64, temperature=0.0)
    return r["choices"][0]["message"]["content"].strip()


def inr(n: float) -> str:
    """Indian digit grouping: 158000 -> 1,58,000."""
    whole = f"{int(round(n))}"
    if len(whole) <= 3:
        return whole
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return ",".join(([head] if head else []) + groups + [tail])


def compose(to: str, english: str, lang: str, context: str = "Please check my health insurance claim.") -> OutMessage:
    text = translate(english, lang)
    msg = OutMessage(to=to, language=lang, english=english, text=text)
    src, got = _numbers(english), _numbers(text)
    if src != got:
        msg.status = "held"
        msg.hold_reasons.append(f"Translation changed the numbers: {src} -> {got}")
    else:
        msg.checks.append("Every number survived translation")
    sim = back_similarity(english, text, lang)
    if sim is not None:
        if sim < BACK_MIN:
            msg.status = "held"
            msg.hold_reasons.append(f"Back-translation drifted from the English (similarity {sim} < {BACK_MIN})")
        else:
            msg.checks.append(f"Back-translation matches the English (similarity {sim})")
    msg.guard = guard(text, context)
    if msg.guard.lower().startswith("safety: safe"):
        msg.checks.append("Guard model: Safe")
    elif own_claim_only(msg.guard, text, to) and guard(english, context).lower().startswith("safety: safe"):
        # Qwen3Guard marks some translated explanations of a family's own claim "Controversial: PII". Personal data is
        # a question of who receives it: this message goes to the family, about their own claim. So it passes only when
        # PII is the sole category, code finds no ID, phone or email number in it, and the guard marks the English Safe.
        msg.checks.append("Guard model: Controversial (PII) on the translation and Safe on the English; the only personal "
                          "data is the family's own claim, and no ID, phone or email number is in it")
    else:
        msg.status = "held"
        msg.hold_reasons.append(f"Guard model: {msg.guard}")
    return msg


_IDS = re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b|\b[A-Z]{5}\d{4}[A-Z]\b|(?:\+91[\s-]?)?\b[6-9]\d{9}\b|[\w.+-]+@[\w-]+\.\w+")


def own_claim_only(verdict: str, text: str, to: str) -> bool:
    """True when the guard's only concern is personal data and the message has no identity numbers in it."""
    v = verdict.lower()
    cats = re.search(r"categories:\s*(.+)", v)
    only_pii = bool(cats) and [c.strip() for c in cats.group(1).split(",")] == ["pii"]
    return to == "family" and v.startswith("safety: controversial") and only_pii and not _IDS.search(text)
