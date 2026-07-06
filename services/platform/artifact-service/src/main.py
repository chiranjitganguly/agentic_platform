"""Artifact Service - upload, download, artifact management, signed URLs, and metadata.

The searchable catalog (owner, tags, metadata, size, checksum) lives in
PostgreSQL; the actual object bytes live in MinIO. See src/models for
why these are split this way.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from prometheus_client import REGISTRY, generate_latest

from platform_sdk import (
    HealthResponse,
    MinIOClient,
    PostgreSQLPool,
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
from src.database import initialize_schema

settings = Settings()
setup_logging(settings.log_level, settings.log_format)

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize Postgres and MinIO; tear down on shutdown."""
    postgres_pool = PostgreSQLPool(settings)
    await postgres_pool.initialize()
    await initialize_schema(postgres_pool)

    minio_client = MinIOClient(settings)
    await minio_client.initialize()

    app.state.postgres_pool = postgres_pool
    app.state.minio_client = minio_client

    logger.info("artifact_service_started", bucket=settings.minio_bucket)

    yield

    logger.info("artifact_service_shutting_down")
    await postgres_pool.close()


app = FastAPI(
    title="Artifact Service",
    description="Upload, download, artifact management, signed URLs, and metadata",
    version="0.1.0",
    lifespan=lifespan,
)
setup_observability(settings, app=app)

# Register middleware as ASGI-http middleware functions (not classes), so we use
# app.middleware("http") instead of add_middleware(). Execution wraps in reverse
# registration order, so register in the order we want them to execute outermost-in:
# error handling first (outermost), then correlation ID, then metrics (innermost).
app.middleware("http")(create_metrics_middleware("artifact_service"))
app.middleware("http")(correlation_id_middleware)
app.middleware("http")(error_handler_middleware)

app.include_router(router)


@app.get("/")
async def root() -> dict:
    """Root endpoint."""
    return {
        "service": "artifact-service",
        "version": "0.1.0",
        "status": "running",
    }


@app.get("/health/live", response_model=HealthResponse)
async def liveness() -> HealthResponse:
    """Liveness probe."""
    with tracer.start_as_current_span("health_live"):
        return HealthResponse(status="healthy", message="Service is running", checks={"service": True})


@app.get("/health/ready", response_model=HealthResponse)
async def readiness(request: Request) -> HealthResponse:
    """Readiness probe - checks Postgres and MinIO connectivity."""
    with tracer.start_as_current_span("health_ready"):
        postgres_pool: PostgreSQLPool = request.app.state.postgres_pool
        minio_client: MinIOClient = request.app.state.minio_client

        postgres_healthy = await postgres_pool.health_check()
        minio_healthy = await minio_client.health_check()
        overall_healthy = postgres_healthy and minio_healthy

        return HealthResponse(
            status="healthy" if overall_healthy else "degraded",
            message="Service is ready" if overall_healthy else "One or more dependencies unavailable",
            checks={"service": True, "postgres": postgres_healthy, "minio": minio_healthy},
        )


@app.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics endpoint."""
    return generate_latest(REGISTRY).decode("utf-8")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
