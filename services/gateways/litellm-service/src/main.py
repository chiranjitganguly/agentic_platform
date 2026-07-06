"""LiteLLM Service - Provider-agnostic LLM access with retries and fallback."""

import litellm
from fastapi import FastAPI
from prometheus_client import REGISTRY, generate_latest

from platform_sdk import (
    Settings,
    get_langfuse_litellm_callback,
    get_logger,
    setup_logging,
    setup_observability,
    tracer,
    error_handler_middleware,
    correlation_id_middleware,
)

from src.config import get_litellm_config
from src.api import router as llm_router
from src.api.llm_manager import LLMManager

settings = Settings()
setup_logging(settings.log_level, settings.log_format)

logger = get_logger(__name__)

# Wire every acompletion call (regardless of which module makes it) through
# Langfuse for LLM-level tracing (prompts, completions, cost, latency), since
# this service is the single choke point all agent LLM calls flow through.
langfuse_callbacks = get_langfuse_litellm_callback(settings)
if langfuse_callbacks:
    litellm.success_callback = langfuse_callbacks
    litellm.failure_callback = langfuse_callbacks
    logger.info("langfuse_enabled", callbacks=langfuse_callbacks)

# Create FastAPI app
app = FastAPI(
    title="LiteLLM Service",
    description="Provider-agnostic LLM access with retries, fallback, and cost tracking",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)
setup_observability(settings, app=app)

# Register middleware as ASGI-http middleware functions (not classes), so we use
# app.middleware("http") instead of add_middleware(). Execution wraps in reverse
# registration order, so register in the order we want them to execute outermost-in:
# error handling first (outermost), then correlation ID (innermost).
app.middleware("http")(correlation_id_middleware)
app.middleware("http")(error_handler_middleware)

# Global LLM manager
llm_manager: LLMManager | None = None


@app.on_event("startup")
async def startup_event() -> None:
    """Application startup event."""
    global llm_manager
    logger.info("litellm_startup", version="0.1.0")

    with tracer.start_as_current_span("startup"):
        config = get_litellm_config()
        llm_manager = LLMManager(config)

        # Log provider configuration
        for provider_name, provider_info in llm_manager.get_provider_info().items():
            logger.info(
                "provider_configured",
                provider=provider_name,
                type=provider_info["type"],
                models=provider_info["models"],
                priority=provider_info["priority"],
            )

        # Initial health check
        health = await llm_manager.health_check()
        logger.info(
            "initial_health_check",
            status=health["status"],
            providers=list(health["providers"].keys()),
        )


@app.on_event("shutdown")
async def shutdown_event() -> None:
    """Application shutdown event."""
    logger.info("litellm_shutdown")


@app.get("/")
async def root() -> dict:
    """Root endpoint."""
    return {
        "service": "litellm-service",
        "version": "0.1.0",
        "status": "running",
        "docs": "http://localhost:8001/docs",
    }


# Include router
app.include_router(llm_router)


@app.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics endpoint."""
    return generate_latest(REGISTRY).decode("utf-8")


@app.get("/health/live")
async def liveness() -> dict:
    """Liveness probe."""
    with tracer.start_as_current_span("health_live"):
        return {
            "status": "healthy",
            "message": "LiteLLM service is running",
        }


@app.get("/health/ready")
async def readiness() -> dict:
    """Readiness probe - checks provider health."""
    with tracer.start_as_current_span("health_ready"):
        global llm_manager

        if llm_manager is None:
            return {
                "status": "initializing",
                "message": "LiteLLM service is initializing",
            }

        health = await llm_manager.health_check()
        return {
            "status": health["status"],
            "message": health["message"],
            "providers": health["providers"],
        }


@app.get("/config")
async def get_config() -> dict:
    """Get current configuration (sanitized)."""
    global llm_manager

    if llm_manager is None:
        return {"status": "not_initialized"}

    return {
        "providers": llm_manager.get_provider_info(),
        "total_providers": len(llm_manager.providers),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=settings.api_host,
        port=8001,
        workers=settings.api_workers,
    )
