# SEC EDGAR IPO Data Scraper

This tool takes one or more company CIKs. For each company it finds the IPO, parses the final prospectus and pulls the last pre-IPO fiscal year of financials from SEC XBRL. It returns **one row per company** with IPO terms, headcount, financials and derived ratios. Every value can be traced to its source, and anything uncertain is flagged for manual review.

It only uses official SEC sources: EDGAR Archives, the Submissions API, the Company Facts API and XBRL instance documents.

---

## 1. Setup

```bash
cd "LW - IPO tool"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The SEC requires a User-Agent that includes contact details:

```bash
export SEC_USER_AGENT="Your Name your.email@domain.com"
```

You can also pass it in code with `ScraperConfig(user_agent="...")`, or on the command line with `--user-agent`.

## 2. How to run

**Python (DataFrame input)**

```python
import pandas as pd
from ipo_scraper import ScraperConfig, scrape_ipo_data, export_results

companies = pd.DataFrame({
    "company": ["Facebook", "Snowflake"],
    "cik": ["0001326801", "0001640147"],
    # optional: "ipo_date": [...]  -> overrides the derived IPO date
})

cfg = ScraperConfig()                      # reads SEC_USER_AGENT
results = scrape_ipo_data(companies, config=cfg)

# with full source traceability
results, sources = scrape_ipo_data(companies, config=cfg, return_sources=True)
export_results(results, sources, output_dir="output", basename="ipo_data")
```

**Single CIK**

```python
row = scrape_ipo_data("1326801", config=cfg)     # str/int CIK, with or without zero padding
```

You can also pass a plain list of CIKs.

**Sample run (8 companies, with edge cases)**

```bash
python run_example.py
```

**Command line**

```bash
python -m ipo_scraper --cik 1326801 --cik 1640147 --out output
python -m ipo_scraper --input companies.csv --out output     # needs a 'cik' column; 'company' and 'ipo_date' optional
```

**Tests** (offline, no network): `python -m pytest -q`

## 3. Output

`export_results` writes these files:

| File | Content |
|---|---|
| `ipo_data.csv` | One row per company (the main dataset) |
| `ipo_data_sources.csv` | Long format: one row per extracted value, with source type, XBRL concept, period, form, filing date, accession and URL |
| `ipo_data.xlsx` | Sheets `ipo_data`, `metric_sources` and `column_guide` (each column's meaning and whether it is *reported*, *extracted* or *derived*). Percentages and amounts are pre-formatted. |

Main column groups:

* **Identification:** `company_name`, `cik`, `tickers`, `sic_code`, `sic_description`, `business_description`
* **IPO:** `ipo_date`, `ipo_pricing_date`, `ipo_date_method`, `ipo_offer_price`, `ipo_price_unit`, `ads_ratio`, `ipo_shares_offered` (with primary/secondary split), `ipo_overallotment_shares`, `shares_outstanding_post_ipo`, `ipo_market_cap`, `ipo_gross_proceeds`, `ipo_registration_form`, `ipo_registration_file_number`
* **Employees:** `employee_count`, `employee_reporting_date`, `employee_count_basis`, `employee_source_filing`, `employee_source_url`
* **Financials** (last FY ending before the IPO): `fiscal_year`, `fiscal_period_start/end`, `financial_currency`, `revenue`, `net_income`, `operating_income`, `depreciation_amortization`, `total_assets`, `cash_and_equivalents`, `total_debt`, `prior_*`
* **Derived:** `revenue_growth_yoy`, `net_income_growth_yoy`, `net_profit_margin`, `operating_margin`, `da_to_revenue`, `price_to_sales`, `enterprise_value`. All ratios are **decimal fractions**: 0.25 means 25%.
* **Quality:** `financial_filing_type/date`, `financial_concepts`, `ipo_source_filing`, `ipo_source_url`, `financial_source_url`, `data_completeness`, `needs_manual_review`, `review_flags`, `extraction_notes`

Missing values are null (NaN/`<NA>`) and are never zero-filled. A reported zero, such as Rivian's 2020 revenue, stays `0`.

## 4. Extraction logic

### 4.1 IPO filings (`ipo.find_ipo_filings`)
1. The scraper loads the company's full filing history from the Submissions API, including the older paginated files.
2. It collects the registration statements (S-1, F-1, SB-2, S-11, S-18 and their amendments) and groups them by **SEC file number** (`333-xxxxx`).
3. Taking the oldest registration first, it looks for a final prospectus filed under the same file number. It prefers **424B4**, then 424B1, then 424B3. A 424B3 is flagged.
4. If no file number matches, it falls back to the first 424B4/424B1 filed within 3 years of the first registration. This is flagged.
5. **Sanity checks:**
   * If the company filed 10-K/10-Q/20-F reports before the registration, it may already have been public, so the result is flagged.
   * A registration with no final prospectus means a withdrawn IPO (an `RW` filing exists) or another listing route. This is flagged.

### 4.2 Prospectus parsing (`ipo.parse_prospectus`)
The scraper converts the 424B4 to text, keeping table rows on one line, and searches it with targeted patterns:

| Field | Where it comes from |
|---|---|
| **Offer price** | The cover sentence "*initial public offering price is $X per share*", the cover pricing table, or the older "*Price to Public*" style. Sensitivity text ("assumed", "midpoint", "increase/decrease") is ignored. If the cover shows several different prices, this is flagged. |
| **Shares offered** | "*[Issuer] is offering N shares*" plus "*selling stockholders are offering M shares*", cross-checked against the cover headline "*N Shares*". Greenshoe-only secondary shares ("*if and to the extent the underwriters exercise their option*") are excluded. The over-allotment option is reported separately. |
| **Shares outstanding after the IPO** | "*… to be outstanding after this offering N shares*" in *The Offering* summary. A "Total …" line wins. Otherwise the per-class counts (Class A/B/C/H) are summed, and this is flagged. ADS counts are skipped in favour of underlying ordinary shares. |
| **ADS offerings** | `ipo_price_unit = "ADS"`, and the ratio comes from "*each ADS represents N ordinary shares*". Market cap = shares ÷ ratio × ADS price. If the ratio is missing, the market cap is left null and flagged. |
| **Direct listings** (e.g. Spotify) | Detected and flagged. There is no offer price and no shares offered. |
| **Business description** | The first paragraph(s) of the *Overview* section in the prospectus summary. |

### 4.3 IPO date (`ipo.determine_ipo_date`)
The IPO date is the **first trading day**, not the S-1 filing date. US IPOs are priced after the market closes on the pricing date and start trading the next trading day.

* **Pricing date:** the date on the prospectus cover. If that is missing, the SEC `EFFECT` notice for the same file number is used.
* **`ipo_date`:** the next NYSE trading day after the pricing date. The built-in calendar covers weekends, NYSE holidays and special closures.
* **Cross-check:** the result is compared with the 424B filing date, which is normally the first trading day or shortly after. `ipo_date_method` records which method was used.
* **Fallbacks:** if no pricing date exists, the 424B filing date is used and flagged. For direct listings, the 424B filing date is used.
* **Override:** an `ipo_date` column in the input overrides the derived date.

### 4.4 Employees (`employees.extract_employee_count`)
Sources, in order of priority:
1. The IPO prospectus.
2. The latest 10-K/20-F filed before the IPO.
3. *(Optional, flagged `[POST-IPO FALLBACK]`)* The first annual report after the IPO.

Recognised phrasings:
* "*As of DATE, we had N employees*"
* "*we had N employees as of DATE*"
* "*As of DATE1, DATE2 and DATE3 we had N1, N2 and N3 employees, respectively*"
* "*at the end of the first quarter of YYYY*"

Selection rules:
* The most recent date on or before the IPO wins.
* Department subsets are ignored (e.g. "*384 employees in our R&D organization*").
* If several counts share the same date, the largest (company-wide) one is taken and the choice is flagged.

The basis (full-time, annual average, …) and the source sentence are stored.

### 4.5 Financials (`financials.get_pre_ipo_financials`)
1. **Fiscal year:** the latest *annual* period (350–380 days, which covers 52/53-week years) that **ends before the IPO date**. It is found from revenue, net income and operating-income facts in annual or registration filings. If the year ended less than 75 days before the IPO, it is flagged, because the prospectus may not have contained audited figures for that year.
2. **Concepts:** each metric has an ordered list of US-GAAP and IFRS concepts (see `financials.CONCEPTS`), for example:
   * Revenue: `Revenues` → `RevenueFromContractWithCustomerExcludingAssessedTax` → `SalesRevenueNet` → … → `ifrs-full:Revenue`
   * Net income: `NetIncomeLoss` → `ProfitLoss` (flagged as including NCI) → IFRS equivalents
   * D&A: `DepreciationDepletionAndAmortization` → `DepreciationAndAmortization` → … → `Depreciation + AmortizationOfIntangibleAssets` (calculated). `Depreciation` alone is used only if nothing else is tagged, and this is flagged.

   Company Facts only contains **non-dimensional facts**, so values are consolidated totals rather than segments.
3. **Period matching:** duration facts must match the exact fiscal period (start ± 7 days, same end), so quarterly and YTD values can never mix with annual ones. Balance-sheet items must be *instant* facts at the fiscal year end.
4. **Restatements:** when several filings report a value for the same period, the scraper uses the earliest annual report (10-K/20-F/40-F, then S-1/F-1). It notes when the values differ and flags differences above 1%.
5. **Currency:** values keep the XBRL unit (e.g. USD, CNY, EUR) and are reported in full units, not thousands. P/S and EV are only computed when the financials are in USD, because no FX conversion is done.
6. **XBRL instance fallback:** for metrics or prior-year values missing from Company Facts, the tool reads the XBRL instance of the first annual reports after the fiscal year (up to three, because a company's first post-IPO 10-K often has no XBRL). Standard concepts are preferred. **Company-specific extension concepts** (e.g. `abc:TotalNetRevenues`) are only used when they give exactly one unambiguous value, and they are always flagged.
7. **Prior year:** the scraper uses the same concept as the current year where possible, for consistent YoY growth. A concept change is flagged.

### 4.6 Derived metrics (`metrics.py`)
* `revenue_growth_yoy = revenue / prior_revenue − 1`
* `net_income_growth_yoy`: only when the prior year's net income is greater than 0, otherwise null ("not meaningful")
* Margins: `net_income / revenue`, `operating_income / revenue`, `D&A / revenue`
* `ipo_market_cap = shares_outstanding_post_ipo × offer price` (ADS-adjusted)
* `price_to_sales = ipo_market_cap / revenue`
* `enterprise_value = market cap + total debt − cash`. It is computed only when debt and cash are both available. It uses the **pre-IPO** balance sheet, so IPO proceeds are not included (this is noted).

Any missing input → null.

### 4.7 SIC / sector
`sic_code` and `sic_description` come from the Submissions API. They reflect the company's **current** SEC classification.

## 5. Rate limits, caching, robustness
* There is one global throttle, set to 8 requests/s by default (the SEC limit is 10/s).
* Retries use exponential back-off on 403/429/5xx and honour `Retry-After`.
* Responses are cached on disk in `.sec_cache/`:
  * Archive documents are immutable and kept forever.
  * `data.sec.gov` JSON is refreshed after 24 h (`api_cache_ttl_hours`).
  * Delete the folder to force a full refresh.
* An error for one company does not stop a batch. That row gets `needs_manual_review=True` and the error message.

## 6. Assumptions and limitations
* **IPO date:** it is *derived* (pricing date + 1 trading day), and the 424B filing date is used to check it. Unusual same-day pricing and trading will be off by one day. You can override the date via the input.
* **Pre-XBRL IPOs:** XBRL was phased in during 2009–2011. For IPOs whose pre-IPO fiscal year predates XBRL coverage (e.g. Google 2004), the financials are null and flagged rather than scraped from HTML tables. IPO terms and employees are still extracted from the prospectus.
* **Prior-year comparatives:** a company's first post-IPO 10-K often has no XBRL. Later reports only contain the last 2–3 years, so prior-year figures or the pre-IPO balance sheet can be missing from XBRL (e.g. Airbnb's 2019 total assets). These stay null.
* **Pre-EDGAR IPOs:** IPOs before about 1996 are not on EDGAR. The earliest registration found may then be a follow-on offering, which the "already filing periodic reports" check flags.
* **Prospectus text:** layouts vary. Values that cannot be parsed are left null and flagged; the scraper does not guess them.
* **Multi-class structures:** post-IPO shares outstanding include all classes (e.g. Class B shares that can be exchanged into Class A). This is flagged when the total had to be summed.
* **Fiscal year labels:** `fiscal_year` is the calendar year in which the fiscal year ended. A retailer's year ending January 2020 is labelled 2020.
* **Employee dates:** "end of the Nth quarter of YYYY" is mapped to the calendar quarter end.
* **SIC code:** the current classification, not necessarily the one at the IPO.

## 7. Project layout

```
ipo_scraper/
  config.py        settings (User-Agent, cache, throttling, fallbacks)
  http_client.py   throttled / retrying / caching SEC client
  edgar.py         submissions, filing lists, documents, company facts
  textutil.py      HTML->text, number/date parsing, NYSE trading calendar
  ipo.py           IPO filing identification, prospectus parsing, IPO date
  employees.py     headcount extraction
  financials.py    XBRL concept mapping, fiscal-period selection, instance fallback
  metrics.py       derived metrics
  scraper.py       orchestration, output schema, CSV/Excel export
  __main__.py      command line interface
run_example.py     sample execution with multiple CIKs
tests/             offline unit tests
```
