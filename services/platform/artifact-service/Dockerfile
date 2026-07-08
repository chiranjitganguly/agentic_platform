FROM python:3.11-slim

WORKDIR /repo

RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

# Build context is the repo root (not this service's own directory) so
# sdk/platform-sdk is reachable -- pyproject.toml's [tool.uv.sources]
# resolves platform-sdk via a path relative to this service's own
# directory (../../../sdk/platform-sdk), which only exists if the repo's
# directory layout is mirrored inside the image. No uv.lock is committed
# for this service, so --frozen (which requires one) is omitted below.
COPY sdk/platform-sdk/ ./sdk/platform-sdk/
COPY services/platform/artifact-service/pyproject.toml ./services/platform/artifact-service/

WORKDIR /repo/services/platform/artifact-service
RUN pip install --no-cache-dir uv && uv sync

COPY services/platform/artifact-service/src/ ./src/

RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /repo
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --retries=5 --start-period=15s \
    CMD curl -f http://localhost:8000/health/live || exit 1
CMD ["uv", "run", "python", "-m", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
