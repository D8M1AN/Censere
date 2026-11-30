"""Orchestration: scrape one or many companies and export the results."""
from __future__ import annotations

import logging
import traceback
from datetime import date
from pathlib import Path
from typing import Iterable

import pandas as pd

from . import edgar, employees, financials, ipo, metrics
from .config import ScraperConfig
from .http_client import SECClient, SECRequestError
from .notes import Notes

log = logging.getLogger(__name__)

# (column, kind, description). kind: id | reported | extracted | derived | quality
COLUMN_SPEC: list[tuple[str, str, str]] = [
    ("company_name", "id", "Company name from SEC submissions (current name)."),
    ("input_company", "id", "Company name as given in the input DataFrame."),
    ("cik", "id", "10-digit SEC Central Index Key."),
    ("tickers", "id", "Current ticker(s) from SEC submissions."),
    ("sic_code", "reported", "SIC code from SEC submissions API."),
    ("sic_description", "reported", "SIC industry description from SEC submissions API."),
    ("business_description", "extracted", "First paragraph of the 'Overview' in the IPO prospectus summary."),
    ("ipo_date", "derived", "First trading day: next NYSE trading day after the pricing date (see ipo_date_method)."),
    ("ipo_pricing_date", "extracted", "Pricing date = date on final prospectus cover (or SEC EFFECT notice date)."),
    ("ipo_date_method", "quality", "How ipo_date was determined and cross-checked."),
    ("ipo_offer_price", "extracted", "IPO offer price per share (or per ADS, see ipo_price_unit) from the final prospectus."),
    ("ipo_price_unit", "extracted", "'share' or 'ADS'."),
    ("ads_ratio", "extracted", "Ordinary shares represented by one ADS (ADS offerings only)."),
    ("ipo_shares_offered", "extracted", "Base shares offered in the IPO (primary + secondary, excluding over-allotment)."),
    ("ipo_shares_offered_primary", "extracted", "Shares offered by the company."),
    ("ipo_shares_offered_secondary", "extracted", "Shares offered by selling stockholders (base deal)."),
    ("ipo_overallotment_shares", "extracted", "Underwriters' over-allotment (greenshoe) option shares."),
    ("shares_outstanding_post_ipo", "extracted", "Total shares outstanding immediately after the IPO (all classes) per prospectus."),
    ("ipo_market_cap", "derived", "shares_outstanding_post_ipo x ipo_offer_price (ADS-adjusted), in offer currency (USD)."),
    ("ipo_gross_proceeds", "derived", "ipo_shares_offered x ipo_offer_price (base deal)."),
    ("ipo_registration_form", "reported", "Registration statement form (S-1, F-1, ...)."),
    ("ipo_registration_file_number", "reported", "SEC file number of the IPO registration."),
    ("employee_count", "extracted", "Employee count disclosed at/before the IPO."),
    ("employee_reporting_date", "extracted", "'As of' date of the employee count."),
    ("employee_count_basis", "extracted", "Qualifier of the count (full-time, total, ...)."),
    ("employee_source_filing", "quality", "Filing the employee count was taken from."),
    ("employee_source_url", "quality", "URL of that filing document."),
    ("fiscal_year", "derived", "Calendar year in which the pre-IPO fiscal year ended."),
    ("fiscal_period_start", "reported", "Start of the last fiscal year ending before the IPO."),
    ("fiscal_period_end", "reported", "End of the last fiscal year ending before the IPO."),
    ("financial_currency", "reported", "XBRL unit of the financial values (reporting currency, full units)."),
    ("revenue", "reported", "Annual revenue (XBRL)."),
    ("net_income", "reported", "Annual net income / (loss) (XBRL)."),
    ("operating_income", "reported", "Annual operating income / (loss) (XBRL)."),
    ("depreciation_amortization", "reported", "Annual D&A (XBRL; may be calculated from components - see metric_sources)."),
    ("total_assets", "reported", "Total assets at fiscal year end (XBRL)."),
    ("cash_and_equivalents", "reported", "Cash and cash equivalents at fiscal year end (XBRL)."),
    ("total_debt", "reported", "Total debt at fiscal year end (XBRL; may be sum of components)."),
    ("prior_fiscal_period_end", "reported", "End of the preceding fiscal year."),
    ("prior_revenue", "reported", "Revenue of the preceding fiscal year."),
    ("prior_net_income", "reported", "Net income of the preceding fiscal year."),
    ("revenue_growth_yoy", "derived", "revenue / prior_revenue - 1 (decimal fraction)."),
    ("net_income_growth_yoy", "derived", "Net income growth; null when prior-year net income <= 0 (not meaningful)."),
    ("net_profit_margin", "derived", "net_income / revenue (decimal fraction)."),
    ("operating_margin", "derived", "operating_income / revenue (decimal fraction)."),
    ("da_to_revenue", "derived", "depreciation_amortization / revenue (decimal fraction)."),
    ("price_to_sales", "derived", "ipo_market_cap / revenue; only when financial_currency is USD."),
    ("enterprise_value", "derived", "ipo_market_cap + total_debt - cash (pre-IPO balance sheet, excludes IPO proceeds); USD only."),
    ("financial_filing_type", "quality", "Form of the filing the revenue figure was taken from."),
    ("financial_filing_date", "quality", "Filing date of that filing."),
    ("financial_concepts", "quality", "XBRL concepts used per metric."),
    ("ipo_source_filing", "quality", "Final prospectus used (form, accession, filing date)."),
    ("ipo_source_url", "quality", "URL of the final prospectus document."),
    ("financial_source_url", "quality", "SEC Company Facts API URL."),
    ("data_completeness", "quality", "Share of core fields populated (0-1)."),
    ("needs_manual_review", "quality", "True when any review flag was raised."),
    ("review_flags", "quality", "Issues that should be checked manually."),
    ("extraction_notes", "quality", "All notes, fallbacks and assumptions."),
]
OUTPUT_COLUMNS = [c for c, _, _ in COLUMN_SPEC]
CORE_FIELDS = [
    "sic_code", "ipo_date", "ipo_offer_price", "ipo_shares_offered", "shares_outstanding_post_ipo",
    "employee_count", "revenue", "net_income", "operating_income", "depreciation_amortization", "total_assets",
]
PCT_COLUMNS = ["revenue_growth_yoy", "net_income_growth_yoy", "net_profit_margin", "operating_margin", "da_to_revenue"]


