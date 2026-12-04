"""
Censere API.
Run locally: uv run uvicorn api.main:app --reload
Interactive API documentation: http://localhost:8000/docs
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from . import model_loader
from .schemas import HealthResponse, PredictRequest, PredictResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    model_loader.load_model()   # Executed once when the server starts.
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


@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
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
