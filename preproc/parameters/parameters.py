"""
Censere · Parameters dictionary (DRAFT v0.2, for team review)

One entry = one column of the final dataset.
The pipeline keeps ONLY the tags listed here; everything else is dropped.

Fields
  label          plain-English meaning
  status         "keep" | "maybe"   (maybe = decide once the target is set)
  statement      "income" | "balance" | "cash_flow" | "shares"
  period         "instant" = snapshot on period end (balance sheet)
                 "annual"  = flow over ~12 months (income, cash flow)
  unit           "USD" | "shares" | "ratio" | "category" (text, one-hot encoded by the model)
  taxonomy       "us-gaap" (default) | "dei" (cover page)
  sectors        where the parameter makes sense: "industrial", "bank", "insurance"
                 (default: all three). Outside these sectors the value is
                 "not applicable", which is different from "missing".
  tags           SEC tag names, in PRIORITY order: the first one found wins
  from_sic       True = filled from the company's SIC code, using INDUSTRIES
  aliases        other column names for the same value in non-SEC tables
                 (e.g. "annual_revenue" in the market-data CSV); read before the tags
  derive         fallback formula when no tag is found (uses other parameters/helpers)
  missing_means  "unknown" (default) | "zero"
                 -> applied later, in the model layer, not in this pipeline
  note           caveats for reviewers

Sectors are assigned per company from its SIC code (see SECTORS).
Which parameters become model features is set in SELECTION; features.py reads it.
Every company gets the general parameters; banks and insurers also get theirs.
"""

VERSION = "0.2"

# How a company is assigned to a sector, from the SIC code in the companies table.
# Note: insurance brokers (SIC 6411) sell policies but carry no risk, so they stay "industrial".
SECTORS = {
    "bank": {"label": "Banks and credit companies", "sic_ranges": [[6000, 6199]]},
    "insurance": {"label": "Insurance companies", "sic_ranges": [[6300, 6399]]},
    "industrial": {"label": "Everything else (industrial, services, tech, retail...)", "sic_ranges": "all other SIC codes"},
}

# Industry groups for the "industry" feature, from the SIC code.
# Finer than SECTORS (which only says which parameters apply). First match wins,
# so the specific ranges come first; "other" takes every SIC code not listed.
INDUSTRIES = {
    "software": {"label": "Software and IT services", "sic_ranges": [[7370, 7379]]},
    "tech_hardware": {"label": "Computers, chips and electronics", "sic_ranges": [[3570, 3579], [3660, 3679]]},
    "pharma_biotech": {"label": "Pharma and biotech", "sic_ranges": [[2830, 2836], [8731, 8731]]},
    "healthcare": {"label": "Medical devices and health services", "sic_ranges": [[3840, 3851], [8000, 8099]]},
    "banks": {"label": "Banks and credit", "sic_ranges": [[6000, 6199]]},
    "insurance": {"label": "Insurance", "sic_ranges": [[6300, 6411]]},
    "real_estate": {"label": "Real estate and REITs", "sic_ranges": [[6500, 6553], [6798, 6798]]},
    "other_finance": {"label": "Brokers, asset managers and holdings", "sic_ranges": [[6200, 6299], [6700, 6799]]},
    "energy": {"label": "Oil, gas and mining", "sic_ranges": [[1000, 1499], [2900, 2999]]},
    "utilities": {"label": "Utilities", "sic_ranges": [[4900, 4999]]},
    "telecom_media": {"label": "Telecom and media", "sic_ranges": [[2700, 2799], [4800, 4899], [7800, 7899]]},
    "consumer": {"label": "Retail, food and consumer", "sic_ranges": [[2000, 2399], [5000, 5999], [7000, 7099]]},
    "industrials": {"label": "Manufacturing, construction and transport",
                    "sic_ranges": [[1500, 1799], [2400, 3999], [4000, 4799]]},
    "other": {"label": "Other services", "sic_ranges": "all other SIC codes"},
}

# Which PARAMETERS become model features. This file is the only place to change it:
# preproc_pipeline.py and pipeline/ read the feature list through preproc/parameters/features.py.
SELECTION = {
    # Statuses that become features. Add "maybe" to try the candidate parameters.
    "status": ["keep"],
    # Drop a selected feature when it is filled in fewer than this share of rows
    # (after missing_means="zero" is applied). None = never drop.
    "min_coverage": 0.7,
}

