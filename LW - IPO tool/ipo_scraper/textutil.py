"""Text helpers: HTML -> text conversion, number and date parsing, trading calendar."""
from __future__ import annotations

import re
import warnings
from dataclasses import dataclass
from datetime import date, timedelta

from bs4 import BeautifulSoup

try:  # bs4 >= 4.11
    from bs4 import XMLParsedAsHTMLWarning

    warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
except ImportError:  # pragma: no cover
    pass

# --------------------------------------------------------------------- dates
MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
MONTH_RE = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|"
    r"Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
)
FULL_DATE_RE = MONTH_RE + r"\s+\d{1,2}\s*,?\s*\d{4}"
MONTH_YEAR_RE = MONTH_RE + r",?\s+\d{4}"

# numbers like 1,234,567 or 1234567 (no trailing comma)
NUM_RE = r"\d{1,3}(?:,\d{3})+|\d+"


def parse_full_date(s: str) -> date | None:
    m = re.match(r"\s*([A-Za-z]+)\.?\s+(\d{1,2})\s*,?\s*(\d{4})", s)
    if not m:
        return None
    month = MONTHS.get(m.group(1)[:3].lower())
    if not month:
        return None
    try:
        return date(int(m.group(3)), month, int(m.group(2)))
    except ValueError:
        return None


def parse_month_year(s: str) -> date | None:
    """'December 2011' -> last day of that month."""
    m = re.match(r"\s*([A-Za-z]+)\.?,?\s+(\d{4})", s)
    if not m:
        return None
    month = MONTHS.get(m.group(1)[:3].lower())
    if not month:
        return None
    year = int(m.group(2))
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    return nxt - timedelta(days=1)


def parse_int(s: str | None) -> int | None:
    if s is None:
        return None
    digits = s.replace(",", "").strip()
    return int(digits) if digits.isdigit() else None


WORD_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20,
    "one-half": 0.5, "one-third": 1 / 3, "one-fourth": 0.25, "one-quarter": 0.25,
    "one-fifth": 0.2, "one-tenth": 0.1,
}


def parse_number_word(s: str) -> float | None:
    s = s.lower().strip()
    if s in WORD_NUMBERS:
        return float(WORD_NUMBERS[s])
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return None


# ---------------------------------------------------------------- html/text
_BLOCK_TAGS = [
    "p", "div", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6",
    "table", "center", "pre", "page", "title",
]

_CHAR_MAP = {
    "\xa0": " ", "​": "", "’": "'", "‘": "'", "“": '"',
    "”": '"', "—": "-", "–": "-", "‑": "-", "‐": "-",
    "−": "-", "­": "",
}
_CHAR_TABLE = str.maketrans(_CHAR_MAP)


def normalize_text(text: str) -> str:
    text = text.translate(_CHAR_TABLE)
    lines = (re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in text.split("\n"))
    return "\n".join(ln for ln in lines if ln and ln != "|")


def html_to_text(raw: str) -> str:
    """Convert an EDGAR HTML (or SGML/plain text) document to line-based text.

    Each block element becomes a line; table cells are separated by `` | `` so
    a table row ends up on a single line.
    """
    if not re.search(r"<(html|body|p|div|table|font|br)\b", raw[:200000], re.I):
        return normalize_text(raw)
    soup = BeautifulSoup(raw, "lxml")
    for tag in soup(["script", "style"]):
        tag.decompose()
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for cell in soup.find_all(["td", "th"]):
        cell.append(" | ")
    for blk in soup.find_all(_BLOCK_TAGS):
        blk.append("\n")
    return normalize_text(soup.get_text())


def flatten(text: str) -> str:
    """Single-line version of the text (cell separators removed)."""
    return re.sub(r"\s+", " ", text.replace("|", " ")).strip()


@dataclass
class Document:
    url: str
    text: str  # line based
    flat: str  # single line

    @classmethod
    def from_raw(cls, url: str, raw: str) -> "Document":
        text = html_to_text(raw)
        return cls(url=url, text=text, flat=flatten(text))


# ------------------------------------------------------- NYSE trading days
def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    d = date(year, month, 1)
    d += timedelta(days=(weekday - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def _last_weekday(year: int, month: int, weekday: int) -> date:
    d = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def _easter(year: int) -> date:
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month = (h + l_ - 7 * m + 114) // 31
    day = (h + l_ - 7 * m + 114) % 31 + 1
    return date(year, month, day)


def _observed(d: date) -> date:
    if d.weekday() == 5:
        return d - timedelta(days=1)
    if d.weekday() == 6:
        return d + timedelta(days=1)
    return d


# Unscheduled full-day NYSE closures since EDGAR started.
_SPECIAL_CLOSURES = {
    date(2001, 9, 11), date(2001, 9, 12), date(2001, 9, 13), date(2001, 9, 14),
    date(2004, 6, 11), date(2007, 1, 2), date(2012, 10, 29), date(2012, 10, 30),
    date(2018, 12, 5), date(2025, 1, 9),
}


def nyse_holidays(year: int) -> set[date]:
    hol = {
        _observed(date(year, 7, 4)),
        _observed(date(year, 12, 25)),
        _nth_weekday(year, 2, 0, 3),  # Presidents' Day
        _easter(year) - timedelta(days=2),  # Good Friday
        _last_weekday(year, 5, 0),  # Memorial Day
        _nth_weekday(year, 9, 0, 1),  # Labor Day
        _nth_weekday(year, 11, 3, 4),  # Thanksgiving
    }
    ny = date(year, 1, 1)
    if ny.weekday() != 5:  # NYSE does not observe a Saturday New Year on Friday
        hol.add(_observed(ny))
    if year >= 1998:
        hol.add(_nth_weekday(year, 1, 0, 3))  # MLK Day
    if year >= 2022:
        hol.add(_observed(date(year, 6, 19)))  # Juneteenth
    return hol | {d for d in _SPECIAL_CLOSURES if d.year == year}


def is_trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in nyse_holidays(d.year)


def next_trading_day(d: date) -> date:
    nxt = d + timedelta(days=1)
    while not is_trading_day(nxt):
        nxt += timedelta(days=1)
    return nxt
