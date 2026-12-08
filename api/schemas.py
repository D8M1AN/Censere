"""
API request and response schemas.
FastAPI automatically validates incoming data against these classes
and generates API documentation at /docs.
"""
from pydantic import BaseModel, ConfigDict, Field


class PredictRequest(BaseModel):
    # Company features: name -> numeric value (in USD). None = unknown value.
    # Using a dictionary instead of fixed fields because the feature set
    # has not yet been finalized.
    features: dict[str, float | None] = Field(
        ..., examples=[{"annual_revenue": 120_000_000, "net_income": 15_000_000, "sic": 7372}]
    )


class PredictResponse(BaseModel):
    valuation_usd: float   # Company valuation in USD
    model_version: str     # Model filename, identifying which model generated the prediction


class HealthResponse(BaseModel):
    status: str             # "ok" if the API is running
    model_loaded: bool     # Whether the model was successfully loaded
    model_path: str        # Path to the model file


class Company(BaseModel):
    """One company (or scenario) as the website sends it: $M, shares in millions, rates as fractions.
    Fields the website derives (operating_income, net_income, cfo...) are sent too.
    """
    model_config = ConfigDict(extra="ignore")

    industry: str
    sic: int | None = None                # SIC code; None = the industry's typical code
    revenue: float
    revenue_prev: float
    cost_of_sales: float
    opex: float
    rnd: float
    cash: float
    debt: float
    equity: float
    capex: float
    shares_outstanding: float
    interest_rate: float
    goodwill: float = 0
    operating_income: float
    interest: float
    net_income: float
    cfo: float
    total_liabilities: float
    total_assets: float
    employees: float | None = None        # None = unknown: the model takes the training median
    customer_count: float | None = None
    sbc: float | None = None              # stock-based compensation; None = unknown
    intangibles: float | None = None      # intangible assets excluding goodwill
    equity_prev: float | None = None      # prior year, for the model's year-on-year changes
    total_assets_prev: float | None = None
    net_income_prev: float | None = None


class ValuationsRequest(BaseModel):
    companies: list[Company] = Field(..., max_length=2000)


class ValuationsResponse(BaseModel):
    valuations_musd: list[float]   # One valuation per company, in $M
    model_version: str


class ModelInfo(BaseModel):
    model_version: str
    features: list[str]            # All the model's features
    from_website: list[str]        # The ones the website fills; the others get the training median
    typical_error_factor: float    # The real value is usually within estimate ÷ f … estimate × f
    known_sic: list[int]           # SIC codes seen in training; any other code is an unknown industry
