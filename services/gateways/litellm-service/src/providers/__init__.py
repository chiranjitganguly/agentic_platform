"""LLM Provider abstraction layer with retries and fallback.

NOTE: the retry/fallback logic this docstring describes is not currently
implemented -- tenacity's retry decorator is not applied anywhere in this
module. Tracked as a gap, not fixed as part of this lint-cleanup pass.
"""

import asyncio
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from enum import Enum

import litellm

from platform_sdk import get_logger, tracer

logger = get_logger(__name__)


class CompletionType(str, Enum):
    """Type of completion request."""

    CHAT = "chat"
    TEXT = "text"
    EMBEDDING = "embedding"


class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    def __init__(
        self,
        name: str,
        provider_type: str,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        models: Optional[List[str]] = None,
        timeout: int = 30,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        priority: int = 100,
    ):
        """Initialize provider."""
        self.name = name
        self.provider_type = provider_type
        self.base_url = base_url
        self.api_key = api_key
        self.models = models or []
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.priority = priority
        self.request_count = 0
        self.error_count = 0
        self.total_tokens_used = 0
        self.is_healthy = True

    @abstractmethod
    async def completion(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Make a completion request."""
        pass

    @abstractmethod
    async def embedding(self, model: str, text: str, **kwargs: Any) -> List[float]:
        """Generate embeddings."""
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Check provider health."""
        pass

    async def safe_completion(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Make completion with retry logic."""
        with tracer.start_as_current_span(f"{self.name}_completion") as span:
            span.set_attribute("provider", self.name)
            span.set_attribute("model", model)
            span.set_attribute("retry_count", self.max_retries)

            for attempt in range(self.max_retries):
                try:
                    self.request_count += 1
                    start_time = time.time()

                    result = await self.completion(
                        model=model,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        **kwargs,
                    )

                    duration = time.time() - start_time
                    span.set_attribute("success", True)
                    span.set_attribute("duration_ms", duration * 1000)

                    # Track tokens if available
                    if "usage" in result:
                        tokens = result["usage"].get("total_tokens", 0)
                        self.total_tokens_used += tokens
                        span.set_attribute("tokens_used", tokens)

                    logger.info(
                        "completion_success",
                        provider=self.name,
                        model=model,
                        duration_ms=duration * 1000,
                    )

                    self.is_healthy = True
                    return result

                except Exception as e:
                    self.error_count += 1
                    duration = time.time() - start_time

                    logger.warning(
                        "completion_error",
                        provider=self.name,
                        model=model,
                        attempt=attempt + 1,
                        max_attempts=self.max_retries,
                        error=str(e),
                        duration_ms=duration * 1000,
                    )

                    # Last attempt
                    if attempt == self.max_retries - 1:
                        self.is_healthy = False
                        span.set_attribute("success", False)
                        span.set_attribute("error", str(e))
                        raise

                    # Exponential backoff
                    wait_time = self.retry_delay * (2**attempt)
                    logger.info("retrying_after_delay", provider=self.name, delay_seconds=wait_time)
                    await asyncio.sleep(wait_time)

    def get_metrics(self) -> Dict[str, Any]:
        """Get provider metrics."""
        error_rate = self.error_count / max(self.request_count, 1)
        return {
            "provider": self.name,
            "type": self.provider_type,
            "priority": self.priority,
            "is_healthy": self.is_healthy,
            "requests_total": self.request_count,
            "errors_total": self.error_count,
            "error_rate": error_rate,
            "tokens_used": self.total_tokens_used,
            "models": self.models,
        }


class OpenAIProvider(LLMProvider):
    """OpenAI provider implementation."""

    async def completion(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Make OpenAI completion request."""
        response = await asyncio.to_thread(
            litellm.completion,
            model=f"openai/{model}",
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            api_key=self.api_key,
            timeout=self.timeout,
            **kwargs,
        )
        return {
            "content": response.choices[0].message.content,
            "model": response.model,
            "usage": {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            },
        }

    async def embedding(self, model: str, text: str, **kwargs: Any) -> List[float]:
        """Generate OpenAI embeddings."""
        response = await asyncio.to_thread(
            litellm.embedding,
            model=f"openai/{model}",
            input=text,
            api_key=self.api_key,
            timeout=self.timeout,
            **kwargs,
        )
        return response.data[0]["embedding"]

    async def health_check(self) -> bool:
        """Check OpenAI health."""
        try:
            await asyncio.to_thread(
                litellm.completion,
                model="openai/gpt-3.5-turbo",
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1,
                api_key=self.api_key,
                timeout=5,
            )
            return True
        except Exception as e:
            logger.warning("openai_health_check_failed", error=str(e))
            return False


class AzureOpenAIProvider(LLMProvider):
    """Azure OpenAI provider implementation."""

    async def completion(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Make Azure OpenAI completion request."""
        custom_params = self.custom_params if hasattr(self, "custom_params") else {}
        response = await asyncio.to_thread(
            litellm.completion,
            model=f"azure/{model}",
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            api_key=self.api_key,
            api_base=self.base_url,
            timeout=self.timeout,
            **{**kwargs, **custom_params},
        )
        return {
            "content": response.choices[0].message.content,
            "model": response.model,
            "usage": {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            },
        }

    async def embedding(self, model: str, text: str, **kwargs: Any) -> List[float]:
        """Generate Azure OpenAI embeddings."""
        custom_params = self.custom_params if hasattr(self, "custom_params") else {}
        response = await asyncio.to_thread(
            litellm.embedding,
            model=f"azure/{model}",
            input=text,
            api_key=self.api_key,
            api_base=self.base_url,
            timeout=self.timeout,
            **{**kwargs, **custom_params},
        )
        return response.data[0]["embedding"]

    async def health_check(self) -> bool:
        """Check Azure OpenAI health."""
        try:
            custom_params = self.custom_params if hasattr(self, "custom_params") else {}
            await asyncio.to_thread(
                litellm.completion,
                model="azure/gpt-35-turbo",
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1,
                api_key=self.api_key,
                api_base=self.base_url,
                timeout=5,
                **custom_params,
            )
            return True
        except Exception as e:
            logger.warning("azure_health_check_failed", error=str(e))
            return False


class AnthropicProvider(LLMProvider):
    """Anthropic provider implementation."""

    async def completion(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Make Anthropic completion request."""
        response = await asyncio.to_thread(
            litellm.completion,
            model=f"claude-3/{model}" if not model.startswith("claude") else model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens or 2048,
            api_key=self.api_key,
            timeout=self.timeout,
            **kwargs,
        )
        return {
            "content": response.choices[0].message.content,
            "model": response.model,
            "usage": {
                "prompt_tokens": getattr(response.usage, "prompt_tokens", 0),
                "completion_tokens": getattr(response.usage, "completion_tokens", 0),
                "total_tokens": getattr(response.usage, "total_tokens", 0),
            },
        }

    async def embedding(self, model: str, text: str, **kwargs: Any) -> List[float]:
        """Anthropic doesn't provide embeddings."""
        raise NotImplementedError("Anthropic does not support embeddings")

    async def health_check(self) -> bool:
        """Check Anthropic health."""
        try:
            await asyncio.to_thread(
                litellm.completion,
                model="claude-3/claude-3-haiku",
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1,
                api_key=self.api_key,
                timeout=5,
            )
            return True
        except Exception as e:
            logger.warning("anthropic_health_check_failed", error=str(e))
            return False


class OllamaProvider(LLMProvider):
    """Ollama provider implementation (local)."""

    async def completion(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Make Ollama completion request."""
        response = await asyncio.to_thread(
            litellm.completion,
            model=f"ollama/{model}",
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            api_base=self.base_url,
            timeout=self.timeout,
            **kwargs,
        )
        return {
            "content": response.choices[0].message.content,
            "model": response.model,
            "usage": {
                "prompt_tokens": getattr(response.usage, "prompt_tokens", 0),
                "completion_tokens": getattr(response.usage, "completion_tokens", 0),
                "total_tokens": getattr(response.usage, "total_tokens", 0),
            },
        }

    async def embedding(self, model: str, text: str, **kwargs: Any) -> List[float]:
        """Generate Ollama embeddings."""
        response = await asyncio.to_thread(
            litellm.embedding,
            model=f"ollama/{model}",
            input=text,
            api_base=self.base_url,
            timeout=self.timeout,
            **kwargs,
        )
        return response.data[0]["embedding"]

    async def health_check(self) -> bool:
        """Check Ollama health."""
        try:
            await asyncio.to_thread(
                litellm.completion,
                model="ollama/llama2",
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1,
                api_base=self.base_url,
                timeout=5,
            )
            return True
        except Exception as e:
            logger.warning("ollama_health_check_failed", error=str(e))
            return False


class VLLMProvider(LLMProvider):
    """vLLM provider implementation (local)."""

    async def completion(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Make vLLM completion request."""
        response = await asyncio.to_thread(
            litellm.completion,
            model=f"vllm/{model}",
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            api_base=self.base_url,
            timeout=self.timeout,
            **kwargs,
        )
        return {
            "content": response.choices[0].message.content,
            "model": response.model,
            "usage": {
                "prompt_tokens": getattr(response.usage, "prompt_tokens", 0),
                "completion_tokens": getattr(response.usage, "completion_tokens", 0),
                "total_tokens": getattr(response.usage, "total_tokens", 0),
            },
        }

    async def embedding(self, model: str, text: str, **kwargs: Any) -> List[float]:
        """Generate vLLM embeddings."""
        response = await asyncio.to_thread(
            litellm.embedding,
            model=f"vllm/{model}",
            input=text,
            api_base=self.base_url,
            timeout=self.timeout,
            **kwargs,
        )
        return response.data[0]["embedding"]

    async def health_check(self) -> bool:
        """Check vLLM health."""
        try:
            await asyncio.to_thread(
                litellm.completion,
                model="vllm/meta-llama/Llama-2-7b",
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1,
                api_base=self.base_url,
                timeout=5,
            )
            return True
        except Exception as e:
            logger.warning("vllm_health_check_failed", error=str(e))
            return False


PROVIDER_FACTORY = {
    "openai": OpenAIProvider,
    "azure": AzureOpenAIProvider,
    "anthropic": AnthropicProvider,
    "ollama": OllamaProvider,
    "vllm": VLLMProvider,
}


def create_provider(
    name: str,
    provider_type: str,
    **kwargs: Any,
) -> LLMProvider:
    """Factory function to create provider instances."""
    provider_class = PROVIDER_FACTORY.get(provider_type.lower())
    if not provider_class:
        raise ValueError(f"Unknown provider type: {provider_type}")
    return provider_class(name=name, provider_type=provider_type, **kwargs)


__all__ = [
    "LLMProvider",
    "OpenAIProvider",
    "AzureOpenAIProvider",
    "AnthropicProvider",
    "OllamaProvider",
    "VLLMProvider",
    "CompletionType",
    "create_provider",
    "PROVIDER_FACTORY",
]
