"""Agent Runtime service."""

import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram

from src.config import get_settings
from src.logging import get_logger, setup_logging
from src.observability import setup_observability
from src.routes import health, metrics

settings = get_settings()
setup_logging(settings.log_level)

logger = get_logger(__name__)

app = FastAPI(
    title="Agent Runtime",
    description="Service for running and managing AI agents",
    version="0.1.0",
)
setup_observability(settings, app=app)

request_count = Counter(
    "agent_runtime_requests_total",
    "Total API requests",
    ["method", "endpoint", "status"],
)
request_duration = Histogram(
    "agent_runtime_request_duration_seconds",
    "API request duration",
    ["method", "endpoint"],
)


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    """Track request metrics."""
    start_time = time.time()
    endpoint = request.url.path

    try:
        response = await call_next(request)
        duration = time.time() - start_time
        request_count.labels(
            method=request.method, endpoint=endpoint, status=response.status_code
        ).inc()
        request_duration.labels(method=request.method, endpoint=endpoint).observe(duration)
        return response
    except Exception:
        request_count.labels(method=request.method, endpoint=endpoint, status=500).inc()
        raise


@app.on_event("startup")
async def startup_event() -> None:
    """Startup event."""
    logger.info("agent_runtime_startup")


@app.on_event("shutdown")
async def shutdown_event() -> None:
    """Shutdown event."""
    logger.info("agent_runtime_shutdown")


# Include routers
app.include_router(health.router)
app.include_router(metrics.router)


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint."""
    return {
        "service": "agent-runtime",
        "version": "0.1.0",
        "status": "ready",
    }


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Global exception handler."""
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc),
        },
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
