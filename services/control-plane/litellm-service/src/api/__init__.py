"""LiteLLM Service API routes."""

from typing import Optional

from fastapi import APIRouter, HTTPException, Depends
from prometheus_client import Counter, Histogram

from platform_sdk import get_logger, tracer
from src.config import get_litellm_config
from src.models import CompletionRequest, CompletionResponse, EmbeddingRequest, EmbeddingResponse, HealthResponse
from src.api.llm_manager import LLMManager

logger = get_logger(__name__)

# Metrics
completion_requests = Counter(
    "litellm_completion_requests_total",
    "Total completion requests",
    ["model", "provider"],
)

completion_duration = Histogram(
    "litellm_completion_duration_seconds",
    "Completion request duration",
    ["model", "provider"],
)

embedding_requests = Counter(
    "litellm_embedding_requests_total",
    "Total embedding requests",
    ["model", "provider"],
)

router = APIRouter(prefix="/v1", tags=["llm"])
llm_manager: Optional[LLMManager] = None


async def get_llm_manager() -> LLMManager:
    """Get LLM manager instance."""
    global llm_manager
    if llm_manager is None:
        config = get_litellm_config()
        llm_manager = LLMManager(config)
    return llm_manager


@router.on_event("startup")
async def startup() -> None:
    """Initialize LLM manager on startup."""
    global llm_manager
    config = get_litellm_config()
    llm_manager = LLMManager(config)
    logger.info("litellm_service_startup", providers=list(llm_manager.providers.keys()))


@router.post("/chat/completions", response_model=CompletionResponse)
async def chat_completion(
    request: CompletionRequest,
    manager: LLMManager = Depends(get_llm_manager),
) -> CompletionResponse:
    """
    Chat completion endpoint compatible with OpenAI API format.

    Supports fallback to alternative providers.
    """
    with tracer.start_as_current_span("chat_completion_api") as span:
        span.set_attribute("model", request.model)
        span.set_attribute("provider", request.provider or "auto")

        try:
            result = await manager.completion(
                model=request.model,
                messages=request.messages,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                preferred_provider=request.provider,
                enable_fallback=request.enable_fallback,
                top_p=request.top_p,
                frequency_penalty=request.frequency_penalty,
                presence_penalty=request.presence_penalty,
                **request.custom_params,
            )

            completion_requests.labels(model=request.model, provider=result["provider"]).inc()

            return CompletionResponse(
                content=result["content"],
                model=result["model"],
                provider=result["provider"],
                usage=result["usage"],
                finish_reason=result["finish_reason"],
                provider_fallback_count=result["fallback_count"],
            )

        except Exception as e:
            logger.error("chat_completion_failed", model=request.model, error=str(e))
            raise HTTPException(status_code=500, detail=f"Completion failed: {str(e)}")


@router.post("/embeddings", response_model=EmbeddingResponse)
async def embedding(
    request: EmbeddingRequest,
    manager: LLMManager = Depends(get_llm_manager),
) -> EmbeddingResponse:
    """
    Embedding endpoint.

    Supports fallback to alternative providers.
    """
    with tracer.start_as_current_span("embedding_api") as span:
        span.set_attribute("model", request.model)
        span.set_attribute("text_length", len(request.text))

        try:
            result = await manager.embedding(
                model=request.model,
                text=request.text,
                preferred_provider=request.provider,
                enable_fallback=True,
            )

            embedding_requests.labels(model=request.model, provider=result["provider"]).inc()

            return EmbeddingResponse(
                embedding=result["embedding"],
                model=result["model"],
                provider=result["provider"],
                dimensions=result["dimensions"],
            )

        except NotImplementedError as e:
            logger.error("embedding_not_supported", model=request.model)
            raise HTTPException(status_code=501, detail=f"Embeddings not supported: {str(e)}")
        except Exception as e:
            logger.error("embedding_failed", model=request.model, error=str(e))
            raise HTTPException(status_code=500, detail=f"Embedding failed: {str(e)}")


@router.get("/models")
async def list_models(manager: LLMManager = Depends(get_llm_manager)) -> dict:
    """List all available models from all providers."""
    with tracer.start_as_current_span("list_models"):
        models_by_provider = {}

        for provider_name, provider in manager.providers.items():
            models_by_provider[provider_name] = {
                "models": provider.models,
                "type": provider.provider_type,
                "healthy": provider.is_healthy,
                "priority": provider.priority,
            }

        return {
            "models_by_provider": models_by_provider,
            "total_providers": len(manager.providers),
        }


@router.get("/providers")
async def get_providers(manager: LLMManager = Depends(get_llm_manager)) -> dict:
    """Get information about all configured providers."""
    with tracer.start_as_current_span("get_providers"):
        return {"providers": manager.get_provider_info()}


@router.get("/health/live")
async def liveness() -> dict:
    """Liveness probe."""
    return {"status": "healthy", "message": "LiteLLM service is running"}


@router.get("/health/ready", response_model=HealthResponse)
async def readiness(manager: LLMManager = Depends(get_llm_manager)) -> HealthResponse:
    """Readiness probe - checks provider health."""
    with tracer.start_as_current_span("readiness_check"):
        health = await manager.health_check()

        return HealthResponse(
            status=health["status"],
            message=health["message"],
            providers={
                name: {
                    "provider": name,
                    "type": status.get("type", "unknown"),
                    "is_healthy": status.get("healthy", False),
                    "priority": status.get("priority", 0),
                    "requests_total": status.get("requests", 0),
                    "errors_total": status.get("errors", 0),
                    "error_rate": 0.0,
                    "tokens_used": 0,
                    "models": [],
                }
                for name, status in health["providers"].items()
            },
        )


@router.get("/metrics")
async def metrics(manager: LLMManager = Depends(get_llm_manager)) -> dict:
    """Get metrics for all providers."""
    with tracer.start_as_current_span("get_metrics"):
        from prometheus_client import REGISTRY, generate_latest

        return {
            "prometheus_metrics": generate_latest(REGISTRY).decode("utf-8"),
            "provider_metrics": manager.get_metrics(),
        }


__all__ = ["router", "get_llm_manager"]
