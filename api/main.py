"""
Censere API. Запуск локально:  uv run uvicorn api.main:app --reload
Документация с кнопками для проверки: http://localhost:8000/docs
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from . import model_loader
from .schemas import HealthResponse, PredictRequest, PredictResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    model_loader.load_model()   # выполняется один раз при старте сервера
    yield


app = FastAPI(title="Censere API", version="0.1.0", lifespan=lifespan)


@app.get("/health", response_model=HealthResponse)
def health():
    """Жив ли сервер и загружена ли модель. Docker будет дёргать этот адрес для проверки."""
    return HealthResponse(
        status="ok",
        model_loaded=model_loader.is_loaded(),
        model_path=str(model_loader.MODEL_PATH),
    )


@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
    """Признаки компании -> оценка."""
    if not model_loader.is_loaded():
        raise HTTPException(503, "Модель не загружена")
    try:
        value = model_loader.predict(req.features)
    except NotImplementedError as e:
        raise HTTPException(501, str(e))  # 501 = «ещё не реализовано»
    return PredictResponse(valuation_usd=value, model_version=model_loader.MODEL_PATH.name)

# TODO(позже, по необходимости): /model-info (признаки и метрики модели), /scenario и т.д.
