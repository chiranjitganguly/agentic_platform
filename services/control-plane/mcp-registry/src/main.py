"""MCP Registry Service - registration, discovery, search, and versioning for MCP servers.

Distinct from the MCP Gateway (services/control-plane/mcp-gateway): the
Gateway is the runtime path for calling tools (auth, invocation,
retries, live discovery from the servers themselves); the Registry is
the catalog -- what servers/tools exist, who owns them, which versions
have been published, and how to find them by name/tag/capability. Per
CLAUDE.md, this is control-plane metadata, analogous to Agent Registry
but for MCP servers instead of agents.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from prometheus_client import REGISTRY, generate_latest

from platform_sdk import (
    HealthResponse,
    Settings,
    correlation_id_middleware,
    error_handler_middleware,
    get_logger,
    setup_logging,
    setup_observability,
    tracer,
)

from platform_sdk.middleware import create_metrics_middleware

from src.api import router
from src.database import Database

settings = Settings()
setup_logging(settings.log_level, settings.log_format)

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and tear down the database connection."""
    database = Database(settings)
    await database.initialize()
    app.state.database = database

    logger.info("mcp_registry_started")

    yield

    logger.info("mcp_registry_shutting_down")
    await database.close()


app = FastAPI(
    title="MCP Registry Service",
    description="Registration, discovery, search, and versioning for MCP servers and their tools",
    version="0.1.0",
    lifespan=lifespan,
)
setup_observability(settings, app=app)

# Register middleware as ASGI-http middleware functions (not classes), so we use
# app.middleware("http") instead of add_middleware(). Execution wraps in reverse
# registration order, so register in the order we want them to execute outermost-in:
# error handling first (outermost), then correlation ID, then metrics (innermost).
app.middleware("http")(create_metrics_middleware("mcp_registry"))
app.middleware("http")(correlation_id_middleware)
app.middleware("http")(error_handler_middleware)

app.include_router(router)


@app.get("/")
async def root() -> dict:
    """Root endpoint."""
    return {
        "service": "mcp-registry",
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
async def readiness(request: Request) -> HealthResponse:
    """Readiness probe - checks database connectivity."""
    with tracer.start_as_current_span("health_ready"):
        database: Database = request.app.state.database
        db_healthy = await database.health_check()
        return HealthResponse(
            status="healthy" if db_healthy else "degraded",
            message="Service is ready" if db_healthy else "Database unavailable",
            checks={"service": True, "database": db_healthy},
        )


@app.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics endpoint."""
    return generate_latest(REGISTRY).decode("utf-8")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