def _add(notes: Notes, items: Iterable[tuple[str, bool]]) -> None:
    for msg, review in items:
        notes.add(msg, review)


def _filing_label(f: edgar.Filing) -> str:
    return f"{f.form} {f.accession} filed {f.filing_date}"


# ---------------------------------------------------------------------------
def _employees(client, cfg, filings, ipo_doc, ipo_filing, ipo_date, notes) -> dict:
    out = {k: None for k in ("employee_count", "employee_reporting_date", "employee_count_basis",
                             "employee_source_filing", "employee_source_url")}
    cutoff = ipo_date or (ipo_filing.filing_date if ipo_filing else None)

    def record(ec, filing, url, label_extra=""):
        out.update(
            employee_count=ec.count, employee_reporting_date=ec.as_of, employee_count_basis=ec.basis,
            employee_source_filing=_filing_label(filing) + label_extra, employee_source_url=url,
        )
        if ec.as_of is None:
            notes.add("Employee count has no explicit 'as of' date in the source.", True)
        if ec.ambiguous:
            notes.add(f"Several employee counts at {ec.as_of}: {ec.alternatives}; chose {ec.count:,} ({ec.basis}).", True)
        notes.source("employee_count", ec.count, "extracted", form=filing.form, filed=filing.filing_date,
                     accession=filing.accession, url=url, period_end=ec.as_of, note=ec.snippet[:300])

    if ipo_doc is not None:
        ec = employees.extract_employee_count(ipo_doc.flat, cutoff)
        if ec:
            record(ec, ipo_filing, ipo_doc.url)
            return out
        notes.add("No employee count found in the IPO prospectus.")

    # latest annual report filed before the IPO
    before = [f for f in filings if f.base_form in ("10-K", "20-F", "40-F", "10-K405", "10-KSB")
              and cutoff and f.filing_date < cutoff]
    candidates = [(f, "") for f in reversed(before[-1:])]
    if cfg.allow_post_ipo_employee_fallback and cutoff:
        after = [f for f in filings if f.base_form in ("10-K", "20-F", "40-F") and f.filing_date >= cutoff]
        candidates += [(f, " [POST-IPO FALLBACK]") for f in after[:1]]
    for f, tag in candidates:
        try:
            doc = edgar.fetch_document(client, f)
        except SECRequestError:
            continue
        ec = employees.extract_employee_count(doc.flat, None)
        if ec:
            record(ec, f, doc.url, tag)
            if tag:
                notes.add(f"Employee count taken from the first post-IPO annual report ({f.form} filed {f.filing_date}), "
                          "not from a pre-IPO source.", True)
            else:
                notes.add(f"Employee count taken from pre-IPO annual report {f.form} filed {f.filing_date}.")
            return out
    notes.add("Employee count not found.", True)
    return out


