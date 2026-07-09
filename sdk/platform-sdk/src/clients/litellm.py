"""Client for the platform's litellm-service.

Calls litellm-service's own HTTP API (POST /v1/chat/completions, POST
/v1/embeddings) via httpx, using `settings.litellm_service_url` as the
base URL. Every service that needs an LLM call goes through this client
rather than importing the `litellm` package directly -- per CLAUDE.md,
LiteLLM access is exclusively through litellm-service, not a direct
provider (or direct in-process litellm-package) call from arbitrary
services. In this platform's deployment, `litellm_service_url` is always
set to Kong's proxy (e.g. http://kong:8000/litellm), so calls made
through this client are also, transitively, routed through the platform's
sole API Gateway.
"""

from typing import Any, Optional

import httpx

from platform_sdk.config import Settings
from platform_sdk.logging import get_logger

logger = get_logger(__name__)


class LiteLLMClient:
    """HTTP client for litellm-service, the platform's LLM gateway."""

    def __init__(self, settings: Settings):
        """Initialize LiteLLM client.

        Args:
            settings: Platform settings
        """
        self.settings = settings
        self.base_url = settings.litellm_service_url
        self.timeout = settings.litellm_timeout

    async def initialize(self) -> None:
        """No-op; kept for backward-compatible call sites."""
        logger.info("LiteLLM client initialized", url=self.base_url)

    async def completion(
        self,
        model: str,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        top_p: float = 1.0,
    ) -> str:
        """Call litellm-service for a chat completion.

        Args:
            model: Model name (e.g., "gpt-4", "claude-3")
            messages: Message history
            temperature: Temperature for sampling
            max_tokens: Maximum tokens in response
            top_p: Top-p sampling parameter

        Returns:
            LLM response text
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/v1/chat/completions",
                    json={
                        "model": model,
                        "messages": messages,
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                        "top_p": top_p,
                    },
                )
                response.raise_for_status()
                return response.json()["content"]

        except Exception as e:
            logger.error("LiteLLM completion failed", error=str(e), model=model)
            raise

    async def embedding(self, model: str, text: str) -> list[float]:
        """Call litellm-service for an embedding.

        Args:
            model: Embedding model name
            text: Text to embed

        Returns:
            Embedding vector
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/v1/embeddings",
                    json={"model": model, "text": text},
                )
                response.raise_for_status()
                return response.json()["embedding"]

        except Exception as e:
            logger.error("LiteLLM embedding failed", error=str(e), model=model)
            raise

    async def health_check(self) -> bool:
        """Check litellm-service connectivity.

        Returns:
            True if litellm-service is accessible, False otherwise
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/health/live")
                return response.status_code == 200
        except Exception as e:
            logger.error("LiteLLM health check failed", error=str(e))
            return False
