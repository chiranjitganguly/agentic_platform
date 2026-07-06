"""Memory Service - long-term memory, short-term memory, semantic search, and session memory.

Long-term memory and session records live in PostgreSQL (with pgvector
for semantic search over embeddings); short-term memory and live
session message buffers live in Redis (bounded, TTL-backed, explicitly
transient). See src/database/ for why these are split this way.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from prometheus_client import REGISTRY, generate_latest

from platform_sdk import (
    HealthResponse,
    LiteLLMClient,
    PostgreSQLPool,
    RedisClient,
    correlation_id_middleware,
    error_handler_middleware,
    get_logger,
    setup_logging,
    setup_observability,
    tracer,
)

from platform_sdk.middleware import create_metrics_middleware

from src.api import router
from src.config import Settings
from src.database import SessionMessageStore, ShortTermMemoryStore, initialize_schema
from src.embeddings import EmbeddingService

settings = Settings()
setup_logging(settings.log_level, settings.log_format)

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize Postgres, Redis, and the embedding service; tear down on shutdown."""
    postgres_pool = PostgreSQLPool(settings)
    await postgres_pool.initialize()
    await initialize_schema(postgres_pool)

    redis_client = RedisClient(settings)
    await redis_client.initialize()

    litellm_client = LiteLLMClient(settings)
    await litellm_client.initialize()

    app.state.postgres_pool = postgres_pool
    app.state.redis_client = redis_client
    app.state.embedding_service = EmbeddingService(litellm_client, model=settings.embedding_model)
    app.state.short_term_store = ShortTermMemoryStore(
        redis_client,
        default_ttl_seconds=settings.short_term_default_ttl_seconds,
        default_max_items=settings.short_term_default_max_items,
    )
    app.state.session_message_store = SessionMessageStore(
        redis_client,
        default_ttl_seconds=settings.session_message_ttl_seconds,
        default_max_items=settings.session_message_max_items,
    )

    logger.info("memory_service_started", embedding_model=settings.embedding_model)

    yield

    logger.info("memory_service_shutting_down")
    await redis_client.close()
    await postgres_pool.close()


app = FastAPI(
    title="Memory Service",
    description="Long-term memory, short-term memory, semantic search, and session memory",
    version="0.1.0",
    lifespan=lifespan,
)
setup_observability(settings, app=app)

# Register middleware as ASGI-http middleware functions (not classes), so we use
# app.middleware("http") instead of add_middleware(). Execution wraps in reverse
# registration order, so register in the order we want them to execute outermost-in:
# error handling first (outermost), then correlation ID, then metrics (innermost).
app.middleware("http")(create_metrics_middleware("memory_service"))
app.middleware("http")(correlation_id_middleware)
app.middleware("http")(error_handler_middleware)

app.include_router(router)


@app.get("/")
async def root() -> dict:
    """Root endpoint."""
    return {
        "service": "memory-service",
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
    """Readiness probe - checks Postgres and Redis connectivity."""
    with tracer.start_as_current_span("health_ready"):
        postgres_pool: PostgreSQLPool = request.app.state.postgres_pool
        redis_client: RedisClient = request.app.state.redis_client

        postgres_healthy = await postgres_pool.health_check()
        redis_healthy = await redis_client.health_check()
        overall_healthy = postgres_healthy and redis_healthy

        return HealthResponse(
            status="healthy" if overall_healthy else "degraded",
            message="Service is ready" if overall_healthy else "One or more dependencies unavailable",
            checks={"service": True, "postgres": postgres_healthy, "redis": redis_healthy},
        )


@app.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics endpoint."""
    return generate_latest(REGISTRY).decode("utf-8")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
