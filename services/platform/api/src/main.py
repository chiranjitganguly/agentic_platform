"""Platform API Service - Enterprise Agent Platform API.

This service provides the core API infrastructure for the Agent Platform,
including health checks, metrics, authentication, and observability.
"""

from fastapi import FastAPI
from prometheus_client import REGISTRY, generate_latest

from platform_sdk import (
    Settings,
    get_logger,
    setup_logging,
    setup_observability,
    tracer,
    error_handler_middleware,
    correlation_id_middleware,
)

from platform_sdk.middleware import create_metrics_middleware

from src.api import router

# Initialize settings and observability
settings = Settings()
setup_logging(settings.log_level, settings.log_format)

logger = get_logger(__name__)

# Create FastAPI application
app = FastAPI(
    title="Platform API Service",
    description="Enterprise Agent Platform API",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)
setup_observability(settings, app=app)

# Register middleware as ASGI-http middleware functions (not classes), so we use
# app.middleware("http") instead of add_middleware(). Execution wraps in reverse
# registration order, so register in the order we want them to execute outermost-in:
# error handling first (outermost), then correlation ID, then metrics (innermost).
app.middleware("http")(create_metrics_middleware("platform_api"))
app.middleware("http")(correlation_id_middleware)
app.middleware("http")(error_handler_middleware)

# Include API routes
app.include_router(router, prefix="/api/v1")


@app.on_event("startup")
async def startup_event() -> None:
    """Application startup event."""
    logger.info(
        "platform_api_startup",
        version="0.1.0",
        environment=settings.environment,
    )
    with tracer.start_as_current_span("app_startup"):
        logger.info("service_initialized")


@app.on_event("shutdown")
async def shutdown_event() -> None:
    """Application shutdown event."""
    logger.info("platform_api_shutdown")


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint - service information.

    Returns:
        Service metadata
    """
    return {
        "service": "platform-api",
        "version": "0.1.0",
        "status": "running",
        "docs": "http://localhost:8000/docs",
    }


@app.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics endpoint.

    Returns:
        Prometheus metrics in text format
    """
    return generate_latest(REGISTRY).decode("utf-8")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=settings.api_host,
        port=settings.api_port,
        workers=settings.api_workers,
    )
