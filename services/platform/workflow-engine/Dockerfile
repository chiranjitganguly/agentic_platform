FROM python:3.12-slim

WORKDIR /app

# Install uv and dependencies
RUN pip install --upgrade pip uv

# Copy dependency files
COPY pyproject.toml uv.lock* ./

# Sync dependencies
RUN uv sync --frozen

# Copy application
COPY src/ ./src/

# Health check
HEALTHCHECK --interval=10s --timeout=5s --retries=5 --start-period=20s \
    CMD python -m httpx http://localhost:8004/health/live || exit 1

EXPOSE 8004

CMD ["uv", "run", "python", "-m", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8004"]