def scrape_company(
    cik,
    company_name: str | None = None,
    *,
    client: SECClient,
    config: ScraperConfig | None = None,
    ipo_date_override: date | None = None,
) -> tuple[dict, list[dict]]:
    """Scrape one company. Returns (row, source_records)."""
    cfg = config or client.config
    notes = Notes()
    cik10 = edgar.normalize_cik(cik)
    row: dict = {c: None for c in OUTPUT_COLUMNS}
    row.update(cik=cik10, input_company=company_name)

    # --- company metadata -------------------------------------------------
    subs = edgar.get_submissions(client, cik10)
    meta = edgar.company_metadata(subs)
    row.update({k: meta[k] for k in ("company_name", "tickers", "sic_code", "sic_description")})
    sub_url = edgar.SUBMISSIONS_URL.format(cik10=cik10)
    notes.source("sic_code", meta["sic_code"], "reported", url=sub_url, note=meta["sic_description"])
    if not meta["sic_code"]:
        notes.add("No SIC code in SEC submissions.", True)
    filings = edgar.get_all_filings(client, cik10, subs)

    # --- IPO filings and prospectus ----------------------------------------
    ipof = ipo.find_ipo_filings(filings)
    _add(notes, ipof.notes)
    doc = None
    pdata = None
    if ipof.registration:
        row["ipo_registration_form"] = ipof.registration.form
        row["ipo_registration_file_number"] = ipof.file_number
    if ipof.prospectus:
        row["ipo_source_filing"] = _filing_label(ipof.prospectus)
        try:
            doc = edgar.fetch_document(client, ipof.prospectus)
        except SECRequestError as exc:
            notes.add(f"Could not download prospectus: {exc}", True)
        if doc is not None:
            row["ipo_source_url"] = doc.url
            pdata = ipo.parse_prospectus(doc)
            _add(notes, pdata.notes)
            row.update(
                business_description=pdata.business_description,
                ipo_offer_price=pdata.offer_price,
                ipo_price_unit=pdata.price_unit,
                ads_ratio=pdata.ads_ratio,
                ipo_shares_offered=pdata.shares_offered_total,
                ipo_shares_offered_primary=pdata.shares_offered_company,
                ipo_shares_offered_secondary=pdata.shares_offered_selling,
                ipo_overallotment_shares=pdata.overallotment_shares,
                shares_outstanding_post_ipo=pdata.shares_outstanding_after,
            )
            for fld in ("ipo_offer_price", "ipo_shares_offered", "shares_outstanding_post_ipo",
                        "ipo_overallotment_shares", "business_description"):
                if row[fld] is not None:
                    notes.source(fld, row[fld], "extracted", form=ipof.prospectus.form,
                                 filed=ipof.prospectus.filing_date, accession=ipof.prospectus.accession, url=doc.url)
            if pdata.price_unit == "ADS" and not pdata.ads_ratio:
                notes.add("ADS offering but ADS-to-share ratio not found; market cap not computed.", True)
    if not row["business_description"]:
        notes.add("Business description not found.")

    # --- IPO date ----------------------------------------------------------
    ipo_dt, pricing, method, n = ipo.determine_ipo_date(
        ipof.prospectus, ipof.effect, pdata.prospectus_date if pdata else None,
        direct_listing=bool(pdata and pdata.is_direct_listing),
    )
    _add(notes, n)
    if ipo_date_override is not None:
        if ipo_dt and ipo_dt != ipo_date_override:
            notes.add(f"User-supplied IPO date {ipo_date_override} overrides derived date {ipo_dt}.")
        ipo_dt, method = ipo_date_override, "user supplied"
    row.update(ipo_date=ipo_dt, ipo_pricing_date=pricing, ipo_date_method=method)
    if ipo_dt:
        notes.source("ipo_date", ipo_dt, "derived", url=row["ipo_source_url"], note=method)

    # --- employees -----------------------------------------------------------
    row.update(_employees(client, cfg, filings, doc, ipof.prospectus, ipo_dt, notes))

    # --- financials ----------------------------------------------------------
    cf = edgar.get_companyfacts(client, cik10)
    row["financial_source_url"] = edgar.COMPANYFACTS_URL.format(cik10=cik10) if cf else None
    fin = financials.get_pre_ipo_financials(client, cf, ipo_dt, filings, cfg.use_instance_fallback)
    _add(notes, fin.notes)
    row.update(fiscal_year=fin.fiscal_year, fiscal_period_start=fin.period_start,
               fiscal_period_end=fin.period_end, financial_currency=fin.currency)
    col_map = {"cash": "cash_and_equivalents"}
    concepts_used = []
    for m, mv in fin.current.items():
        row[col_map.get(m, m)] = mv.value
        if mv.value is not None:
            concepts_used.append(f"{m}={mv.concept}" + ("" if mv.method == "reported" else f" ({mv.method})"))
            notes.source(col_map.get(m, m), mv.value, "reported" if mv.method == "reported" else mv.method,
                         taxonomy=mv.taxonomy, concept=mv.concept, unit=mv.unit, period_start=mv.period_start,
                         period_end=mv.period_end, fiscal_year=fin.fiscal_year, form=mv.form, filed=mv.filed,
                         accession=mv.accession,
                         url=f"{edgar.ARCHIVE_BASE}/{int(cik10)}/{(mv.accession or '').replace('-', '')}/")
        elif m in ("revenue", "net_income", "operating_income", "depreciation_amortization", "total_assets") and fin.period_end:
            notes.add(f"{m} not found in XBRL for FY ending {fin.period_end}.", m != "depreciation_amortization")
    for m, mv in fin.prior.items():
        row[f"prior_{m}"] = mv.value
        if mv.value is not None:
            row["prior_fiscal_period_end"] = mv.period_end
            notes.source(f"prior_{m}", mv.value, "reported", taxonomy=mv.taxonomy, concept=mv.concept, unit=mv.unit,
                         period_start=mv.period_start, period_end=mv.period_end, form=mv.form, filed=mv.filed,
                         accession=mv.accession)
    row["financial_concepts"] = "; ".join(concepts_used) or None
    rev = fin.current.get("revenue")
    if rev and rev.value is not None:
        row["financial_filing_type"], row["financial_filing_date"] = rev.form, rev.filed
    else:
        firsts = [mv for mv in fin.current.values() if mv.value is not None]
        if firsts:
            row["financial_filing_type"], row["financial_filing_date"] = firsts[0].form, firsts[0].filed

    # --- derived metrics -------------------------------------------------------
    row["ipo_market_cap"] = metrics.market_cap(row["shares_outstanding_post_ipo"], row["ipo_offer_price"],
                                               row["ads_ratio"], row["ipo_price_unit"])
    if row["ipo_shares_offered"] and row["ipo_offer_price"]:
        row["ipo_gross_proceeds"] = row["ipo_shares_offered"] * row["ipo_offer_price"]
    row["revenue_growth_yoy"] = metrics.growth(row["revenue"], row["prior_revenue"])
    row["net_income_growth_yoy"] = metrics.growth(row["net_income"], row["prior_net_income"])
    if row["prior_net_income"] is not None and row["prior_net_income"] <= 0:
        notes.add("Net income growth not meaningful (prior-year net income <= 0).")
    row["net_profit_margin"] = metrics.safe_div(row["net_income"], row["revenue"])
    row["operating_margin"] = metrics.safe_div(row["operating_income"], row["revenue"])
    row["da_to_revenue"] = metrics.safe_div(row["depreciation_amortization"], row["revenue"])
    usd = fin.currency == "USD"
    if row["ipo_market_cap"] is not None and row["revenue"] and not usd:
        notes.add(f"P/S and EV not computed: financials are in {fin.currency}, offer price in USD (no FX conversion).")
    if usd:
        row["price_to_sales"] = metrics.safe_div(row["ipo_market_cap"], row["revenue"])
        row["enterprise_value"] = metrics.enterprise_value(row["ipo_market_cap"], row["total_debt"],
                                                           row["cash_and_equivalents"])
        if row["enterprise_value"] is not None:
            notes.add("Enterprise value uses the pre-IPO fiscal-year-end balance sheet (IPO proceeds not included).")
    if row["ipo_offer_price"] is not None and row["ipo_price_unit"] != "ADS":
        if row["ipo_offer_price"] < 1:
            notes.add("Offer price below $1 - verify.", True)
    for fld in ("ipo_market_cap", "price_to_sales", "revenue_growth_yoy", "net_profit_margin", "enterprise_value"):
        if row.get(fld) is not None:
            notes.source(fld, row[fld], "derived")

    # --- quality ---------------------------------------------------------------
    filled = sum(row[c] is not None for c in CORE_FIELDS)
    row["data_completeness"] = round(filled / len(CORE_FIELDS), 2)
    row["needs_manual_review"] = bool(notes.review)
    row["review_flags"] = " | ".join(notes.review) or None
    row["extraction_notes"] = " | ".join(notes.notes) or None

    for s in notes.sources:
        s.update(cik=cik10, company_name=row["company_name"])
    return row, notes.sources


