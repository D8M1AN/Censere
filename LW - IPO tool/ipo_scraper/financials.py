"""Historical annual financials from SEC XBRL (Company Facts API + instance fallback)."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from lxml import etree

from .edgar import Filing, list_filing_documents
from .http_client import SECClient, SECRequestError

# ---------------------------------------------------------------------------
# Concept maps: ordered by preference. Company Facts only contains
# non-dimensional (i.e. consolidated, entity-wide) facts.
# ---------------------------------------------------------------------------
CONCEPTS: dict[str, list[tuple[str, str]]] = {
    "revenue": [
        ("us-gaap", "Revenues"),
        ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax"),
        ("us-gaap", "RevenueFromContractWithCustomerIncludingAssessedTax"),
        ("us-gaap", "SalesRevenueNet"),
        ("us-gaap", "SalesRevenueGoodsNet"),
        ("us-gaap", "SalesRevenueServicesNet"),
        ("us-gaap", "RevenuesNetOfInterestExpense"),
        ("us-gaap", "RegulatedAndUnregulatedOperatingRevenue"),
        ("us-gaap", "HealthCareOrganizationRevenue"),
        ("us-gaap", "RealEstateRevenueNet"),
        ("us-gaap", "OilAndGasRevenue"),
        ("us-gaap", "FinancialServicesRevenue"),
        ("ifrs-full", "Revenue"),
        ("ifrs-full", "RevenueFromContractsWithCustomers"),
    ],
    "net_income": [
        ("us-gaap", "NetIncomeLoss"),
        ("us-gaap", "ProfitLoss"),
        ("us-gaap", "NetIncomeLossAvailableToCommonStockholdersBasic"),
        ("ifrs-full", "ProfitLossAttributableToOwnersOfParent"),
        ("ifrs-full", "ProfitLoss"),
    ],
    "operating_income": [
        ("us-gaap", "OperatingIncomeLoss"),
        ("ifrs-full", "ProfitLossFromOperatingActivities"),
    ],
    "depreciation_amortization": [
        ("us-gaap", "DepreciationDepletionAndAmortization"),
        ("us-gaap", "DepreciationAndAmortization"),
        ("us-gaap", "DepreciationAmortizationAndAccretionNet"),
        ("us-gaap", "DepreciationAmortizationAndOther"),
        ("ifrs-full", "DepreciationAndAmortisationExpense"),
        ("ifrs-full", "DepreciationAmortisationAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss"),
    ],
    "total_assets": [
        ("us-gaap", "Assets"),
        ("ifrs-full", "Assets"),
    ],
    "cash": [
        ("us-gaap", "CashAndCashEquivalentsAtCarryingValue"),
        ("us-gaap", "Cash"),
        ("ifrs-full", "CashAndCashEquivalents"),
    ],
    "total_debt": [
        ("us-gaap", "LongTermDebt"),
        ("us-gaap", "DebtInstrumentCarryingAmount"),
        ("ifrs-full", "Borrowings"),
    ],
}
# Components used when a total is not tagged (result flagged as calculated).
DA_COMPONENTS = [("us-gaap", "Depreciation"), ("us-gaap", "AmortizationOfIntangibleAssets")]
DEBT_COMPONENTS = [
    ("us-gaap", "LongTermDebtNoncurrent"),
    ("us-gaap", "LongTermDebtCurrent"),
    ("us-gaap", "ShortTermBorrowings"),
]
INSTANT_METRICS = {"total_assets", "cash", "total_debt"}
INCOME_METRICS = ["revenue", "net_income", "operating_income", "depreciation_amortization"]

# Keywords for company-specific extension concepts (instance-document fallback).
EXTENSION_PATTERNS = {
    "revenue": re.compile(r"^(Total)?(Net)?(Operating)?Revenues?(Net)?(Total)?$|^TotalRevenue|^RevenuesTotal|^NetSales$|^TotalNetSales$", re.I),
    "net_income": re.compile(r"^NetIncomeLoss$|^NetLoss$|^NetIncome$|^NetIncomeLossAttributable", re.I),
    "operating_income": re.compile(r"^(Total)?OperatingIncomeLoss$|^IncomeLossFromOperations$|^OperatingLoss$|^OperatingIncome$|^LossFromOperations$", re.I),
    "depreciation_amortization": re.compile(r"^DepreciationAndAmortization|^DepreciationAmortization|^DepreciationDepletionAndAmortization", re.I),
    "total_assets": re.compile(r"^(Total)?Assets$", re.I),
}

ANNUAL_FORMS = ("10-K", "20-F", "40-F", "10-KT", "10-K405", "10-KSB")
REGISTRATION_FORMS = ("S-1", "F-1", "S-4", "F-4", "S-11", "10-12B", "10-12G")


@dataclass
class Fact:
    taxonomy: str
    concept: str
    unit: str
    start: date | None
    end: date
    val: float
    accn: str
    fy: int | None
    fp: str | None
    form: str
    filed: date
    frame: str | None

    @property
    def days(self) -> int | None:
        return (self.end - self.start).days if self.start else None

    @property
    def is_annual(self) -> bool:
        return self.days is not None and 350 <= self.days <= 380


@dataclass
class MetricValue:
    metric: str
    value: float | None = None
    unit: str | None = None
    taxonomy: str | None = None
    concept: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    form: str | None = None
    filed: date | None = None
    accession: str | None = None
    method: str = "reported"  # reported | calculated | extension
    notes: list[tuple[str, bool]] = field(default_factory=list)


def _d(s: str | None) -> date | None:
    try:
        return date.fromisoformat(s) if s else None
    except ValueError:
        return None


def load_facts(cf: dict, taxonomy: str, concept: str) -> list[Fact]:
    node = cf.get("facts", {}).get(taxonomy, {}).get(concept)
    if not node:
        return []
    out = []
    for unit, items in node.get("units", {}).items():
        for it in items:
            end = _d(it.get("end"))
            filed = _d(it.get("filed"))
            if end is None or filed is None or it.get("val") is None:
                continue
            out.append(
                Fact(taxonomy, concept, unit, _d(it.get("start")), end, float(it["val"]), it.get("accn", ""),
                     it.get("fy"), it.get("fp"), it.get("form", ""), filed, it.get("frame"))
            )
    return out


def _form_rank(form: str) -> int:
    f = form.upper()
    if f.startswith(ANNUAL_FORMS):
        return 0
    if f.startswith(REGISTRATION_FORMS):
        return 1
    return 2


# ---------------------------------------------------------------------------
def determine_fiscal_year(cf: dict, cutoff: date) -> tuple[date, date, list[tuple[str, bool]]] | None:
    """Latest annual period (start, end) ending strictly before ``cutoff`` (the IPO date)."""
    notes: list[tuple[str, bool]] = []
    periods: Counter = Counter()
    periods_any: Counter = Counter()
    for metric in ("revenue", "net_income", "operating_income"):
        for tax, concept in CONCEPTS[metric]:
            for f in load_facts(cf, tax, concept):
                if f.is_annual and f.end < cutoff:
                    periods_any[(f.start, f.end)] += 1
                    if _form_rank(f.form) <= 1:
                        periods[(f.start, f.end)] += 1
    pool = periods or periods_any
    if not pool:
        return None
    if not periods:
        notes.append(("Annual period identified only from quarterly/other filings.", True))
    end = max(e for _, e in pool)
    start = max((s for s, e in pool if e == end), key=lambda s: pool[(s, end)])
    return start, end, notes


def _primary_currency(cf: dict, end: date) -> str | None:
    units: Counter = Counter()
    for metric in ("total_assets", "revenue", "net_income"):
        for tax, concept in CONCEPTS[metric]:
            for f in load_facts(cf, tax, concept):
                if f.end == end:
                    units[f.unit] += 1
    return units.most_common(1)[0][0] if units else None


def _pick(facts: list[Fact], start: date | None, end: date, instant: bool, unit: str | None) -> list[Fact]:
    out = []
    for f in facts:
        if f.end != end or (unit and f.unit != unit):
            continue
        if instant:
            if f.start is not None:
                continue
        else:
            if not f.is_annual or start is None or abs((f.start - start).days) > 7:
                continue
        out.append(f)
    return sorted(out, key=lambda f: (_form_rank(f.form), f.filed))


def select_metric(
    cf: dict,
    metric: str,
    start: date | None,
    end: date,
    unit: str | None,
    prefer: tuple[str, str] | None = None,
) -> MetricValue:
    res = MetricValue(metric=metric)
    instant = metric in INSTANT_METRICS
    concepts = list(CONCEPTS[metric])
    if prefer and prefer in concepts:
        concepts.remove(prefer)
        concepts.insert(0, prefer)
    for tax, concept in concepts:
        facts = _pick(load_facts(cf, tax, concept), start, end, instant, unit)
        if not facts:
            continue
        f = facts[0]
        res.value, res.unit, res.taxonomy, res.concept = f.val, f.unit, tax, concept
        res.period_start, res.period_end = f.start, f.end
        res.form, res.filed, res.accession = f.form, f.filed, f.accn
        distinct = sorted({x.val for x in facts})
        if len(distinct) > 1:
            spread = (max(distinct) - min(distinct)) / max(abs(f.val), 1)
            res.notes.append(
                (f"{metric}: {len(distinct)} different values reported across filings for this period "
                 f"(restated/recast?); used the earliest annual filing ({f.form} filed {f.filed}).", spread > 0.01)
            )
        if (tax, concept) == ("us-gaap", "ProfitLoss"):
            res.notes.append(("net_income uses ProfitLoss (includes non-controlling interests).", False))
        if concept == "NetIncomeLossAvailableToCommonStockholdersBasic":
            res.notes.append(("net_income uses income available to common stockholders (after preferred dividends).", True))
        return res

    # calculated fallbacks
    if metric == "depreciation_amortization":
        parts = [_pick(load_facts(cf, t, c), start, end, False, unit) for t, c in DA_COMPONENTS]
        if all(parts):
            res.value = sum(p[0].val for p in parts)
            _copy_meta(res, parts[0][0], "calculated", "Depreciation + AmortizationOfIntangibleAssets")
            res.notes.append(("D&A calculated as Depreciation + AmortizationOfIntangibleAssets.", False))
        elif parts[0]:
            f = parts[0][0]
            res.value = f.val
            _copy_meta(res, f, "calculated", "Depreciation (only)")
            res.notes.append(("D&A = 'Depreciation' only: no total D&A or amortization concept is tagged for this "
                              "period (amortization, if any, is not included).", True))
    elif metric == "total_debt":
        parts = [p for p in (_pick(load_facts(cf, t, c), start, end, True, unit) for t, c in DEBT_COMPONENTS) if p]
        if parts:
            res.value = sum(p[0].val for p in parts)
            _copy_meta(res, parts[0][0], "calculated", " + ".join(p[0].concept for p in parts))
            res.notes.append((f"Total debt calculated as {res.concept}; components not tagged assumed absent.", False))
    return res


def _copy_meta(res: MetricValue, f: Fact, method: str, concept: str) -> None:
    res.unit, res.taxonomy, res.concept, res.method = f.unit, f.taxonomy, concept, method
    res.period_start, res.period_end, res.form, res.filed, res.accession = f.start, f.end, f.form, f.filed, f.accn


# ---------------------------------------------------------------------------
#  Company-specific extension concepts via the XBRL instance document
# ---------------------------------------------------------------------------
STANDARD_NS_HINTS = ("fasb.org/us-gaap", "xbrl.ifrs.org", "xbrl.sec.gov/dei", "fasb.org/srt", "xbrl.org/")


def _find_instance(client: SECClient, filing: Filing) -> str | None:
    try:
        items = list_filing_documents(client, filing)
    except SECRequestError:
        return None
    names = [i["name"] for i in items]
    for n in names:
        if n.endswith("_htm.xml"):
            return filing.folder_url + n
    for n in names:
        if re.search(r"\d{8}\.xml$", n) and not re.search(r"_(cal|def|lab|pre)\.xml$", n):
            return filing.folder_url + n
    return None


def _parse_instance(client: SECClient, filing: Filing):
    url = _find_instance(client, filing)
    if not url:
        return None
    try:
        root = etree.fromstring(client.get_bytes(url), parser=etree.XMLParser(huge_tree=True, recover=True))
    except (SECRequestError, etree.XMLSyntaxError):
        return None
    if root is None:
        return None
    ns_x = "http://www.xbrl.org/2003/instance"
    contexts: dict[str, tuple[date | None, date | None, bool]] = {}
    for ctx in root.iter(f"{{{ns_x}}}context"):
        seg = ctx.find(f".//{{{ns_x}}}segment") is not None or ctx.find(f".//{{{ns_x}}}scenario") is not None
        s_ = ctx.findtext(f".//{{{ns_x}}}startDate")
        e_ = ctx.findtext(f".//{{{ns_x}}}endDate") or ctx.findtext(f".//{{{ns_x}}}instant")
        inst = ctx.find(f".//{{{ns_x}}}instant") is not None
        contexts[ctx.get("id")] = (None if inst else _d((s_ or "").strip()), _d((e_ or "").strip()), seg)
    units: dict[str, str] = {}
    for u in root.iter(f"{{{ns_x}}}unit"):
        units[u.get("id")] = (u.findtext(f".//{{{ns_x}}}measure") or "").split(":")[-1]
    facts = []  # (namespace, local, start, end, unit, value)
    for el in root.iter():
        if not isinstance(el.tag, str) or "contextRef" not in el.attrib or not el.tag.startswith("{"):
            continue
        cs, ce, seg = contexts.get(el.get("contextRef"), (None, None, True))
        if seg or ce is None:
            continue
        try:
            val = float((el.text or "").strip())
        except ValueError:
            continue
        ns, local = el.tag[1:].split("}")
        facts.append((ns, local, cs, ce, units.get(el.get("unitRef")), val))
    return url, facts


def instance_fallback(
    client: SECClient,
    filings: list[Filing],
    metrics: list[str],
    start: date | None,
    end: date,
    unit: str | None,
    report_after: date | None = None,
    end_tolerance_days: int = 0,
) -> dict[str, MetricValue]:
    """Read the XBRL instance of the first annual report filed after ``report_after``
    (default: ``end``) and look for the metrics for period (start, end).

    Standard us-gaap / ifrs-full concepts are preferred (in CONCEPTS order); company-specific
    extension concepts are used only if no standard concept is found, and are flagged.
    """
    out: dict[str, MetricValue] = {}
    report_after = report_after or end
    annual = [f for f in filings if f.form in ("10-K", "20-F", "40-F", "10-K/A", "20-F/A") and f.filing_date > report_after]
    # A company's first 10-K after its IPO is often filed without XBRL (XBRL starts with the
    # first 10-Q), so look at up to three annual reports.
    remaining = list(metrics)
    for filing in annual[:3]:
        if not remaining:
            break
        parsed = _parse_instance(client, filing)
        if not parsed:
            continue
        found = _metrics_from_instance(parsed[1], filing, remaining, start, end, unit, end_tolerance_days)
        out.update(found)
        remaining = [m for m in remaining if m not in found or found[m].value is None]
    return out


def _metrics_from_instance(facts, filing, metrics, start, end, unit, end_tolerance_days) -> dict[str, MetricValue]:
    out: dict[str, MetricValue] = {}
    for m in metrics:
        instant = m in INSTANT_METRICS
        std_names = {c: i for i, (_, c) in enumerate(CONCEPTS[m])}
        found: dict[tuple[int, str], set[float]] = {}
        for ns, local, cs, ce, u, val in facts:
            if abs((ce - end).days) > end_tolerance_days or (unit and u and u != unit):
                continue
            if instant:
                if cs is not None:
                    continue
            elif cs is None or start is None or abs((cs - start).days) > 7:
                continue
            standard = any(h in ns for h in STANDARD_NS_HINTS)
            if standard and local in std_names:
                found.setdefault((std_names[local], local), set()).add(val)
            elif not standard and EXTENSION_PATTERNS.get(m) and EXTENSION_PATTERNS[m].search(local):
                found.setdefault((100, local), set()).add(val)
        if not found:
            continue
        best_rank = min(r for r, _ in found)
        best = {k: v for k, v in found.items() if k[0] == best_rank}
        values = set().union(*best.values())
        is_ext = best_rank == 100
        mv = MetricValue(metric=m, unit=unit, taxonomy="company extension" if is_ext else "standard (instance)",
                         period_start=None if instant else start, period_end=end, form=filing.form,
                         filed=filing.filing_date, accession=filing.accession,
                         method="extension" if is_ext else "reported")
        names = ", ".join(sorted(k[1] for k in best))
        if len(values) == 1:
            mv.value = next(iter(values))
            mv.concept = names
            if is_ext:
                mv.notes.append((f"{m} taken from company-specific XBRL extension concept {names} "
                                 f"({filing.form} filed {filing.filing_date}).", True))
            else:
                mv.notes.append((f"{m} ({names}) read from the XBRL instance of {filing.form} filed "
                                 f"{filing.filing_date} (missing from Company Facts API).", False))
        else:
            mv.notes.append((f"{m}: conflicting XBRL values {sorted(values)} for {names}; left null.", True))
        out[m] = mv
    return out


def _shift_year(d: date) -> date:
    try:
        return d.replace(year=d.year - 1)
    except ValueError:  # 29 Feb
        return d.replace(year=d.year - 1, day=28)


# ---------------------------------------------------------------------------
@dataclass
class FinancialResult:
    fiscal_year: int | None = None
    period_start: date | None = None
    period_end: date | None = None
    currency: str | None = None
    current: dict[str, MetricValue] = field(default_factory=dict)
    prior: dict[str, MetricValue] = field(default_factory=dict)
    notes: list[tuple[str, bool]] = field(default_factory=list)


def get_pre_ipo_financials(
    client: SECClient,
    cf: dict | None,
    ipo_date: date | None,
    filings: list[Filing],
    use_instance_fallback: bool = True,
) -> FinancialResult:
    res = FinancialResult()
    if ipo_date is None:
        res.notes.append(("No IPO date: cannot select the pre-IPO fiscal year.", True))
        return res
    if not cf or not cf.get("facts"):
        res.notes.append(("No XBRL company facts available (company may pre-date XBRL, which was phased in 2009-2011).", True))
        return res
    fy = determine_fiscal_year(cf, ipo_date)
    if fy is None:
        res.notes.append(("No annual XBRL facts for a fiscal year ending before the IPO "
                          "(pre-IPO statements were not XBRL-tagged); financials must be taken from the prospectus manually.", True))
        return res
    start, end, n = fy
    res.notes += n
    res.period_start, res.period_end = start, end
    res.fiscal_year = end.year
    res.currency = _primary_currency(cf, end)
    if (ipo_date - end).days < 75:
        res.notes.append((f"Fiscal year ended {end}, only {(ipo_date - end).days} days before the IPO - "
                          "the prospectus may not contain audited figures for this year.", True))

    for m in INCOME_METRICS + ["total_assets", "cash", "total_debt"]:
        res.current[m] = select_metric(cf, m, start, end, res.currency)

    missing = [m for m in INCOME_METRICS + ["total_assets"] if res.current[m].value is None]
    if missing and use_instance_fallback:
        for m, mv in instance_fallback(client, filings, missing, start, end, res.currency).items():
            res.current[m] = mv

    # prior fiscal year (for YoY growth), same concept preferred for consistency
    prior_end_cands = [
        f.end for tax, c in CONCEPTS["revenue"] + CONCEPTS["net_income"] for f in load_facts(cf, tax, c)
        if f.is_annual and 350 <= (end - f.end).days <= 380
    ]
    if prior_end_cands:
        p_end = Counter(prior_end_cands).most_common(1)[0][0]
        p_start_c = [
            f.start for tax, c in CONCEPTS["revenue"] + CONCEPTS["net_income"] for f in load_facts(cf, tax, c)
            if f.is_annual and f.end == p_end
        ]
        p_start = Counter(p_start_c).most_common(1)[0][0]
        for m in ("revenue", "net_income"):
            cur = res.current[m]
            prefer = (cur.taxonomy, cur.concept) if cur.method == "reported" else None
            pv = select_metric(cf, m, p_start, p_end, res.currency, prefer=prefer)
            if pv.value is not None and cur.concept and pv.concept != cur.concept:
                pv.notes.append((f"Prior-year {m} uses a different concept ({pv.concept}) than the current year ({cur.concept}).", True))
            res.prior[m] = pv
    else:
        p_end = p_start = None
    missing_prior = [m for m in ("revenue", "net_income") if res.prior.get(m) is None or res.prior[m].value is None]
    if missing_prior and use_instance_fallback:
        # the first annual report after the pre-IPO year usually contains 2-3 years of income statements
        if p_end is None:
            p_end = _shift_year(end)
            p_start = _shift_year(start) if start else None
        fb = instance_fallback(client, filings, missing_prior, p_start, p_end, res.currency,
                               report_after=end, end_tolerance_days=7)
        for m, mv in fb.items():
            res.prior[m] = mv
    if not any(mv.value is not None for mv in res.prior.values()):
        res.notes.append(("Prior fiscal year not available in XBRL (YoY growth not computed).", False))

    for mv in list(res.current.values()) + list(res.prior.values()):
        res.notes += mv.notes
    return res
