import streamlit as st
import joblib
import numpy as np
import pandas as pd

st.title('Censere Prediction v4')

@st.cache_resource
def load_model():
    return joblib.load('models/hist_gradient_model.joblib')

model = load_model()

feature_names = [f'Feature {i}' for i in range (1, 61)]

with st.form('import_form'):
    values = []
    for name in feature_names:
        values.append(st.number_input(name, value=0.0))
    submitted = st.form_submit_button('Predict')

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

if submitted:
    X = pd.DataFrame([values], columns=columns)
    st.write("Input shape:", X.shape)
    st.write(X)

    prediction = model.predict(X)
    st.success(f'Prediction: {prediction[0]}')