# ---------------------------------------------------------------------------
def _parse_override(v) -> date | None:
    if v is None or (isinstance(v, float) and pd.isna(v)) or v is pd.NaT or v == "":
        return None
    try:
        return pd.Timestamp(v).date()
    except (ValueError, TypeError):
        return None


def scrape_ipo_data(
    companies,
    *,
    cik_column: str = "cik",
    name_column: str = "company",
    ipo_date_column: str = "ipo_date",
    config: ScraperConfig | None = None,
    client: SECClient | None = None,
    return_sources: bool = False,
    show_progress: bool = True,
):
    """Scrape IPO data for one CIK or a DataFrame of companies.

    Parameters
    ----------
    companies : str | int | list | pandas.DataFrame
        A single CIK, a list of CIKs, or a DataFrame with a ``cik`` column
        (optional ``company`` and ``ipo_date`` override columns).
    return_sources : bool
        If True, also return a long-format DataFrame with the source of every value.

    Returns
    -------
    pandas.DataFrame (one row per company) or (DataFrame, sources DataFrame).
    """
    client = client or SECClient(config)
    cfg = config or client.config
    if isinstance(companies, pd.DataFrame):
        if cik_column not in companies.columns:
            raise ValueError(f"DataFrame must contain a '{cik_column}' column")
        records = [
            (r[cik_column], r.get(name_column), _parse_override(r.get(ipo_date_column)))
            for r in companies.to_dict("records")
        ]
    elif isinstance(companies, (list, tuple, set, pd.Series)):
        records = [(c, None, None) for c in companies]
    else:
        records = [(companies, None, None)]

    rows, sources = [], []
    for i, (cik, name, override) in enumerate(records, 1):
        label = name or cik
        if show_progress:
            print(f"[{i}/{len(records)}] {label} (CIK {cik})", flush=True)
        try:
            row, src = scrape_company(cik, name, client=client, config=cfg, ipo_date_override=override)
        except Exception as exc:  # keep the batch running
            log.debug(traceback.format_exc())
            row = {c: None for c in OUTPUT_COLUMNS}
            try:
                row["cik"] = edgar.normalize_cik(cik)
            except ValueError:
                row["cik"] = str(cik)
            row.update(input_company=name, needs_manual_review=True, data_completeness=0.0,
                       review_flags=f"Scrape failed: {type(exc).__name__}: {exc}",
                       extraction_notes=f"Scrape failed: {type(exc).__name__}: {exc}")
            src = []
        rows.append(row)
        sources.extend(src)

    df = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    for c in ("ipo_date", "ipo_pricing_date", "employee_reporting_date", "fiscal_period_start",
              "fiscal_period_end", "prior_fiscal_period_end", "financial_filing_date"):
        df[c] = pd.to_datetime(df[c], errors="coerce").dt.date
    for c in ("ipo_shares_offered", "ipo_shares_offered_primary", "ipo_shares_offered_secondary",
              "ipo_overallotment_shares", "shares_outstanding_post_ipo", "employee_count", "fiscal_year"):
        df[c] = df[c].astype("Int64")
    src_cols = ["cik", "company_name", "field", "value", "source_type", "taxonomy", "concept", "unit",
                "period_start", "period_end", "fiscal_year", "form", "filed", "accession", "url", "note"]
    sources_df = pd.DataFrame(sources).reindex(columns=src_cols)
    if return_sources:
        return df, sources_df
    return df


