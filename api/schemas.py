"""
Форма запросов и ответов API.
FastAPI сам проверяет входящие данные по этим классам и сам рисует документацию на /docs.
"""
from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    # Признаки компании: имя -> число (в долларах). None = значение неизвестно.
    # Специально словарь, а не фиксированные поля: список признаков ещё не утверждён.
    # TODO(после утверждения признаков): заменить на явные поля (revenue: float, ...),
    #   тогда FastAPI сам проверит, что пришло всё нужное.
    features: dict[str, float | None] = Field(
        ..., examples=[{"annual_revenue": 120_000_000, "net_income": 15_000_000}]
    )


class PredictResponse(BaseModel):
    valuation_usd: float   # оценка компании в долларах
    model_version: str     # имя файла модели, чтобы понимать, какая модель ответила


class HealthResponse(BaseModel):
    status: str            # "ok", если API живо
    model_loaded: bool     # удалось ли загрузить модель
    model_path: str
