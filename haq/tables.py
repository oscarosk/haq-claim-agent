"""Turn the Markdown that OCR and docling return into rows and rupee amounts, in plain Python.

LightOnOCR writes HTML <table>s; docling writes pipe tables. Both become lists of rows
(lists of cell strings). Amounts are read from digits only; a cell we cannot read is None.
"""

from __future__ import annotations

import html
import re

_ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
_CELL = re.compile(r"<t[hd][^>]*>(.*?)</t[hd]>", re.S | re.I)
_TAGS = re.compile(r"<[^>]+>")
_AMOUNT = re.compile(r"(?<![\d.])(\d{1,3}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?(?![\d,])")


def _clean(cell: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAGS.sub(" ", cell))).strip().strip("*").strip()


def html_tables(md: str) -> list[list[list[str]]]:
    out = []
    for t in re.findall(r"<table.*?</table>", md, re.S | re.I):
        rows = [[_clean(c) for c in _CELL.findall(r)] for r in _ROW.findall(t)]
        out.append([r for r in rows if any(r)])
    return out


def pipe_tables(md: str) -> list[list[list[str]]]:
    out, cur = [], []
    for line in md.splitlines() + [""]:
        s = line.strip()
        # "| a | b |" and also "a | b" (GLM-OCR writes tables without the outer pipes)
        if (s.startswith("|") and s.endswith("|")) or (s.count("|") >= 2 and (cur or "|" in s)):
            cells = [c.strip() for c in (s[1:] if s.startswith("|") else s).rstrip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            cur.append([_clean(c) for c in cells])
        elif cur:
            out.append(cur)
            cur = []
    return out


def tables(md: str) -> list[list[list[str]]]:
    return html_tables(md) + pipe_tables(md)


def amount(cell: str) -> float | None:
    """Rupees in a cell like "1,58,000", "Rs 6,000/-" or "185.00"; None if absent or ambiguous."""
    found = _AMOUNT.findall(cell.replace("₹", " "))
    if len(found) != 1:
        return None
    whole, frac = found[0]
    return float(whole.replace(",", "") + ("." + frac if frac else ""))


def find_header(rows: list[list[str]], *names: str) -> tuple[int, dict[str, int]] | None:
    """Index of the header row and the column of each requested name (case-insensitive prefix)."""
    for i, row in enumerate(rows):
        low = [c.lower() for c in row]
        cols = {}
        for n in names:
            j = next((k for k, c in enumerate(low) if c.startswith(n.lower())), None)
            if j is not None:
                cols[n] = j
        if len(cols) == len(names):
            return i, cols
    return None


def find_columns(rows: list[list[str]], spec: dict[str, tuple[str, ...]], required: tuple[str, ...]) -> tuple[int, dict[str, int]] | None:
    """Like find_header, for the many ways real bills and TPA letters name their columns.

    `spec` maps a field to its names, most specific first ("net amount" before "amount"); a name matches a
    header cell that contains it as a word. Each column is used for one field only, and fields are filled in
    the order given, so "Amount Claimed" goes to `claimed` before `amount` can take it.
    """
    for i, row in enumerate(rows[:12]):
        low = [re.sub(r"\s+", " ", c.lower()).strip() for c in row]
        cols: dict[str, int] = {}
        for field, names in spec.items():
            for n in names:
                j = next((k for k, c in enumerate(low) if k not in cols.values() and re.search(rf"(?<![a-z]){re.escape(n)}", c)), None)
                if j is not None:
                    cols[field] = j
                    break
        if all(f in cols for f in required):
            return i, cols
    return None
