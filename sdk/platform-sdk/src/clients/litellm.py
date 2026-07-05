"""LiteLLM client for provider-agnostic LLM access."""

from typing import Any, Optional

import httpx
import litellm

from platform_sdk.config import Settings
from platform_sdk.logging import get_logger

logger = get_logger(__name__)


class LiteLLMClient:
    """LiteLLM wrapper for provider-agnostic LLM access."""

    def __init__(self, settings: Settings):
        """Initialize LiteLLM client.

        Args:
            settings: Platform settings
        """
        self.settings = settings
        self.base_url = settings.litellm_service_url

    async def initialize(self) -> None:
        """Initialize LiteLLM configuration."""
        # Configure LiteLLM
        litellm.api_version = "2023-07-01-preview"  # Default API version
        logger.info("LiteLLM client initialized", url=self.base_url)

    async def completion(
        self,
        model: str,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        top_p: float = 1.0,
    ) -> str:
        """Call LLM for completion.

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
            response = await litellm.acompletion(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                top_p=top_p,
            )

            return response.choices[0].message.content

        except Exception as e:
            logger.error("LiteLLM completion failed", error=str(e), model=model)
            raise

    async def streaming_completion(
        self,
        model: str,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
    ) -> Any:
        """Stream LLM completion.

        Args:
            model: Model name
            messages: Message history
            temperature: Temperature for sampling
            max_tokens: Maximum tokens in response

        Yields:
            Streamed response chunks
        """
        try:
            async for chunk in await litellm.acompletion(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            ):
                yield chunk

        except Exception as e:
            logger.error("LiteLLM streaming failed", error=str(e), model=model)
            raise

    async def embedding(self, model: str, text: str) -> list[float]:
        """Generate embeddings.

        Args:
            model: Embedding model name
            text: Text to embed

        Returns:
            Embedding vector
        """
        try:
            response = await litellm.aembedding(
                model=model,
                input=text,
            )

            return response["data"][0]["embedding"]

        except Exception as e:
            logger.error("LiteLLM embedding failed", error=str(e), model=model)
            raise

    async def health_check(self) -> bool:
        """Check LiteLLM proxy connectivity.

        Returns:
            True if LiteLLM is accessible, False otherwise
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/health")
                return response.status_code == 200
        except Exception as e:
            logger.error("LiteLLM health check failed", error=str(e))
            return False
