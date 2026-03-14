# ── Build stage ──────────────────────────────────────────────────────────────
# Use the official uv image to lock and install dependencies efficiently.
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder

WORKDIR /app

# Copy only dependency files first for layer caching
COPY pyproject.toml uv.lock ./

# Install dependencies into /app/.venv without installing the project itself
RUN uv sync --frozen --no-install-project

# ── Runtime stage ─────────────────────────────────────────────────────────────
FROM python:3.12-slim-bookworm AS runtime

WORKDIR /app

# Copy the pre-built virtual environment from the builder stage
COPY --from=builder /app/.venv /app/.venv

# Make the venv's binaries available on PATH
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Copy application source
COPY analysis/   ./analysis/
COPY clients/    ./clients/
COPY dashboard.py .
COPY main.py      .

# Streamlit configuration — run headless on 0.0.0.0 so the port is reachable
# outside the container.
ENV STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

EXPOSE 8501

# Optional: pass a .env file via --env-file at runtime for ALPHA_VANTAGE_API_KEY
# e.g.  docker run --env-file .env -p 8501:8501 stock-analysis

HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"

CMD ["streamlit", "run", "dashboard.py"]
