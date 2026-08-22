FROM python:3.11-slim

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast dependency installation
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Copy dependency definition
COPY pyproject.toml ./

# Install python dependencies
RUN uv pip install --system --no-cache -r pyproject.toml

# Copy application source code and data
COPY insighttiles ./insighttiles
COPY adapters ./adapters
COPY evidence ./evidence
COPY Data ./Data

ENV PORT=8000
EXPOSE 8000

CMD ["sh", "-c", "uvicorn insighttiles.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
