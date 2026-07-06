FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

# NOTE: pyproject.toml declares "platform-sdk @ file://./../../../sdk/platform-sdk",
# but docker-compose.yml's build context for this service is only
# ./services/platform/artifact-service, so ../../../sdk/platform-sdk is
# outside the build context and unreachable here. This is a platform-wide
# issue affecting every service with a platform-sdk path dependency
# (api-gateway, litellm-service, mcp-gateway, mcp-registry,
# memory-service), not specific to this service; fixing it requires
# changing the build context to the repo root across docker-compose.yml.
# No uv.lock is committed anywhere in this repo, so --frozen (which
# requires one) is intentionally omitted below.
COPY pyproject.toml ./
RUN pip install --no-cache-dir uv && uv sync

COPY src/ ./src/

RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --retries=5 --start-period=15s \
    CMD curl -f http://localhost:8000/health/live || exit 1
CMD ["python", "-m", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
