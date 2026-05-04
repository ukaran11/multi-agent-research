FROM python:3.12-slim

WORKDIR /app

# Install uv
RUN pip install uv --no-cache-dir

# Copy manifests first (layer cache)
COPY pyproject.toml uv.lock ./

# Copy source — needed by hatchling editable-install resolver
COPY src/ ./src/

# Install production dependencies into .venv (exact locked versions, no dev)
RUN uv sync --locked --no-dev

# Non-root user for security
RUN adduser --disabled-password --gecos "" appuser
USER appuser

EXPOSE 8000

CMD [".venv/bin/uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
