# syntax=docker/dockerfile:1

# ---------- Stage 1: build the Vue SPA (web target only) ----------
FROM node:20-alpine AS frontend
WORKDIR /frontend

# Install deps first so they cache unless the lockfile changes.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

# Build all pages/components into /frontend/dist
COPY frontend/ ./
RUN npm run build

# ---------- Stage 2: shared Python base (deps + app + migrations + config) ----------
# uv normally ships as ghcr.io/astral-sh/uv, but ghcr.io is unreachable on some
# networks (connection reset -> "EOF" pulling the manifest). docker.io works (via the
# daemon's registry mirror), but pypi.org is reset too, so install uv and all deps
# from a reachable PyPI mirror. Override for other networks:
#   docker compose build --build-arg PYPI_INDEX=https://pypi.org/simple
FROM python:3.12-slim-bookworm AS base
ARG PYPI_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple
RUN pip install --no-cache-dir --index-url "$PYPI_INDEX" uv

ENV UV_DEFAULT_INDEX=$PYPI_INDEX \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Runtime deps only (no dev tools). Cached unless pyproject/lock change.
COPY pyproject.toml uv.lock README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

# Application source, migrations, runtime config.
COPY src/ ./src/
COPY migrations/ ./migrations/
COPY alembic.ini ./
COPY config/ ./config/

# Install the project itself into the venv.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

# ---------- Stage 3a: web console (FastAPI API + built SPA) ----------
FROM base AS web

ENV STEP2QUANT_WEB_HOST=0.0.0.0 \
    STEP2QUANT_WEB_PORT=8000

# Built SPA from stage 1 — api.py serves /app/frontend/dist at "/".
COPY --from=frontend /frontend/dist ./frontend/dist

COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["docker-entrypoint.sh"]

# ---------- Stage 3b: pipeline jobs (collector needs a real browser) ----------
FROM base AS pipeline

# Chromium + its OS dependencies for Playwright-backed sources. Run as root in the
# container, so the collector service sets STEP2QUANT_BROWSER_NO_SANDBOX=1.
RUN --mount=type=cache,target=/root/.cache/uv \
    playwright install --with-deps chromium

# No ENTRYPOINT: compose supplies the command (step2quant-collector / -notifier).
