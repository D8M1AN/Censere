"""Extract the employee headcount disclosed in a prospectus or annual report."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from .textutil import FULL_DATE_RE, MONTH_YEAR_RE, NUM_RE, parse_full_date, parse_int, parse_month_year

_QUAL = r"(?:a total of|approximately|about|over|more than|roughly|around|nearly|almost|some)"
_KIND = r"(?:full[- ]time(?: equivalent)?|part[- ]time|total|active|permanent|regular|salaried|global|worldwide|employees? and)"
_NOUN = r"(?:employees|team members|associates|staff members|full[- ]time employees|people|personnel|workers)"
_SUBJECT = r"(?:we|the company|our company|[A-Z][\w&.,'-]*(?:\s+[A-Z][\w&.,'-]*){0,4})"
_VERB = r"(?:had|employed|have|has|employ|had approximately|have approximately)"
_QUARTER_RE = r"(?:the\s+)?end\s+of\s+(?:the\s+)?(?:first|second|third|fourth)\s+(?:fiscal\s+)?quarter\s+of\s+(?:fiscal\s+)?\d{4}"
_DATE = rf"(?P<date>{FULL_DATE_RE}|{MONTH_YEAR_RE}|{_QUARTER_RE})"
# Subsets such as "384 employees in our research and development organization"
_SUBSET_RE = re.compile(
    r"^\s*,?\s*(?:(?:in|within|at|of)\s+(?:our|the|its)\s+[\w\s&,-]{0,50}?"
    r"(?:organization|department|team|function|segment|group|division|subsidiar|business|operations)|"
    r"(?:working|engaged|employed)\s+in\b|who\s+(?:work|are)\s+in\b)",
    re.I,
)
# "As of March 31, 2012, 2013 and 2014, we had a total of 21,930, 20,674 and 22,072 full-time employees, respectively"
_YEAR_LIST = r"(?:(?:" + FULL_DATE_RE + r")|\d{4})(?:\s*,?\s*(?:and\s+)?(?:(?:" + FULL_DATE_RE + r")|\d{4}))+"
_NUM_LIST = rf"(?:{NUM_RE})(?:\s*,?\s*(?:and\s+)?(?:{NUM_RE}))+"
PAT_SERIES = re.compile(
    rf"(?:as of|at|in|during)\s+(?:the\s+end\s+of\s+)?(?P<dates>{_YEAR_LIST})\s*,?\s+(?:we|the company)\s+{_VERB}\s+(?:{_QUAL}\s+)*"
    rf"(?P<nums>{_NUM_LIST})\s+(?P<kind>(?:{_KIND}\s+)*){_NOUN}(?P<avg>\s+on\s+average)?\s*,?\s+respectively",
    re.I,
)

# "As of March 31, 2012, we had 3,539 full-time employees"
PAT_DATE_FIRST = re.compile(
    rf"(?:as of|at|on)\s+{_DATE}\s*,?\s+{_SUBJECT}\s+{_VERB}\s+(?:{_QUAL}\s+)*(?P<n>{NUM_RE})\s+"
    rf"(?P<kind>(?:{_KIND}\s+)*){_NOUN}",
    re.I,
)
# "We had 3,539 full-time employees as of March 31, 2012"
PAT_DATE_LAST = re.compile(
    rf"{_SUBJECT}\s+{_VERB}\s+(?:{_QUAL}\s+)*(?P<n>{NUM_RE})\s+(?P<kind>(?:{_KIND}\s+)*){_NOUN}"
    rf"[^.]{{0,80}}?\b(?:as of|at|on)\s+{_DATE}",
    re.I,
)
# "We employ approximately 500 people" (undated)
PAT_UNDATED = re.compile(
    rf"\b(?:we|the company)\s+(?:currently\s+)?{_VERB}\s+(?:{_QUAL}\s+)*(?P<n>{NUM_RE})\s+"
    rf"(?P<kind>(?:{_KIND}\s+)*){_NOUN}",
    re.I,
)


@dataclass
class EmployeeCount:
    count: int
    as_of: date | None
    basis: str  # e.g. "full-time", "total"
    snippet: str
    ambiguous: bool = False
    alternatives: str = ""


def _parse_date(s: str) -> date | None:
    q = re.search(r"(first|second|third|fourth)\s+(?:fiscal\s+)?quarter\s+of\s+(?:fiscal\s+)?(\d{4})", s, re.I)
    if q:  # calendar quarter end assumed
        month = {"first": 3, "second": 6, "third": 9, "fourth": 12}[q.group(1).lower()]
        return parse_month_year(f"{['', 'Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][month]} {q.group(2)}")
    return parse_full_date(s) or parse_month_year(s)


def _series_candidates(flat: str):
    """Yield (date, pos, n, kind, snippet) for 'X, Y and Z employees, respectively' sentences."""
    for m in PAT_SERIES.finditer(flat):
        if re.match(r"\s*,?\s*(?:in the aggregate\s+)?in\s+(?!total)", flat[m.end(): m.end() + 40], re.I):
            continue  # e.g. "..., respectively, in the aggregate in Australia, Belgium, ..."
        nums = [parse_int(x) for x in re.findall(NUM_RE, m.group("nums"))]
        dates_txt = m.group("dates")
        years = re.findall(r"\b(\d{4})\b", dates_txt)
        if not nums or not years or len(nums) != len(years):
            continue
        first = parse_full_date(dates_txt)
        last_year = int(years[-1])
        if first:
            try:
                d = first.replace(year=last_year)
            except ValueError:
                d = first.replace(year=last_year, day=28)
        else:
            d = date(last_year, 12, 31)
        kind = (m.group("kind") or "").strip().lower()
        if m.group("avg"):
            kind = (kind + " annual average").strip()
        yield d, m.start(), nums[-1], kind, flat[max(0, m.start() - 20): m.end() + 40]


def extract_employee_count(flat: str, not_after: date | None = None) -> EmployeeCount | None:
    """Return the most recent dated employee count (on/before ``not_after``)."""
    cands: list[tuple[date | None, int, int, str, str]] = []  # (date, pos, n, kind, snippet)
    for pat in (PAT_DATE_FIRST, PAT_DATE_LAST):
        for m in pat.finditer(flat):
            n = parse_int(m.group("n"))
            if n is None or n == 0 or (1900 <= n <= 2100 and "," not in m.group("n")):
                continue  # ignore years captured as counts
            d = _parse_date(m.group("date"))
            if d is None or (not_after and d > not_after):
                continue
            noun_end = m.end() if pat is PAT_DATE_FIRST else m.start("date")
            if _SUBSET_RE.match(flat[noun_end: noun_end + 80]) and pat is PAT_DATE_FIRST:
                continue  # headcount of a single department/segment
            snippet = flat[max(0, m.start() - 20): m.end() + 60]
            cands.append((d, m.start(), n, (m.group("kind") or "").strip().lower(), snippet))
    for c in _series_candidates(flat):
        if not not_after or c[0] <= not_after:
            cands.append(c)
    if not cands:
        for m in PAT_UNDATED.finditer(flat):
            n = parse_int(m.group("n"))
            if n and not (1900 <= n <= 2100 and "," not in m.group("n")):
                return EmployeeCount(n, None, (m.group("kind") or "").strip().lower() or "unspecified",
                                     flat[max(0, m.start() - 20): m.end() + 60])
        return None
    latest = max(c[0] for c in cands)
    same = sorted((c for c in cands if c[0] == latest), key=lambda c: c[1])
    # When several figures share the latest date (e.g. total vs. full-time), the
    # largest is the company-wide headcount; the choice is flagged as ambiguous.
    chosen = max(same, key=lambda c: (c[2], -c[1]))
    distinct = sorted({c[2] for c in same})
    return EmployeeCount(
        count=chosen[2],
        as_of=latest,
        basis=chosen[3] or "total/unspecified",
        snippet=chosen[4],
        ambiguous=len(distinct) > 1,
        alternatives=", ".join(f"{d:,}" for d in distinct) if len(distinct) > 1 else "",
    )
