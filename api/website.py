"""
The website's numbers -> the model's features.

The website (web/) works in $M, shares in millions, rates as fractions, and sends one
"completed" company per scenario: its own inputs plus the values it derives from them
(operating income, net income, cash from operations...), see web/src/lib/censere/model.ts.
The model wants the market-data CSV columns in $ (see api/model_loader.py).

Columns the website doesn't ask for (customer growth, TAM, funding, macro data...)
are left out: the model's imputer fills them with the training median.
Columns that contain the answer (ev_to_ebitda, latest_funding_valuation) are never filled.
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


def _ratio(a: float, b: float) -> float:
    return a / b if b else math.nan


def to_features(x: dict) -> dict:
    """One completed company from the website ($M) -> model features ($, fractions)."""
    revenue = x["revenue"] * M
    gross_profit = (x["revenue"] - x["cost_of_sales"]) * M
    net_income = x["net_income"] * M
    equity = x["equity"] * M
    total_assets = x["total_assets"] * M
    debt = x["debt"] * M
    goodwill = x.get("goodwill", 0) * M
    growth = _ratio(x["revenue"], x["revenue_prev"]) - 1
    features = {
        "annual_revenue": revenue,
        "revenue_growth": growth,
        "annual_revenue_chg": growth,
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
        "rd_expense": x["rnd"] * M,
        "sga_expense": x["opex"] * M,
        "interest_expense": x["interest"] * M,
        "goodwill": goodwill,
        "rd_to_rev": _ratio(x["rnd"] * M, revenue),
        "sga_to_rev": _ratio(x["opex"] * M, revenue),
        "goodwill_to_assets": _ratio(goodwill, total_assets),
        "interest_to_debt": x["interest_rate"] if debt else math.nan,
        "sic": x.get("sic") or INDUSTRY_SIC.get(x.get("industry", ""), INDUSTRY_SIC["other"]),
    }
    employees = x.get("employees")
    if employees:
        features["employee_count"] = employees
        features["revenue_per_employee"] = revenue / employees
    # Note: customer_count is 0 for every company in the training data, so for now
    # the model ignores it; it is sent anyway, ready for a model trained with it.
    if x.get("customer_count") is not None:
        features["customer_count"] = x["customer_count"]
    return features
