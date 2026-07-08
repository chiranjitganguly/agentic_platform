FROM python:3.11-slim

# Build context is the repo root (not this service's own directory) so
# sdk/platform-sdk is reachable -- pyproject.toml's [tool.uv.sources]
# resolves platform-sdk via a path relative to this service's own
# directory (../../../sdk/platform-sdk), which only exists if the repo's
# directory layout is mirrored inside the image.
WORKDIR /repo

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv

COPY sdk/platform-sdk/ ./sdk/platform-sdk/
COPY services/sample-agents/google-adk-agent/pyproject.toml services/sample-agents/google-adk-agent/uv.lock* ./services/sample-agents/google-adk-agent/

WORKDIR /repo/services/sample-agents/google-adk-agent
RUN uv sync --frozen

COPY services/sample-agents/google-adk-agent/src/ ./src/

RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /repo
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --retries=5 \
    CMD curl -f http://localhost:8000/health/live || exit 1

CMD ["uv", "run", "python", "-m", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
