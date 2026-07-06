"""Memory Service configuration.

Extends the base platform Settings with fields specific to this
service: the embedding model used for semantic search, and default
short-term memory buffer sizing/expiry.
"""

from platform_sdk import Settings as _BaseSettings


class Settings(_BaseSettings):
    """Platform Settings extended with Memory Service-specific fields."""

    # Must produce vectors matching src.models.DEFAULT_EMBEDDING_DIMENSIONS
    # (1536); changing this to a model with a different output dimension
    # requires a schema migration on the long_term_memories table.
    embedding_model: str = "text-embedding-3-small"

    # Short-term memory / session message defaults. Individual API calls
    # may override these per-buffer.
    short_term_default_ttl_seconds: int = 3600
    short_term_default_max_items: int = 50
    session_message_ttl_seconds: int = 86400
    session_message_max_items: int = 200


__all__ = ["Settings"]
