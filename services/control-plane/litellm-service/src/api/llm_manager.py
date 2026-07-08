"""LLM Manager with provider selection and fallback logic."""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass

from platform_sdk import get_logger, tracer
from src.config import LiteLLMConfig
from src.providers import create_provider, LLMProvider

logger = get_logger(__name__)


@dataclass
class ProviderSelectionResult:
    """Result of provider selection."""

    provider: LLMProvider
    fallback_count: int
    fallback_history: List[str]


class LLMManager:
    """Manages LLM providers with fallback and retry logic."""

    def __init__(self, config: LiteLLMConfig):
        """Initialize LLM Manager."""
        self.config = config
        self.providers: Dict[str, LLMProvider] = {}
        self._initialize_providers()

    def _initialize_providers(self) -> None:
        """Initialize all configured providers."""
        for provider_name, provider_config in self.config.providers.items():
            try:
                provider = create_provider(
                    name=provider_name,
                    provider_type=provider_config.type.value,
                    base_url=provider_config.base_url,
                    api_key=provider_config.api_key,
                    models=provider_config.models,
                    timeout=provider_config.timeout,
                    max_retries=provider_config.max_retries,
                    retry_delay=provider_config.retry_delay,
                    priority=provider_config.priority,
                )

                # Add custom params if provider supports it
                if hasattr(provider, "custom_params"):
                    provider.custom_params = provider_config.custom_params

                self.providers[provider_name] = provider
                logger.info("provider_initialized", provider=provider_name, type=provider_config.type.value)
            except Exception as e:
                logger.error("provider_initialization_failed", provider=provider_name, error=str(e))

    async def select_provider(
        self,
        model: str,
        preferred_provider: Optional[str] = None,
        enable_fallback: bool = True,
    ) -> ProviderSelectionResult:
        """
        Select a provider for a given model with fallback logic.

        Strategy:
        1. Try preferred provider if specified
        2. Try providers that support the model (sorted by priority)
        3. If enable_fallback, try all remaining providers
        """
        with tracer.start_as_current_span("provider_selection") as span:
            span.set_attribute("model", model)
            span.set_attribute("preferred_provider", preferred_provider or "none")
            span.set_attribute("enable_fallback", enable_fallback)

            fallback_count = 0
            fallback_history: List[str] = []

            # 1. Try preferred provider
            if preferred_provider and preferred_provider in self.providers:
                provider = self.providers[preferred_provider]
                if provider.is_healthy:
                    logger.info("provider_selected", provider=preferred_provider, reason="preferred")
                    span.set_attribute("selected_provider", preferred_provider)
                    return ProviderSelectionResult(
                        provider=provider,
                        fallback_count=fallback_count,
                        fallback_history=fallback_history,
                    )
                else:
                    fallback_history.append(preferred_provider)
                    logger.warning("preferred_provider_unhealthy", provider=preferred_provider)

            # 2. Try providers sorted by priority
            candidate_providers = sorted(
                self.providers.items(),
                key=lambda x: (model not in x[1].models, x[1].priority),
            )

            for provider_name, provider in candidate_providers:
                # Skip already tried preferred provider
                if preferred_provider and provider_name == preferred_provider:
                    continue

                # Check if provider is healthy
                if not provider.is_healthy:
                    continue

                # Check if provider supports model
                if provider.models and model not in provider.models:
                    continue

                logger.info(
                    "provider_selected",
                    provider=provider_name,
                    reason="priority",
                    fallback_count=fallback_count,
                )
                span.set_attribute("selected_provider", provider_name)
                return ProviderSelectionResult(
                    provider=provider,
                    fallback_count=fallback_count,
                    fallback_history=fallback_history,
                )

            # 3. Fallback: try any available provider if enabled
            if enable_fallback:
                for provider_name, provider in candidate_providers:
                    if not provider.is_healthy:
                        continue

                    fallback_count += 1
                    fallback_history.append(provider_name)

                    logger.warning(
                        "using_fallback_provider",
                        provider=provider_name,
                        reason="no_healthy_provider_for_model",
                        fallback_count=fallback_count,
                    )
                    span.set_attribute("selected_provider", provider_name)
                    span.set_attribute("fallback_count", fallback_count)
                    return ProviderSelectionResult(
                        provider=provider,
                        fallback_count=fallback_count,
                        fallback_history=fallback_history,
                    )

            # No provider available
            logger.error("no_provider_available", model=model, available_providers=list(self.providers.keys()))
            raise RuntimeError(f"No available provider for model: {model}")

    async def completion(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        preferred_provider: Optional[str] = None,
        enable_fallback: bool = True,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """
        Get completion from best available provider with fallback.

        Returns:
            Dict with keys: content, model, provider, usage, finish_reason, fallback_count
        """
        with tracer.start_as_current_span("llm_completion") as span:
            span.set_attribute("model", model)
            span.set_attribute("enable_fallback", enable_fallback)
            span.set_attribute("message_count", len(messages))

            selection = await self.select_provider(
                model=model,
                preferred_provider=preferred_provider,
                enable_fallback=enable_fallback,
            )

            try:
                result = await selection.provider.safe_completion(
                    model=model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )

                result["provider"] = selection.provider.name
                result["finish_reason"] = "stop"
                result["fallback_count"] = selection.fallback_count

                span.set_attribute("success", True)
                span.set_attribute("provider", selection.provider.name)
                span.set_attribute("fallback_count", selection.fallback_count)

                return result

            except Exception as e:
                logger.error(
                    "completion_failed",
                    model=model,
                    provider=selection.provider.name,
                    error=str(e),
                    fallback_count=selection.fallback_count,
                )
                span.set_attribute("success", False)
                span.set_attribute("error", str(e))
                raise

    async def embedding(
        self,
        model: str,
        text: str,
        preferred_provider: Optional[str] = None,
        enable_fallback: bool = True,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """
        Get embeddings from best available provider with fallback.

        Returns:
            Dict with keys: embedding, model, provider, dimensions
        """
        with tracer.start_as_current_span("llm_embedding") as span:
            span.set_attribute("model", model)
            span.set_attribute("text_length", len(text))

            selection = await self.select_provider(
                model=model,
                preferred_provider=preferred_provider,
                enable_fallback=enable_fallback,
            )

            try:
                (
                    await selection.provider.safe_completion(
                        model=model,
                        text=text,
                        **kwargs,
                    )
                    if hasattr(selection.provider, "safe_embedding")
                    else await selection.provider.embedding(
                        model=model,
                        text=text,
                        **kwargs,
                    )
                )

                # For embedding, provider doesn't have safe_embedding wrapper
                embedding_result = await selection.provider.embedding(
                    model=model,
                    text=text,
                    **kwargs,
                )

                result = {
                    "embedding": embedding_result,
                    "model": model,
                    "provider": selection.provider.name,
                    "dimensions": len(embedding_result),
                }

                span.set_attribute("success", True)
                span.set_attribute("provider", selection.provider.name)
                span.set_attribute("dimensions", len(embedding_result))

                return result

            except Exception as e:
                logger.error(
                    "embedding_failed",
                    model=model,
                    provider=selection.provider.name,
                    error=str(e),
                )
                span.set_attribute("success", False)
                span.set_attribute("error", str(e))
                raise

    async def health_check(self) -> Dict[str, Any]:
        """Check health of all providers."""
        with tracer.start_as_current_span("health_check_all_providers"):
            health_results = {}

            for provider_name, provider in self.providers.items():
                try:
                    is_healthy = await provider.health_check()
                    provider.is_healthy = is_healthy

                    health_results[provider_name] = {
                        "healthy": is_healthy,
                        "type": provider.provider_type,
                        "priority": provider.priority,
                        "requests": provider.request_count,
                        "errors": provider.error_count,
                    }

                    if is_healthy:
                        logger.info("provider_health_check_passed", provider=provider_name)
                    else:
                        logger.warning("provider_health_check_failed", provider=provider_name)

                except Exception as e:
                    logger.error("health_check_error", provider=provider_name, error=str(e))
                    health_results[provider_name] = {
                        "healthy": False,
                        "error": str(e),
                    }

            # Overall status: healthy if at least one provider is healthy
            all_healthy = any(result.get("healthy", False) for result in health_results.values())

            return {
                "status": "healthy" if all_healthy else "degraded",
                "message": "All providers healthy" if all_healthy else "Some providers unhealthy",
                "providers": health_results,
            }

    def get_metrics(self) -> Dict[str, Any]:
        """Get metrics for all providers."""
        return {provider_name: provider.get_metrics() for provider_name, provider in self.providers.items()}

    def get_provider_info(self) -> Dict[str, Any]:
        """Get information about all configured providers."""
        return {
            provider_name: {
                "type": provider.provider_type,
                "priority": provider.priority,
                "models": provider.models,
                "timeout": provider.timeout,
                "max_retries": provider.max_retries,
                "is_healthy": provider.is_healthy,
            }
            for provider_name, provider in self.providers.items()
        }


__all__ = ["LLMManager", "ProviderSelectionResult"]