# General parameters: apply to every company unless "sectors" says otherwise.
PARAMETERS = {

    # ---------------- Income statement (annual) ----------------

    "revenue": {
        "label": "What the company sold in the year",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "aliases": ["annual_revenue"],
        "tags": [
            "Revenues",
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "RevenueFromContractWithCustomerIncludingAssessedTax",
            "SalesRevenueNet",
            "SalesRevenueGoodsNet",
            "SalesRevenueServicesNet",
            "RevenuesNetOfInterestExpense",
        ],
        "note": "Tag names changed with the 2018 accounting standard (ASC 606). Do NOT add RevenueRemainingPerformanceObligation: that is backlog, not revenue. RevenuesNetOfInterestExpense is the bank-style revenue (interest income minus interest expense, plus fees): last resort, mainly for banks. Do NOT use InterestAndDividendIncomeOperating as revenue.",
    },
    "cost_of_revenue": {
        "label": "Cost of producing what was sold",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "sectors": ["industrial"],
        "tags": [
            "CostOfGoodsAndServicesSold",
            "CostOfRevenue",
            "CostOfGoodsSold",
            "CostOfServices",
        ],
        "derive": "revenue - gross_profit",
        "note": "Do NOT add CostsAndExpenses: that is total costs, not cost of goods. Missing for most service firms, banks and insurers. Not applicable to banks and insurers.",
    },
    "sga": {
        "label": "Selling, general and administrative expenses",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "tags": [
            "SellingGeneralAndAdministrativeExpense",
            "GeneralAndAdministrativeExpense",
        ],
        "note": "GeneralAndAdministrativeExpense excludes selling costs; acceptable fallback, slightly lower.",
    },
    "rnd": {
        "label": "Research and development spending",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "tags": [
            "ResearchAndDevelopmentExpense",
        ],
        "missing_means": "zero",
    },
    "operating_income": {
        "label": "Profit from the core business",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "tags": [
            "OperatingIncomeLoss",
        ],
    },
    "interest_expense": {
        "label": "What the company pays on its debt",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "tags": [
            "InterestExpense",
            "InterestExpenseDebt",
            "InterestExpenseNonoperating",
        ],
    },
    "income_tax": {
        "label": "Income taxes for the year",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "tags": [
            "IncomeTaxExpenseBenefit",
            "IncomeTaxExpenseBenefitContinuingOperations",
        ],
    },
    "net_income": {
        "label": "Profit left for shareholders at the end",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "tags": [
            "NetIncomeLoss",
            "ProfitLoss",
        ],
        "note": "ProfitLoss also includes minority shareholders' share; fallback only.",
    },

    # ---------------- Balance sheet (instant) ----------------

    "total_assets": {
        "label": "Everything the company owns (size)",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "tags": [
            "Assets",
        ],
    },
    "cash": {
        "label": "Cash and equivalents on hand",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "aliases": ["cash_and_equivalents"],
        "tags": [
            "CashAndCashEquivalentsAtCarryingValue",
            "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
            "Cash",
        ],
        "note": "The second tag also includes restricted cash; slightly higher, acceptable fallback.",
    },
    "receivables": {
        "label": "Money customers still owe",
        "status": "maybe",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "tags": [
            "AccountsReceivableNetCurrent",
            "AccountsReceivableNet",
        ],
    },
    "inventory": {
        "label": "Goods waiting to be sold",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "sectors": ["industrial"],
        "tags": [
            "InventoryNet",
        ],
        "note": "Missing usually means a service business with no inventory.",
    },
    "ppe_net": {
        "label": "Factories, machines, buildings (after wear)",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "tags": [
            "PropertyPlantAndEquipmentNet",
        ],
    },
    "goodwill": {
        "label": "Premium paid for acquired companies",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "tags": [
            "Goodwill",
        ],
        "missing_means": "zero",
    },
    "current_assets": {
        "label": "Assets that turn into cash within 12 months",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "sectors": ["industrial"],
        "tags": [
            "AssetsCurrent",
        ],
    },
    "current_liabilities": {
        "label": "Bills due within 12 months",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "sectors": ["industrial"],
        "tags": [
            "LiabilitiesCurrent",
        ],
    },
    "total_liabilities": {
        "label": "Everything the company owes",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "tags": [
            "Liabilities",
        ],
        "derive": "liabilities_and_equity - equity_incl_minority",
        "note": "Many companies don't report this total; the formula recovers it.",
    },
    "total_debt": {
        "label": "Loans and bonds (short and long term)",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "tags": [
            "LongTermDebt",
        ],
        "derive": "debt_noncurrent + debt_current",
        "note": "Do NOT add the LongTermDebtMaturities... tags: those are repayment schedules (footnotes), not the debt balance.",
    },
    "stockholders_equity": {
        "label": "Assets minus liabilities, owners' share",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "aliases": ["shareholders_equity"],
        "tags": [
            "StockholdersEquity",
        ],
    },
    "retained_earnings": {
        "label": "Profits kept in the company over the years",
        "status": "maybe",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "tags": [
            "RetainedEarningsAccumulatedDeficit",
        ],
    },
    "lease_liability": {
        "label": "Rent commitments, treated as debt since 2019",
        "status": "maybe",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "tags": [
            "OperatingLeaseLiability",
        ],
        "derive": "lease_current + lease_noncurrent",
        "note": "Only exists from 2019 (ASC 842). Before that, missing means \"not reported\", not zero.",
    },

    # ---------------- Cash flow (annual) ----------------

    "cfo": {
        "label": "Cash generated by the business",
        "status": "keep",
        "statement": "cash_flow",
        "period": "annual",
        "unit": "USD",
        "aliases": ["operating_cash_flow"],
        "tags": [
            "NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
        ],
    },
    "cfi": {
        "label": "Cash spent on (or received from) investments",
        "status": "keep",
        "statement": "cash_flow",
        "period": "annual",
        "unit": "USD",
        "tags": [
            "NetCashProvidedByUsedInInvestingActivities",
            "NetCashProvidedByUsedInInvestingActivitiesContinuingOperations",
        ],
    },
    "cff": {
        "label": "Cash raised from or returned to lenders and shareholders",
        "status": "keep",
        "statement": "cash_flow",
        "period": "annual",
        "unit": "USD",
        "tags": [
            "NetCashProvidedByUsedInFinancingActivities",
            "NetCashProvidedByUsedInFinancingActivitiesContinuingOperations",
        ],
    },
    "capex": {
        "label": "Spending on plants and equipment",
        "status": "keep",
        "statement": "cash_flow",
        "period": "annual",
        "unit": "USD",
        "sectors": ["industrial"],
        "tags": [
            "PaymentsToAcquirePropertyPlantAndEquipment",
            "PaymentsToAcquireProductiveAssets",
        ],
    },
    "d_and_a": {
        "label": "Yearly wear of assets (depreciation and amortization)",
        "status": "keep",
        "statement": "cash_flow",
        "period": "annual",
        "unit": "USD",
        "tags": [
            "DepreciationDepletionAndAmortization",
            "DepreciationAndAmortization",
            "DepreciationAmortizationAndAccretionNet",
            "Depreciation",
        ],
        "note": "Depreciation alone excludes amortization; last resort, value is lower. Do NOT add AmortizationOfIntangibleAssets: it is a component, not a synonym.",
    },
    "dividends_paid": {
        "label": "Cash paid to shareholders as dividends",
        "status": "keep",
        "statement": "cash_flow",
        "period": "annual",
        "unit": "USD",
        "tags": [
            "PaymentsOfDividendsCommonStock",
            "PaymentsOfDividends",
            "DividendsCommonStockCash",
        ],
        "missing_means": "zero",
    },
    "buybacks": {
        "label": "Cash used to buy back the company's own shares",
        "status": "keep",
        "statement": "cash_flow",
        "period": "annual",
        "unit": "USD",
        "tags": [
            "PaymentsForRepurchaseOfCommonStock",
        ],
        "missing_means": "zero",
    },
    "stock_based_comp": {
        "label": "Pay given in shares instead of cash",
        "status": "maybe",
        "statement": "cash_flow",
        "period": "annual",
        "unit": "USD",
        "tags": [
            "ShareBasedCompensation",
            "AllocatedShareBasedCompensationExpense",
        ],
    },

    # ---------------- Shares ----------------

    "shares_outstanding": {
        "label": "Number of shares in circulation (cover page)",
        "status": "maybe",
        "statement": "shares",
        "period": "instant",
        "unit": "shares",
        "taxonomy": "dei",
        "tags": [
            "EntityCommonStockSharesOutstanding",
        ],
        "note": "Dated weeks after the fiscal year end (cover page date). Attach to the report via the filing (accession number), not via period_end. Not a model feature (status maybe): for private companies the share count is arbitrary, and with it the model valued the same company 2.6x higher when given 10x the shares.",
    },
    "weighted_shares_diluted": {
        "label": "Average shares over the year, incl. options",
        "status": "keep",
        "statement": "shares",
        "period": "annual",
        "unit": "shares",
        "tags": [
            "WeightedAverageNumberOfDilutedSharesOutstanding",
            "WeightedAverageNumberOfShareOutstandingBasicAndDiluted",
        ],
    },

    # ================= BANKS =================

    # ---------------- Banks · Income statement (annual) ----------------

    "interest_income": {
        "label": "Interest earned on loans and securities",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "sectors": ["bank"],
        "tags": [
            "InterestAndDividendIncomeOperating",
        ],
    },
    "net_interest_income": {
        "label": "Interest earned minus interest paid: the bank's core margin",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "sectors": ["bank"],
        "tags": [
            "InterestIncomeExpenseNet",
        ],
    },
    "noninterest_income": {
        "label": "Fees and commissions (cards, accounts, advisory)",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "sectors": ["bank"],
        "tags": [
            "NoninterestIncome",
        ],
    },
    "noninterest_expense": {
        "label": "Operating costs: staff, offices, technology",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "sectors": ["bank"],
        "tags": [
            "NoninterestExpense",
        ],
    },
    "credit_loss_provision": {
        "label": "Money set aside this year for loans that may not be repaid",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "sectors": ["bank"],
        "tags": [
            "ProvisionForLoanLeaseAndOtherLosses",
            "ProvisionForLoanAndLeaseLosses",
        ],
        "note": "Key risk signal for banks. Rules changed in 2020 (CECL), so values jump around that year.",
    },

    # ---------------- Banks · Balance sheet (instant) ----------------

    "loans_net": {
        "label": "Loans granted to customers, after expected losses",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "sectors": ["bank"],
        "tags": [
            "LoansAndLeasesReceivableNetReportedAmount",
            "FinancingReceivableExcludingAccruedInterestAfterAllowanceForCreditLoss",
        ],
    },
    "loan_loss_allowance": {
        "label": "Reserve already built for bad loans",
        "status": "maybe",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "sectors": ["bank"],
        "tags": [
            "LoansAndLeasesReceivableAllowance",
            "FinancingReceivableAllowanceForCreditLosses",
        ],
    },
    "deposits": {
        "label": "Customers' money held by the bank",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "sectors": ["bank"],
        "tags": [
            "Deposits",
        ],
    },
    "short_term_borrowings": {
        "label": "Short-term funding from markets",
        "status": "maybe",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "sectors": ["bank"],
        "tags": [
            "ShortTermBorrowings",
        ],
    },

    # ================= INSURERS =================

    # ---------------- Insurers · Income statement (annual) ----------------

    "premiums_earned": {
        "label": "Insurance premiums earned in the year: the insurer's 'sales'",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "sectors": ["insurance"],
        "tags": [
            "PremiumsEarnedNet",
        ],
    },
    "benefits_and_claims": {
        "label": "Claims and benefits paid or owed to policyholders",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "sectors": ["insurance"],
        "tags": [
            "PolicyholderBenefitsAndClaimsIncurredNet",
        ],
        "note": "Claims divided by premiums (loss ratio) is the core profitability measure, computed later.",
    },
    "total_benefits_and_expenses": {
        "label": "All costs: claims plus operating expenses",
        "status": "maybe",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "sectors": ["insurance"],
        "tags": [
            "BenefitsLossesAndExpenses",
        ],
    },
    "net_investment_income": {
        "label": "Income from investing the premiums collected",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "sectors": ["insurance"],
        "tags": [
            "NetInvestmentIncome",
        ],
    },
    "investment_gains": {
        "label": "Gains or losses from selling investments",
        "status": "maybe",
        "statement": "income",
        "period": "annual",
        "unit": "USD",
        "sectors": ["insurance"],
        "tags": [
            "GainLossOnInvestments",
            "RealizedInvestmentGainsLosses",
        ],
        "note": "Volatile and partly a management choice (when to sell).",
    },

    # ---------------- Insurers · Balance sheet (instant) ----------------

    "total_investments": {
        "label": "Portfolio of bonds, stocks and other investments",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "sectors": ["insurance"],
        "tags": [
            "Investments",
        ],
    },
    "reserves_future_benefits": {
        "label": "Money set aside for future payouts (life, health)",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "sectors": ["insurance"],
        "tags": [
            "LiabilityForFuturePolicyBenefits",
        ],
        "note": "Mainly life and health insurers; missing for pure property/casualty is normal.",
    },
    "reserves_unpaid_claims": {
        "label": "Claims that happened but are not paid yet",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "sectors": ["insurance"],
        "tags": [
            "LiabilityForUnpaidClaimsAndClaimsAdjustmentExpenseNet",
        ],
        "note": "Mainly property/casualty and health insurers.",
    },
    "deferred_acquisition_costs": {
        "label": "Sales commissions paid upfront, spread over the policy life",
        "status": "maybe",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "sectors": ["insurance"],
        "tags": [
            "DeferredPolicyAcquisitionCosts",
        ],
    },
    "unearned_premiums": {
        "label": "Premiums collected for coverage not yet provided",
        "status": "maybe",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "sectors": ["insurance"],
        "tags": [
            "UnearnedPremiums",
        ],
    },
    "policyholder_funds": {
        "label": "Money held on behalf of policyholders (savings products)",
        "status": "maybe",
        "statement": "balance",
        "period": "instant",
        "unit": "USD",
        "sectors": ["insurance"],
        "tags": [
            "OtherPolicyholderFunds",
            "PolicyholderFunds",
        ],
    },

    # ---------------- Company ----------------

    "industry": {
        "label": "Industry group (see INDUSTRIES)",
        "status": "keep",
        "statement": "company",
        "period": "instant",
        "unit": "category",
        "tags": [],
        "from_sic": True,
        "note": "Valuation multiples differ a lot by industry (software vs utilities).",
    },

    # ---------------- Ratios (derived from the parameters above) ----------------
    # No SEC tag: computed with "derive", or read as is when the table already has them.

    "revenue_growth": {
        "label": "Revenue change vs the previous year (0.10 = +10%)",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "ratio",
        "tags": [],
        "note": "Needs the previous year's revenue, so it cannot be derived from one row: compute it per company before build_features.",
    },
    "free_cash_flow": {
        "label": "Cash from the business left after capex",
        "status": "keep",
        "statement": "cash_flow",
        "period": "annual",
        "unit": "USD",
        "tags": [],
        "derive": "cfo - capex",
    },
    "debt_to_equity": {
        "label": "Debt divided by equity (leverage)",
        "status": "keep",
        "statement": "balance",
        "period": "instant",
        "unit": "ratio",
        "tags": [],
        "derive": "total_debt / stockholders_equity",
    },
    "return_on_assets": {
        "label": "Net income divided by total assets",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "ratio",
        "tags": [],
        "derive": "net_income / total_assets",
    },
    "return_on_equity": {
        "label": "Net income divided by equity",
        "status": "keep",
        "statement": "income",
        "period": "annual",
        "unit": "ratio",
        "tags": [],
        "derive": "net_income / stockholders_equity",
    },
}

