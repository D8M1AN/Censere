"""Identify the IPO filings and parse the final prospectus (424B4)."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta

from .edgar import Filing
from .textutil import (
    FULL_DATE_RE,
    NUM_RE,
    Document,
    next_trading_day,
    parse_full_date,
    parse_int,
    parse_number_word,
)

REGISTRATION_FORMS = {"S-1", "F-1", "SB-2", "S-11", "S-18", "SB-1"}
# Final-prospectus forms in order of preference. 424B4 is the standard IPO
# final prospectus; 424B1 is used when pricing info was not omitted under
# Rule 430A; 424B3 is occasionally used and is flagged.
PROSPECTUS_FORMS = ["424B4", "424B1", "424B3"]
PERIODIC_FORMS = {"10-K", "10-Q", "20-F", "40-F", "10-K405", "10-KSB", "10-QSB"}


# ======================================================================
#  Step 1: find the IPO registration statement and final prospectus
# ======================================================================
@dataclass
class IPOFilings:
    registration: Filing | None = None
    amendments: list[Filing] = field(default_factory=list)
    prospectus: Filing | None = None
    effect: Filing | None = None
    file_number: str | None = None
    match_method: str | None = None
    notes: list[tuple[str, bool]] = field(default_factory=list)  # (msg, needs_review)


def find_ipo_filings(filings: list[Filing]) -> IPOFilings:
    res = IPOFilings()
    regs = [f for f in filings if f.base_form in REGISTRATION_FORMS]
    pros = [f for f in filings if f.form in PROSPECTUS_FORMS]
    if not regs:
        res.notes.append(
            ("No S-1/F-1/SB-2/S-11 registration statement found on EDGAR "
             "(IPO may pre-date EDGAR (~1996) or the company never IPO'd in the US).", True)
        )
        return res

    # Group registration statements by SEC file number (333-xxxxx), oldest first.
    by_fn: dict[str, list[Filing]] = {}
    for f in regs:
        if f.file_number:
            by_fn.setdefault(f.file_number, []).append(f)
    ordered_fns = sorted(by_fn, key=lambda fn: by_fn[fn][0].filing_date)

    for fn in ordered_fns:
        matching = [p for p in pros if p.has_file_number(fn)]
        if not matching:
            continue
        for form in PROSPECTUS_FORMS:
            cands = [p for p in matching if p.form == form]
            if cands:
                res.prospectus = min(cands, key=lambda p: p.filing_date)
                break
        res.file_number = fn
        group = by_fn[fn]
        res.registration = next((f for f in group if "/A" not in f.form), group[0])
        res.amendments = [f for f in group if "/A" in f.form]
        res.match_method = "424B prospectus matched to registration by SEC file number"
        break

    if res.prospectus is None:
        first_reg = regs[0]
        later = [
            p for p in pros
            if p.form in ("424B4", "424B1")
            and first_reg.filing_date <= p.filing_date <= first_reg.filing_date + timedelta(days=3 * 365)
        ]
        res.registration = first_reg
        res.file_number = first_reg.file_number or None
        res.amendments = [f for f in regs if "/A" in f.form and f.file_number == first_reg.file_number]
        if later:
            res.prospectus = later[0]
            res.match_method = "424B prospectus matched by date (file number did not match)"
            res.notes.append(("IPO prospectus matched to registration by date only.", True))
        else:
            withdrawn = any(f.form == "RW" for f in filings)
            res.notes.append(
                ("Registration statement found but no 424B4/424B1 final prospectus"
                 + (" (a registration withdrawal 'RW' exists)" if withdrawn else "")
                 + " - possible withdrawn IPO, direct listing, or other listing route.", True)
            )

    if res.prospectus is not None:
        if res.prospectus.form == "424B3":
            res.notes.append(("Final prospectus is a 424B3 (not 424B4) - verify it is the IPO pricing prospectus.", True))
        effects = [
            f for f in filings
            if f.form == "EFFECT" and res.file_number and f.has_file_number(res.file_number)
            and f.filing_date <= res.prospectus.filing_date
        ]
        if effects:
            res.effect = max(effects, key=lambda f: f.filing_date)
        prior_periodic = [
            f for f in filings
            if f.form in PERIODIC_FORMS and f.filing_date < (res.registration or res.prospectus).filing_date
        ]
        if prior_periodic:
            res.notes.append(
                (f"Company filed periodic reports ({prior_periodic[0].form} on {prior_periodic[0].filing_date}) "
                 "before this registration - it may already have been public (offering may not be the IPO).", True)
            )
    return res


# ======================================================================
#  Step 2: parse the prospectus text
# ======================================================================
SHARE_WORDS = (
    r"(?:shares|ordinary shares|american depositary shares|ads|adss|units|"
    r"class [a-c] (?:common stock|ordinary shares|shares)|common stock|common shares)"
)
PRICE_RE = r"(\d{1,5}(?:\.\d{1,4})?)"


@dataclass
class ProspectusData:
    offer_price: float | None = None
    price_unit: str | None = None  # "share" or "ADS"
    ads_ratio: float | None = None  # ordinary shares per ADS
    shares_offered_company: int | None = None
    shares_offered_selling: int | None = None
    shares_offered_total: int | None = None
    overallotment_shares: int | None = None
    shares_outstanding_after: int | None = None
    prospectus_date: date | None = None
    describes_ipo: bool = False
    is_direct_listing: bool = False
    business_description: str | None = None
    notes: list[tuple[str, bool]] = field(default_factory=list)


def _cover(flat: str, n: int = 40000) -> str:
    return flat[:n]


def extract_offer_price(flat: str) -> tuple[float | None, str | None, list[tuple[str, bool]]]:
    notes: list[tuple[str, bool]] = []
    patterns = [
        # "The initial public offering price is $38.00 per share"
        rf"initial public offering price (?:is|of|will be|was)\s*(?:US)?\$\s?{PRICE_RE}\s*per\s+(share|ads|american depositary share|unit)",
        # Cover table: "Initial public offering price $ 38.00 $ 16,006,622,940"
        rf"(?:initial )?public offering price\s*(?:per (?:share|ads))?\s*(?:US)?\$\s?{PRICE_RE}\s*(?:US)?\$\s?{NUM_RE}",
        # Older style: "Price to Public $17.00"
        rf"price to (?:the )?public\s*(?:\(\d\))?\s*(?:per (share|ads))?\s*(?:US)?\$\s?{PRICE_RE}",
        rf"(?:at|of) (?:a price of )?(?:US)?\$\s?{PRICE_RE} per (share|ads|american depositary share)",
    ]
    cands: list[tuple[float, str, int]] = []  # (price, unit, position)
    for i, pat in enumerate(patterns):
        for m in re.finditer(pat, flat, re.I):
            ctx = flat[max(0, m.start() - 120): m.start()].lower()
            if any(w in ctx for w in ("assum", "midpoint", "estimated", "range", "increase", "decrease")):
                continue
            groups = [g for g in m.groups() if g]
            num = next((g for g in groups if re.fullmatch(r"\d+(?:\.\d+)?", g.replace(",", ""))), None)
            unit_tok = next((g for g in groups if g and g.lower().startswith(("share", "ads", "american", "unit"))), "share")
            if num is None:
                continue
            price = float(num)
            if not (0.01 <= price <= 10000):
                continue
            unit = "ADS" if unit_tok.lower().startswith(("ads", "american")) else "share"
            cands.append((price, unit, m.start(), i < 3))
    if not cands:
        return None, None, [("Offer price not found in prospectus.", True)]
    strong = [c for c in cands if c[3]]
    cands = strong or cands  # the generic "$x per share" pattern is only a fallback
    if not strong:
        notes.append(("Offer price taken from a generic '$x per share' mention (no cover-table match).", True))
    cover = [c for c in cands if c[2] < 40000]
    pool = cover or cands
    counts = Counter(c[0] for c in pool)
    price, _ = counts.most_common(1)[0]
    unit = next(c[1] for c in pool if c[0] == price)
    distinct = sorted({c[0] for c in cover}) if cover else sorted(counts)
    if len(distinct) > 1:
        notes.append((f"Multiple candidate offer prices on prospectus cover {distinct}; chose most frequent ${price}.", True))
    return price, unit, notes


def _first_int(pattern: str, text: str, flags=re.I) -> tuple[int | None, int]:
    m = re.search(pattern, text, flags)
    if not m:
        return None, -1
    val = parse_int(m.group("n"))
    if val is not None and m.groupdict().get("mult"):
        val = None
    return val, m.start()


def _first_int_not_greenshoe(pattern: str, text: str) -> tuple[int | None, int]:
    """Like _first_int but skips matches that only apply if the over-allotment option is exercised."""
    for m in re.finditer(pattern, text, re.I):
        after = text[m.end(): m.end() + 160].lower()
        before = text[max(0, m.start() - 40): m.end()].lower()
        if re.search(r"if and to the extent|exercise (?:of )?(?:their|its|the) option|over-?allotment", after + before):
            continue
        return parse_int(m.group("n")), m.start()
    return None, -1


def extract_shares_offered(flat: str) -> dict:
    cover = _cover(flat, 60000)
    summary = flat[:300000]
    out: dict = {"company": None, "selling": None, "total": None, "overallotment": None, "notes": []}
    selling_greenshoe_only = False

    # Company shares: "<Issuer> is offering 28,000,000 shares" / "We are offering ..."
    for m in re.finditer(
        rf"\b(?:is|are)\s+(?:offering|selling)\s+(?:an aggregate of\s+|a total of\s+|an additional\s+)?(?P<n>{NUM_RE})\s+(?:of\s+(?:its|our|the)\s+)?{SHARE_WORDS}",
        cover, re.I,
    ):
        ctx = cover[max(0, m.start() - 100): m.start()].lower()
        after = cover[m.end(): m.end() + 160].lower()
        n = parse_int(m.group("n"))
        if n is None or n < 1000:
            continue
        if "selling" in ctx[-60:] or "stockholder" in ctx[-40:] or "shareholder" in ctx[-40:]:
            if re.search(r"if and to the extent|exercise (?:of )?(?:their|its|the) option|over-?allotment", after):
                selling_greenshoe_only = True
                continue  # secondary shares sold only through the greenshoe
            if out["selling"] is None:
                out["selling"] = n
        elif out["company"] is None:
            out["company"] = n
    # Offering summary table: "Common stock offered by us 28,000,000 shares"
    if out["company"] is None:
        out["company"], _ = _first_int(
            rf"{SHARE_WORDS}\s+(?:being\s+)?offered\s+by\s+(?:us|the company|the issuer)\s*:?\s*(?P<n>{NUM_RE})\s+(?:shares|adss?|ordinary)",
            summary,
        )
    if out["selling"] is None:
        out["selling"], _ = _first_int_not_greenshoe(
            rf"(?:selling (?:stock|share)holders?(?: named in this prospectus| identified in this prospectus)?\s+(?:are|is)\s+offering\s+(?:an aggregate of\s+)?|"
            rf"offered by (?:the )?selling (?:stock|share)holders?\s*:?\s*)(?P<n>{NUM_RE})\s+(?:shares|adss?|ordinary|of)",
            summary,
        )
    # "This is an initial public offering of 5,000,000 shares"
    total_stated, _ = _first_int(
        rf"(?:this is (?:an|the|our) initial public offering of|initial public offering of)\s+(?P<n>{NUM_RE})\s+{SHARE_WORDS}",
        cover,
    )
    if total_stated is None:
        # Cover headline, e.g. "28,000,000 Shares CLASS A COMMON STOCK"
        total_stated, _ = _first_int(
            rf"(?P<n>{NUM_RE})\s+(?:shares|american depositary shares|adss|ordinary shares)\b", flat[:3000]
        )
        if total_stated is not None and total_stated < 1000:
            total_stated = None
    out["overallotment"], _ = _first_int(
        rf"(?:option|right) to purchase\s+(?:up to\s+)?(?:an additional\s+|a maximum of\s+)?(?P<n>{NUM_RE})\s+(?:additional\s+)?{SHARE_WORDS}",
        summary,
    )

    mentions_selling = bool(re.search(r"selling (?:stock|share)holders?", cover, re.I))
    if out["company"] is not None:
        total = out["company"] + (out["selling"] or 0)
        if (total_stated and out["selling"] is None and total_stated > total
                and mentions_selling and not selling_greenshoe_only):
            out["selling"] = total_stated - total
            out["notes"].append((f"Secondary shares derived as cover total {total_stated:,} minus primary {total:,}.", False))
            total = total_stated
        out["total"] = total
        if total_stated and total_stated != total:
            out["notes"].append((f"Stated IPO size {total_stated:,} differs from company+selling {total:,}.", True))
        if mentions_selling and out["selling"] is None and not selling_greenshoe_only:
            out["notes"].append(("Prospectus cover mentions selling stockholders but their share count was not parsed; "
                                 "shares offered may exclude secondary shares.", True))
    elif total_stated:
        out["total"] = total_stated
    elif out["selling"] is not None:
        out["total"] = out["selling"]
        out["notes"].append(("Only selling-stockholder shares identified (no primary shares found).", True))
    if out["total"] is None:
        out["notes"].append(("Number of shares offered not found in prospectus.", True))
    return out


_OUTSTANDING_ANCHOR = re.compile(
    r"outstanding\s+(?:immediately\s+)?(?:after|following|upon (?:the )?(?:completion|consummation|closing) of)\s+"
    r"(?:this|the|our)\s+(?:initial public\s+)?offering",
    re.I,
)
_OUTSTANDING_NUMBER = re.compile(
    r"(?:(?!based on|as of|exclud|assum|includ|\bis\b|\bare\b|\bwill\b|\bwould\b|outstanding|none)[^.;$\d]){0,200}?"
    rf"(?P<n>{NUM_RE})(?![.,]?\d)\s*(?:shares|ordinary|class|common|\(|ads)",
    re.I,
)


def extract_shares_outstanding_after(flat: str) -> tuple[int | None, list[tuple[str, bool]]]:
    """Shares outstanding immediately after the IPO (from 'The Offering' summary)."""
    notes: list[tuple[str, bool]] = []
    region = flat[:400000]
    by_class: dict[str, int] = {}
    total: int | None = None
    for m in _OUTSTANDING_ANCHOR.finditer(region):
        nm = _OUTSTANDING_NUMBER.match(region, m.end())
        if not nm:
            continue
        n = parse_int(nm.group("n"))
        if n is None or n < 10000:
            continue
        label = re.split(r"[\d)]|offering|\bnone\b|\.\s", region[max(0, m.start() - 200): m.start()], flags=re.I)[-1].lower()
        if "number of" in label or "percentage" in label or re.search(r"\bads|american depositary", label):
            continue  # explanatory sentences / ADS counts (we want underlying shares)
        if "total" in label or len(set(re.findall(r"class ([a-h])\b", label))) > 1:
            total = total or n
            continue
        classes = re.findall(r"class ([a-h])\b", label)
        by_class.setdefault(classes[-1] if classes else "_", n)
    if total:
        return total, notes
    if not by_class:
        notes.append(("Shares outstanding after the offering not found in prospectus.", True))
        return None, notes
    if len(by_class) == 1:
        return next(iter(by_class.values())), notes
    classes = {k: v for k, v in by_class.items() if k != "_"}
    if not classes:
        return by_class["_"], notes
    s = sum(classes.values())
    detail = ", ".join(f"Class {k.upper()}: {v:,}" for k, v in sorted(classes.items()))
    notes.append((f"Multi-class share structure; post-IPO shares outstanding = sum of classes ({detail}).", True))
    return s, notes


def extract_ads_ratio(flat: str) -> float | None:
    m = re.search(
        r"(?:each|one) (?:ads|american depositary share) (?:represents?|will represent|representing)\s+"
        r"(?P<n>\d+(?:\.\d+)?|one-half|one-third|one-fourth|one-quarter|one-fifth|one-tenth|one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen|twenty)\s+"
        r"(?:of our\s+)?(?:class [a-c]\s+)?(?:ordinary|common|equity)\s+shares?",
        flat[:200000], re.I,
    )
    return parse_number_word(m.group("n")) if m else None


def extract_prospectus_date(flat: str) -> date | None:
    """Date printed on the final prospectus cover (= pricing date for most IPOs)."""
    head = flat[:20000]
    for pat, text in (
        (rf"date of this prospectus is\s+(?P<d>{FULL_DATE_RE})", flat),
        (rf"prospectus dated\s+(?P<d>{FULL_DATE_RE})", flat[:60000]),
        (rf"\bprospectus\s+(?P<d>{FULL_DATE_RE})", flat[:3000]),
        # cover ends with underwriter names, the date, then the table of contents
        (rf"(?P<d>{FULL_DATE_RE})\.?\s+(?:table of contents|\(?continued)", head),
    ):
        m = re.search(pat, text, re.I)
        if m:
            d = parse_full_date(m.group("d"))
            if d:
                return d
    return None


def extract_business_description(doc: Document, max_chars: int = 700) -> str | None:
    """First paragraph(s) of the 'Overview' section of the prospectus summary."""
    lines = doc.text.split("\n")
    lowered = [ln.lower().strip(" |") for ln in lines]
    summary_idx = [i for i, ln in enumerate(lowered) if ln in ("prospectus summary", "summary")]
    start = summary_idx[1] if len(summary_idx) > 1 else (summary_idx[0] if summary_idx else 0)
    headings = ("overview", "our company", "our business", "business overview", "company overview", "our mission")
    cands = [i for i, ln in enumerate(lowered) if i >= start and ln in headings]
    if not cands:
        return None
    buf: list[str] = []
    for ln in lines[cands[0] + 1: cands[0] + 60]:
        clean = ln.replace("|", " ").strip()
        if re.fullmatch(r"(table of contents|\d+|[ivx]+)", clean, re.I):
            continue
        if buf and len(clean) < 60 and not clean.endswith((".", ",")) and clean[:1].isupper() and len(" ".join(buf)) > 200:
            break  # next heading
        buf.append(clean)
        if len(" ".join(buf)) > max_chars * 1.5:
            break
    text = re.sub(r"\s+", " ", " ".join(buf)).strip()
    if len(text) < 80:
        return None
    if len(text) > max_chars:
        cut = text[:max_chars]
        text = cut[: cut.rfind(". ") + 1] if ". " in cut else cut + "..."
    return text


def parse_prospectus(doc: Document) -> ProspectusData:
    flat = doc.flat
    pd_ = ProspectusData()
    pd_.describes_ipo = bool(re.search(r"initial public offering", flat[:60000], re.I))
    pd_.is_direct_listing = bool(
        re.search(r"\b(?:our|this|the) direct listing\b", flat, re.I)
        and not re.search(r"underwriting discount", flat[:40000], re.I)
    )
    pd_.business_description = extract_business_description(doc)
    pd_.prospectus_date = extract_prospectus_date(flat)
    if pd_.is_direct_listing:
        pd_.notes.append(("Direct listing (no underwritten offering): there is no IPO offer price or "
                          "shares offered; first trading day approximated by the 424B filing date.", True))
        return pd_
    if not pd_.describes_ipo:
        pd_.notes.append(("Prospectus cover does not mention an 'initial public offering'.", True))

    pd_.offer_price, pd_.price_unit, n1 = extract_offer_price(flat)
    pd_.notes += n1
    so = extract_shares_offered(flat)
    pd_.shares_offered_company = so["company"]
    pd_.shares_offered_selling = so["selling"]
    pd_.shares_offered_total = so["total"]
    pd_.overallotment_shares = so["overallotment"]
    pd_.notes += so["notes"]
    pd_.shares_outstanding_after, n2 = extract_shares_outstanding_after(flat)
    pd_.notes += n2
    if pd_.price_unit == "ADS" or re.search(r"american depositary shares", flat[:30000], re.I):
        pd_.price_unit = "ADS"
        pd_.ads_ratio = extract_ads_ratio(flat)

    if pd_.shares_outstanding_after and pd_.shares_offered_company:
        if pd_.shares_outstanding_after < pd_.shares_offered_company:
            pd_.notes.append(("Post-IPO shares outstanding is smaller than shares offered - check units/classes.", True))
    return pd_


# ======================================================================
#  Step 3: IPO (first trading) date
# ======================================================================
def determine_ipo_date(
    prospectus: Filing | None,
    effect: Filing | None,
    prospectus_date: date | None,
    direct_listing: bool = False,
) -> tuple[date | None, date | None, str | None, list[tuple[str, bool]]]:
    """Return (ipo_date, pricing_date, method, notes).

    US IPOs are normally priced after the close on the pricing date (= the date
    of the final prospectus / SEC effectiveness) and begin trading on the next
    trading day. The 424B4 is usually filed on the first trading day, which is
    used as a cross-check.
    """
    notes: list[tuple[str, bool]] = []
    if prospectus is None:
        return None, None, None, notes
    if direct_listing:
        return prospectus.filing_date, None, "direct listing: 424B filing date (approximation)", notes
    if prospectus_date is not None and not (
        prospectus.filing_date - timedelta(days=10) <= prospectus_date <= prospectus.filing_date
    ):
        notes.append((f"Ignored cover date {prospectus_date}: not within 10 days before the 424B filing.", False))
        prospectus_date = None
    pricing = prospectus_date
    src = "prospectus date"
    if pricing is None and effect is not None:
        pricing, src = effect.filing_date, "SEC EFFECT notice date"
    if effect is not None and prospectus_date is not None and abs((effect.filing_date - prospectus_date).days) > 3:
        notes.append((f"Prospectus date {prospectus_date} differs from SEC effectiveness date {effect.filing_date}.", True))
    if pricing is None:
        notes.append(("IPO date approximated by the 424B filing date (no prospectus date or EFFECT notice found).", True))
        return prospectus.filing_date, None, "424B filing date (approximation)", notes
    if pricing > prospectus.filing_date:
        notes.append((f"Pricing date {pricing} is after the 424B filing date {prospectus.filing_date}; "
                      "IPO date set to 424B filing date.", True))
        return prospectus.filing_date, pricing, "424B filing date", notes
    ipo = next_trading_day(pricing)
    method = f"first trading day after pricing ({src})"
    if ipo == prospectus.filing_date:
        method += "; consistent with 424B filing date"
    elif abs((prospectus.filing_date - ipo).days) > 4:
        notes.append((f"Derived first trading day {ipo} is far from the 424B filing date {prospectus.filing_date}.", True))
    else:
        method += f"; 424B filed {prospectus.filing_date}"
    return ipo, pricing, method, notes
