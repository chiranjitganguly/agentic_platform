FROM python:3.11-slim

# Build context is the repo root (not this service's own directory) so
# sdk/platform-sdk is reachable -- pyproject.toml's [tool.uv.sources]
# resolves platform-sdk via a path relative to this service's own
# directory (../../../sdk/platform-sdk), which only exists if the repo's
# directory layout is mirrored inside the image. Confirmed by
# reproduction: with the old ./services/control-plane/agent-registry-only
# build context, `uv sync` failed with "cannot normalize a relative path
# beyond the base directory: /app/../../../sdk/platform-sdk".
WORKDIR /repo

RUN pip install --no-cache-dir uv

COPY sdk/platform-sdk/ ./sdk/platform-sdk/
COPY services/control-plane/agent-registry/pyproject.toml services/control-plane/agent-registry/uv.lock* ./services/control-plane/agent-registry/

WORKDIR /repo/services/control-plane/agent-registry
RUN uv sync --frozen --no-dev

COPY services/control-plane/agent-registry/src/ ./src/

RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /repo
USER appuser

EXPOSE 8000

# Uses httpx (an actual declared dependency) via `uv run`, not `requests`
# (never declared here -- confirmed by reproduction: the old healthcheck
# failed every retry with "ModuleNotFoundError: No module named
# 'requests'", leaving the container marked unhealthy despite the app
# itself running fine).
HEALTHCHECK --interval=10s --timeout=5s --retries=5 --start-period=20s \
    CMD uv run python -c "import httpx; httpx.get('http://localhost:8000/health/live').raise_for_status()" || exit 1

CMD ["uv", "run", "python", "-m", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