# Helpers: extracted ONLY to feed "derive" formulas and checks.
# They do not appear in the final dataset.
HELPERS = {
    "gross_profit": {"period": "annual", "unit": "USD", "tags": ["GrossProfit"]},
    "liabilities_and_equity": {"period": "instant", "unit": "USD", "tags": ["LiabilitiesAndStockholdersEquity"]},
    "equity_incl_minority": {"period": "instant", "unit": "USD", "tags": ["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "StockholdersEquity"]},
    "debt_current": {"period": "instant", "unit": "USD", "tags": ["LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent"]},
    "debt_noncurrent": {"period": "instant", "unit": "USD", "tags": ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"]},
    "lease_current": {"period": "instant", "unit": "USD", "tags": ["OperatingLeaseLiabilityCurrent"]},
    "lease_noncurrent": {"period": "instant", "unit": "USD", "tags": ["OperatingLeaseLiabilityNoncurrent"]},
}

# Quality checks: failing rows are FLAGGED, not deleted.
CHECKS = {
    "dates_consistent": "period_end <= filed",
    "balance_sheet_balances": "total_assets ≈ liabilities_and_equity (tolerance 1%)",
    "positive_assets": "total_assets > 0",
    "plausible_shares": "1e5 <= shares_outstanding <= 5e10",
    "current_within_total": "current_assets <= total_assets (industrial only)",
}
