# Stage 1: build the website (web/) into static files: web/dist/client
FROM node:24-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web ./
RUN npm run build

# Stage 2, the image that runs: clean Python 3.12 (slim = lightweight version)
FROM python:3.12-slim

# Copy uv from the official image to manage dependencies
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /bin/

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

# 1) Copy ONLY dependency files first.
# Docker caches each layer:
# Dependencies are not reinstalled unless pyproject.toml or uv.lock changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --no-dev

# 2) Copy application code and model files.
# These change more frequently, so they are copied after dependencies.
COPY api ./api
COPY model_pipeline ./model_pipeline
COPY models ./models
# The website from stage 1: the API serves it at / (see the end of api/main.py)
COPY --from=web /web/dist/client ./web/dist/client

ENV PATH="/app/.venv/bin:$PATH" \
    MODEL_PATH=/app/models/hist_gradient_model.joblib

EXPOSE 8000

# 0.0.0.0 = accept incoming connections from outside the container
# (localhost would not make the API accessible from your Mac)
# Cloud Run tells the container which port to use in $PORT (8080); locally it is 8000.
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
