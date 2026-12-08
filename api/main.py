"""
Censere API.
Run locally: uv run uvicorn api.main:app --reload
Interactive API documentation: http://localhost:8000/docs

Endpoints
    GET  /health            is the server up, is the model loaded
    POST /predict           model features ($) -> valuation ($)
    GET  /predict_v2        same, with the features as query parameters
    GET  /api/model-info    the model's features and typical error (used by the website)
    POST /api/valuations    the website's companies ($M) -> valuations ($M), many at once
    GET  /                  the website (when it has been built into web/dist/client)
"""
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import model_loader
from .schemas import (HealthResponse, ModelInfo, PredictRequest, PredictResponse,
                      ValuationsRequest, ValuationsResponse)
from .website import to_features

# Not measured yet: the website shows the fair-value band as estimate ÷ f … estimate × f.
# TODO (model team): replace with the test-set error of the saved model
# (e.g. exp(median |log error|) on companies never seen in training).
TYPICAL_ERROR_FACTOR = 2.0


@asynccontextmanager
async def lifespan(app: FastAPI):
    model_loader.load_model()   # Executed once when the server starts.
    yield


app = FastAPI(title="Censere API", version="0.2.0", lifespan=lifespan)


def _require_model():
    if not model_loader.is_loaded():
        raise HTTPException(503, "Model is not loaded")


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
def api_predict(req: PredictRequest):
    """Company features ($, ratios as fractions) -> valuation ($)."""
    _require_model()
    return PredictResponse(
        valuation_usd=model_loader.predict(req.features),
        model_version=model_loader.MODEL_PATH.name,
    )


@app.get("/predict_v2", response_model=PredictResponse)
def api_predict_2(request: Request):
    """Same as /predict, with the features as query parameters: /predict_v2?annual_revenue=1e8&sic=7372
    Features left out get the training median.
    """
    _require_model()
    try:
        row = {k: float(v) for k, v in request.query_params.items()}
    except ValueError:
        raise HTTPException(422, "Every query parameter must be a number")
    return PredictResponse(
        valuation_usd=model_loader.predict(row),
        model_version=model_loader.MODEL_PATH.name,
    )


@app.get("/api/model-info", response_model=ModelInfo)
def model_info():
    _require_model()
    feats = model_loader.features()
    sample = to_features({k: 1.0 for k in (
        "revenue", "revenue_prev", "cost_of_sales", "opex", "rnd", "cash", "debt", "equity", "capex",
        "interest_rate", "operating_income", "interest", "net_income", "cfo", "total_liabilities", "total_assets",
        "employees", "customer_count", "sbc", "intangibles", "equity_prev", "total_assets_prev", "net_income_prev")})
    return ModelInfo(
        model_version=model_loader.MODEL_PATH.name,
        features=feats,
        from_website=[f for f in feats if f in sample and sample[f] == sample[f]],  # x == x drops NaN
        typical_error_factor=TYPICAL_ERROR_FACTOR,
        known_sic=model_loader.known_sic(),
    )


@app.post("/api/valuations", response_model=ValuationsResponse)
def valuations(req: ValuationsRequest):
    """The website's companies and scenarios ($M) -> valuations ($M), in the same order."""
    _require_model()
    rows = [to_features(c.model_dump()) for c in req.companies]
    usd = model_loader.predict_many(rows) if rows else []
    return ValuationsResponse(
        valuations_musd=[v / 1e6 for v in usd],
        model_version=model_loader.MODEL_PATH.name,
    )


# --- The website -------------------------------------------------------------------
# On Cloud Run the same server also serves the website, built with `npm --prefix web run build`
# (the Dockerfile does it). Locally `make demo` runs the website separately, so this is skipped.
WEB_DIR = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parent.parent / "web/dist/client"))

if (WEB_DIR / "_shell.html").exists():
    app.mount("/assets", StaticFiles(directory=WEB_DIR / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def website(path: str):
        """Files of the website (favicon, robots.txt), otherwise the website's page."""
        f = (WEB_DIR / path).resolve()
        if path and f.is_file() and f.is_relative_to(WEB_DIR.resolve()):
            return FileResponse(f)
        return FileResponse(WEB_DIR / "_shell.html")
