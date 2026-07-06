"""Embedding generation for semantic search.

Wraps platform_sdk.LiteLLMClient so callers in this service don't need
to know the specific embedding model in use; the model is a service-
wide config value since pgvector columns have a fixed dimension (see
src/models.DEFAULT_EMBEDDING_DIMENSIONS) -- switching embedding models
to one with a different output dimension requires a schema migration,
not just an environment variable change.
"""

from platform_sdk import LiteLLMClient, get_logger

logger = get_logger(__name__)


class EmbeddingError(Exception):
    """Raised when embedding generation fails."""


class EmbeddingService:
    """Generates embeddings for memory content via LiteLLM."""

    def __init__(self, litellm_client: LiteLLMClient, model: str) -> None:
        """Initialize the embedding service.

        Args:
            litellm_client: LiteLLM client for embedding generation
            model: Embedding model name, e.g. "text-embedding-3-small".
                Must match the dimension the memory table's Vector column
                was created with.
        """
        self.litellm_client = litellm_client
        self.model = model

    async def embed(self, text: str) -> list[float]:
        """Generate an embedding for the given text.

        Args:
            text: Text to embed

        Returns:
            Embedding vector

        Raises:
            EmbeddingError: If embedding generation fails (e.g. no LLM
                provider configured); callers that treat embeddings as
                optional should catch this and store the memory without
                one rather than failing the whole request.
        """
        try:
            return await self.litellm_client.embedding(model=self.model, text=text)
        except Exception as e:  # noqa: BLE001 - litellm raises a wide variety of provider-specific errors
            raise EmbeddingError(f"Failed to generate embedding: {e}") from e


__all__ = ["EmbeddingService", "EmbeddingError"]
