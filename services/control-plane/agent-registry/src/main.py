"""Agent Registry Service - Agent discovery and management."""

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
    HealthResponse,
)

from platform_sdk.middleware import create_metrics_middleware

from src.api import router
from src.database import Database

settings = Settings()
setup_logging(settings.log_level, settings.log_format)

logger = get_logger(__name__)

database = Database(settings)

app = FastAPI(
    title="Agent Registry Service",
    description="Agent discovery, registration, and management",
    version="0.1.0",
)
app.state.database = database
setup_observability(settings, app=app)

# Register middleware as ASGI-http middleware functions (not classes), so we use
# app.middleware("http") instead of add_middleware(). Execution wraps in reverse
# registration order, so register in the order we want them to execute outermost-in:
# error handling first (outermost), then correlation ID, then metrics (innermost).
app.middleware("http")(create_metrics_middleware("agent_registry"))
app.middleware("http")(correlation_id_middleware)
app.middleware("http")(error_handler_middleware)

app.include_router(router)


@app.on_event("startup")
async def startup() -> None:
    """Application startup."""
    logger.info("agent_registry_startup")
    await database.initialize()
    with tracer.start_as_current_span("startup"):
        logger.info("database_initialized")


@app.on_event("shutdown")
async def shutdown() -> None:
    """Application shutdown."""
    logger.info("agent_registry_shutdown")
    await database.close()


@app.get("/")
async def root() -> dict:
    """Root endpoint."""
    return {
        "service": "agent-registry",
        "version": "0.1.0",
        "status": "running",
    }


@app.get("/health/live", response_model=HealthResponse)
async def liveness() -> HealthResponse:
    """Liveness probe."""
    with tracer.start_as_current_span("health_live"):
        return HealthResponse(
            status="healthy",
            message="Service is running",
            checks={"service": True},
        )


@app.get("/health/ready", response_model=HealthResponse)
async def readiness() -> HealthResponse:
    """Readiness probe."""
    with tracer.start_as_current_span("health_ready"):
        db_healthy = await database.health_check()
        return HealthResponse(
            status="healthy" if db_healthy else "degraded",
            message="Service is ready" if db_healthy else "Database unavailable",
            checks={"service": True, "database": db_healthy},
        )


@app.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics."""
    return generate_latest(REGISTRY).decode("utf-8")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
