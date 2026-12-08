"""
Censere API.
Run locally: uv run uvicorn api.main:app --reload
Interactive API documentation: http://localhost:8000/docs
"""
from contextlib import asynccontextmanager
import numpy as np
from fastapi import FastAPI, HTTPException
import pandas as pd
from . import model_loader
from .schemas import HealthResponse, PredictRequest, PredictResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    model_loader.load_model_v2("models/model.joblib")   # Executed once when the server starts.
    yield


app = FastAPI(title="Censere API", version="0.1.0", lifespan=lifespan)


@app.get("/health", response_model=HealthResponse)
def health():
    """Check whether the server is running and the model is loaded.
    Docker will use this endpoint for health checks.
    """
    return HealthResponse(
        status="ok",
        model_loaded=model_loader.is_loaded(),
        model_path=str(model_loader.MODEL_PATH),
    )


@app.post("/predict_dont_use", response_model=PredictResponse)
def api_predict(req: PredictRequest):
    """Company features -> valuation."""
    if not model_loader.is_loaded():
        raise HTTPException(503, "Model is not loaded")
    try:
        value = model_loader.predict(req.features)
    except NotImplementedError as e:
        raise HTTPException(501, str(e))  # 501 = Not Implemented
    return PredictResponse(
        valuation_usd=value,
        model_version=model_loader.MODEL_PATH.name
    )


# TODO (later, if needed): /model-info (model features and metrics),
# /scenario, etc.


@app.get('/predict')
def api_predict_2(
    annual_revenue, revenue_growth, gross_profit, gross_profit_margin,
    ebitda, ebitda_margin, operating_income, net_income, free_cash_flow,
    operating_cash_flow, total_assets, total_liabilities, total_debt,
    cash_and_equivalents, shareholders_equity, current_ratio,
    debt_to_equity, return_on_assets, return_on_equity, capex,
    employee_count, employee_growth, revenue_per_employee,
    company_age_years, customer_count, customer_growth,
    customer_retention, arr, tam, industry_growth_rate, market_share,
    market_share_growth, competitor_revenue, geographic_market_exposure,
    total_funding_raised, latest_funding_valuation, ev_to_ebitda, sic,
    annual_revenue_chg, total_assets_chg, net_income_chg,
    shareholders_equity_chg, n_snapshots, dgs10, vix, sp500,
    sp500_ret_1y, fedfunds, rd_expense, sga_expense, interest_expense,
    sbc, goodwill, intangibles, rd_to_rev, sga_to_rev, sbc_to_rev,
    goodwill_to_assets, intangibles_to_assets, interest_to_debt
):
    model = model_loader.load_model_v2('models/hist_gradient_model.joblib')


    columns = [
    "annual_revenue", "revenue_growth", "gross_profit", "gross_profit_margin",
    "ebitda", "ebitda_margin", "operating_income", "net_income",
    "free_cash_flow", "operating_cash_flow", "total_assets",
    "total_liabilities", "total_debt", "cash_and_equivalents",
    "shareholders_equity", "current_ratio", "debt_to_equity",
    "return_on_assets", "return_on_equity", "capex", "employee_count",
    "employee_growth", "revenue_per_employee", "company_age_years",
    "customer_count", "customer_growth", "customer_retention", "arr",
    "tam", "industry_growth_rate", "market_share", "market_share_growth",
    "competitor_revenue", "geographic_market_exposure",
    "total_funding_raised", "latest_funding_valuation", "ev_to_ebitda",
    "sic", "annual_revenue_chg", "total_assets_chg", "net_income_chg",
    "shareholders_equity_chg", "n_snapshots", "dgs10", "vix", "sp500",
    "sp500_ret_1y", "fedfunds", "rd_expense", "sga_expense",
    "interest_expense", "sbc", "goodwill", "intangibles", "rd_to_rev",
    "sga_to_rev", "sbc_to_rev", "goodwill_to_assets",
    "intangibles_to_assets", "interest_to_debt"
]

    X = pd.DataFrame([[
        annual_revenue, revenue_growth, gross_profit, gross_profit_margin,
        ebitda, ebitda_margin, operating_income, net_income, free_cash_flow,
        operating_cash_flow, total_assets, total_liabilities, total_debt,
        cash_and_equivalents, shareholders_equity, current_ratio,
        debt_to_equity, return_on_assets, return_on_equity, capex,
        employee_count, employee_growth, revenue_per_employee,
        company_age_years, customer_count, customer_growth,
        customer_retention, arr, tam, industry_growth_rate, market_share,
        market_share_growth, competitor_revenue, geographic_market_exposure,
        total_funding_raised, latest_funding_valuation, ev_to_ebitda, sic,
        annual_revenue_chg, total_assets_chg, net_income_chg,
        shareholders_equity_chg, n_snapshots, dgs10, vix, sp500,
        sp500_ret_1y, fedfunds, rd_expense, sga_expense, interest_expense,
        sbc, goodwill, intangibles, rd_to_rev, sga_to_rev, sbc_to_rev,
        goodwill_to_assets, intangibles_to_assets, interest_to_debt
    ]], columns=columns)

    y = model.predict(X)

    return {'Preditcion' : str(y)}

    '''X = [annual_revenue, revenue_growth, gross_profit, gross_profit_margin,
        ebitda, ebitda_margin, operating_income, net_income, free_cash_flow,
        operating_cash_flow, total_assets, total_liabilities, total_debt,
        cash_and_equivalents, shareholders_equity, current_ratio,
        debt_to_equity, return_on_assets, return_on_equity, capex,
        employee_count, employee_growth, revenue_per_employee,
        company_age_years, customer_count, customer_growth,
        customer_retention, arr, tam, industry_growth_rate, market_share,
        market_share_growth, competitor_revenue, geographic_market_exposure,
        total_funding_raised, latest_funding_valuation, ev_to_ebitda, sic,
        annual_revenue_chg, total_assets_chg, net_income_chg,
        shareholders_equity_chg, n_snapshots, dgs10, vix, sp500,
        sp500_ret_1y, fedfunds, rd_expense, sga_expense, interest_expense,
        sbc, goodwill, intangibles, rd_to_rev, sga_to_rev, sbc_to_rev,
        goodwill_to_assets, intangibles_to_assets, interest_to_debt]

    #Preproc features
    #Mapping so that when front end gives a request (address url bar) - use req package you have params file and the request will automatically pass this

    X = pd.DataFrame([X])
    print(X)



    y = model.predict(X)
    print('model executed!!!')
    print(y[0][0])

    return {'Preditcion' : str(y)}


#1,2,3,4,5,6,7,8,9,1,2,3,4,5,6,7,8,9,1,2,3,4,5,6
'''
