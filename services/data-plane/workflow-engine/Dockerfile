FROM python:3.12-slim

# Build context is the repo root (not this service's own directory) so
# sdk/platform-sdk is reachable -- pyproject.toml's [tool.uv.sources]
# resolves platform-sdk via a path relative to this service's own
# directory (../../../sdk/platform-sdk), which only exists if the repo's
# directory layout is mirrored inside the image.
WORKDIR /repo

RUN pip install --upgrade pip uv

COPY sdk/platform-sdk/ ./sdk/platform-sdk/
COPY services/data-plane/workflow-engine/pyproject.toml services/data-plane/workflow-engine/uv.lock* ./services/data-plane/workflow-engine/

WORKDIR /repo/services/data-plane/workflow-engine
RUN uv sync --frozen

COPY services/data-plane/workflow-engine/src/ ./src/

# `python -m httpx <url>` was never a valid invocation -- httpx has no
# __main__ module. Use `uv run` + an inline script, matching the compose
# file's override for this service.
HEALTHCHECK --interval=10s --timeout=5s --retries=5 --start-period=20s \
    CMD uv run python -c "import httpx; httpx.get('http://localhost:8004/health/live').raise_for_status()" || exit 1

EXPOSE 8004

CMD ["uv", "run", "python", "-m", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8004"]
