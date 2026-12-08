"""
The website's numbers -> the model's 60 features (models/hist_gradient_model.joblib).

The website (web/) works in $M, shares in millions, rates as fractions, and sends one
"completed" company per scenario: its own inputs plus the values it derives from them
(operating income, net income, cash from operations...), see web/src/lib/censere/model.ts.
The model wants the training columns in $, built as in the team's scraper/add_feature.py.

to_features() returns all 60 columns, in five groups:
  1. from the website's inputs (revenue, costs, balance sheet, SBC, intangibles, SIC...)
  2. year-on-year changes, from the website's "Prior" column (NaN when it is incomplete)
  3. market conditions (FRED), the same for every company: MARKET below
  4. unknown for a new company (ARR, history length): NaN, the model's imputer fills the training median
  5. empty in the training data (TAM, customers, funding...): the model never uses them; NaN too
NaN always means "the model takes its typical value". ev_to_ebitda and
latest_funding_valuation contain the answer, so they are never filled.
"""
import math

M = 1e6

# A typical SIC code for each industry group of preproc/parameters/parameters.py INDUSTRIES.
# The model was trained on SIC codes, the website asks for the industry group.
INDUSTRY_SIC = {
    "software": 7372,         # prepackaged software
    "tech_hardware": 3674,    # semiconductors
    "pharma_biotech": 2834,   # pharmaceutical preparations
    "healthcare": 3841,       # surgical and medical instruments
    "banks": 6022,            # state commercial banks
    "insurance": 6331,        # fire, marine and casualty insurance
    "real_estate": 6798,      # REITs
    "other_finance": 6211,    # security brokers and dealers
    "energy": 1311,           # crude petroleum and natural gas
    "utilities": 4911,        # electric services
    "telecom_media": 4813,    # telephone communications
    "consumer": 5331,         # variety stores
    "industrials": 3559,      # special industry machinery
    "other": 8742,            # management consulting
}

# Market conditions when the website values a company (FRED series, as in add_feature.py).
# Update these before a demo: https://fred.stlouisfed.org/series/<DGS10|VIXCLS|SP500|FEDFUNDS>
MARKET_AS_OF = "2026-12-07"
MARKET = {
    "dgs10": 5.01,          # 10-year Treasury yield, %             (DGS10, 2026-12-04)
    "vix": 21.67,           # VIX volatility index                   (VIXCLS, 2026-12-04)
    "sp500": 7222.54,       # S&P 500 level                          (SP500, 2026-12-07)
    "sp500_ret_1y": 0.0533, # S&P 500 return over 252 trading days   (7222.54 / 6857.12 - 1)
    "fedfunds": 3.88,       # Fed funds rate, %                      (FEDFUNDS, 2026-11)
}

# Group 5: zero or empty for every training company, so the trees never split on them.
NOT_IN_TRAINING = [
    "ebitda", "ebitda_margin", "current_ratio", "employee_growth", "company_age_years",
    "customer_growth", "customer_retention", "tam", "industry_growth_rate", "market_share",
    "market_share_growth", "competitor_revenue", "geographic_market_exposure", "total_funding_raised",
]
# Contain the valuation itself (leakage): never filled.
LEAKAGE = ["ev_to_ebitda", "latest_funding_valuation"]
NAN = math.nan


def _ratio(a: float, b: float) -> float:
    return a / b if b else NAN


def _change(now: float, prev: float | None) -> float:
    """(now - prev) / |prev|, as add_feature.py's *_chg columns; NaN without a prior value."""
    if prev is None or prev == 0:
        return NAN
    return (now - prev) / abs(prev)


def _money(x: dict, key: str) -> float:
    """An optional $M input in $, NaN when unknown."""
    v = x.get(key)
    return NAN if v is None else v * M


def to_features(x: dict) -> dict:
    """One completed company from the website ($M) -> the model's 60 features ($, fractions)."""
    revenue = x["revenue"] * M
    gross_profit = (x["revenue"] - x["cost_of_sales"]) * M
    net_income = x["net_income"] * M
    equity = x["equity"] * M
    total_assets = x["total_assets"] * M
    debt = x["debt"] * M
    goodwill = x.get("goodwill", 0) * M
    sbc = _money(x, "sbc")
    intangibles = _money(x, "intangibles")
    employees = x.get("employees") or NAN
    customers = x.get("customer_count")
    prev = lambda k: None if x.get(k) is None else x[k] * M  # noqa: E731
    growth = _change(x["revenue"], x["revenue_prev"])

    features = {
        # 1. From the website's inputs
        "annual_revenue": revenue,
        "revenue_growth": growth,
        "gross_profit": gross_profit,
        "gross_profit_margin": _ratio(gross_profit, revenue),
        "operating_income": x["operating_income"] * M,
        "net_income": net_income,
        "free_cash_flow": (x["cfo"] - x["capex"]) * M,
        "operating_cash_flow": x["cfo"] * M,
        "total_assets": total_assets,
        "total_liabilities": x["total_liabilities"] * M,
        "total_debt": debt,
        "cash_and_equivalents": x["cash"] * M,
        "shareholders_equity": equity,
        "debt_to_equity": _ratio(debt, equity),
        "return_on_assets": _ratio(net_income, total_assets),
        "return_on_equity": _ratio(net_income, equity),
        "capex": x["capex"] * M,
        "employee_count": employees,
        "revenue_per_employee": revenue / employees,
        # customer_count is 0 for every training company: the model ignores it for now.
        "customer_count": NAN if customers is None else customers,
        "sic": x.get("sic") or INDUSTRY_SIC.get(x.get("industry", ""), INDUSTRY_SIC["other"]),
        "rd_expense": x["rnd"] * M,
        "sga_expense": x["opex"] * M,
        "interest_expense": x["interest"] * M,
        "sbc": sbc,
        "goodwill": goodwill,
        "intangibles": intangibles,
        "rd_to_rev": _ratio(x["rnd"] * M, revenue),
        "sga_to_rev": _ratio(x["opex"] * M, revenue),
        "sbc_to_rev": _ratio(sbc, revenue),
        "goodwill_to_assets": _ratio(goodwill, total_assets),
        "intangibles_to_assets": _ratio(intangibles, total_assets),
        "interest_to_debt": x["interest_rate"] if debt else NAN,
        # 2. Year-on-year changes (the website's "Prior" column)
        "annual_revenue_chg": growth,
        "total_assets_chg": _change(total_assets, prev("total_assets_prev")),
        "net_income_chg": _change(net_income, prev("net_income_prev")),
        "shareholders_equity_chg": _change(equity, prev("equity_prev")),
        # 3. Market conditions
        **MARKET,
        # 4. Unknown for a new company
        "arr": NAN,           # recurring revenue: not defined in the team's scraper
        "n_snapshots": NAN,   # how many earlier yearly snapshots the dataset had of the company
    }
    # 5. Never used by the model, and the leakage columns
    features.update({k: NAN for k in NOT_IN_TRAINING + LEAKAGE})
    return features
