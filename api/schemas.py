"""
API request and response schemas.
FastAPI automatically validates incoming data against these classes
and generates API documentation at /docs.
"""
from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    # Company features: name -> numeric value (in USD). None = unknown value.
    # Using a dictionary instead of fixed fields because the feature set
    # has not yet been finalized.
    # TODO (after finalizing the feature set): replace with explicit fields
    # (revenue: float, ...), so FastAPI can validate all required inputs.
    features: dict[str, float | None] = Field(
        ..., examples=[{"annual_revenue": 120_000_000, "net_income": 15_000_000}]
    )


class PredictResponse(BaseModel):
    valuation_usd: float   # Company valuation in USD
    model_version: str     # Model filename, identifying which model generated the prediction


class HealthResponse(BaseModel):
    status: str             # "ok" if the API is running
    model_loaded: bool     # Whether the model was successfully loaded
    model_path: str        # Path to the model file
