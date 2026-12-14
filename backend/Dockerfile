# syntax=docker/dockerfile:1

# --- Builder stage: resolve dependencies with uv (unchanged workflow) ---
FROM python:3.11-slim AS builder

# Use the official uv binary without shipping it in the runtime image.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Install dependencies first so this layer is cached until the lockfile changes.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-install-project --no-dev

COPY app ./app
RUN uv sync --frozen --no-dev

# --- Runtime stage: slim image with only the virtualenv and app code ---
FROM python:3.11-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/app /app/app

EXPOSE 8000

# Bind to all interfaces so the API is reachable from the Compose network.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
