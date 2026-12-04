# Основа: чистый Python 3.12 (slim = облегчённый вариант)
FROM python:3.12-slim

# Берём программу uv из официального образа,
  # чтобы ставить зависимости как локально
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /bin/

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

# 1) Сначала ТОЛЬКО список зависимостей.
  # Docker запоминает (кэширует) каждый шаг:
  # пока pyproject/uv.lock не менялись, библиотеки не переустанавливаются.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --no-dev

# 2) Потом код и модель (они меняются часто, поэтому идут после зависимостей)
COPY api ./api
COPY pipeline ./pipeline
COPY models ./models

ENV PATH="/app/.venv/bin:$PATH" \
    MODEL_PATH=/app/models/dense_dl_model_v1.keras

EXPOSE 8000
# 0.0.0.0 = принимать запросы снаружи контейнера
  # (с localhost не будет видно с твоего Mac)
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