def column_guide() -> pd.DataFrame:
    return pd.DataFrame(COLUMN_SPEC, columns=["column", "type", "description"])


def export_results(
    df: pd.DataFrame,
    sources: pd.DataFrame | None = None,
    output_dir: str | Path = "output",
    basename: str = "ipo_data",
) -> dict[str, Path]:
    """Write CSV + Excel (sheets: ipo_data, metric_sources, column_guide)."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {"csv": out / f"{basename}.csv", "xlsx": out / f"{basename}.xlsx"}
    df.to_csv(paths["csv"], index=False)
    if sources is not None:
        paths["sources_csv"] = out / f"{basename}_sources.csv"
        sources.to_csv(paths["sources_csv"], index=False)
    with pd.ExcelWriter(paths["xlsx"], engine="openpyxl") as xw:
        df.to_excel(xw, sheet_name="ipo_data", index=False)
        if sources is not None:
            sources.to_excel(xw, sheet_name="metric_sources", index=False)
        column_guide().to_excel(xw, sheet_name="column_guide", index=False)
        ws = xw.sheets["ipo_data"]
        headers = {cell.value: cell.column_letter for cell in ws[1]}
        money = ["ipo_market_cap", "ipo_gross_proceeds", "revenue", "net_income", "operating_income",
                 "depreciation_amortization", "total_assets", "cash_and_equivalents", "total_debt",
                 "prior_revenue", "prior_net_income", "enterprise_value"]
        counts = ["ipo_shares_offered", "ipo_shares_offered_primary", "ipo_shares_offered_secondary",
                  "ipo_overallotment_shares", "shares_outstanding_post_ipo", "employee_count"]
        for col, fmt in [(c, "0.0%") for c in PCT_COLUMNS] + [(c, "#,##0") for c in money + counts] + \
                        [("price_to_sales", "0.00"), ("ipo_offer_price", "0.00")]:
            letter = headers.get(col)
            if letter:
                for cell in ws[letter][1:]:
                    cell.number_format = fmt
        for letter in headers.values():
            ws.column_dimensions[letter].width = 18
        ws.freeze_panes = "C2"
    return paths
