"""Redis client wrapper for caching and session management."""

from typing import Any, Optional

import redis.asyncio as redis

from platform_sdk.config import Settings
from platform_sdk.logging import get_logger

logger = get_logger(__name__)


class RedisClient:
    """Redis async client wrapper."""

    def __init__(self, settings: Settings):
        """Initialize Redis client.

        Args:
            settings: Platform settings
        """
        self.settings = settings
        self.client: Optional[redis.Redis] = None

    async def initialize(self) -> None:
        """Initialize Redis connection."""
        try:
            self.client = await redis.from_url(
                self.settings.redis_url,
                db=self.settings.redis_db,
                decode_responses=True,
                socket_connect_timeout=self.settings.redis_timeout,
            )
            await self.client.ping()
            logger.info("Redis client initialized")
        except Exception as e:
            logger.error("Failed to initialize Redis client", error=str(e))
            raise

    async def close(self) -> None:
        """Close Redis connection."""
        if self.client:
            await self.client.close()
            logger.info("Redis client closed")

    async def get(self, key: str) -> Any:
        """Get value from cache.

        Args:
            key: Cache key

        Returns:
            Cached value or None
        """
        if not self.client:
            raise RuntimeError("Redis client not initialized")

        return await self.client.get(key)

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Set value in cache.

        Args:
            key: Cache key
            value: Value to cache
            ttl: Time to live in seconds (optional)
        """
        if not self.client:
            raise RuntimeError("Redis client not initialized")

        await self.client.set(key, value, ex=ttl)

    async def delete(self, key: str) -> None:
        """Delete value from cache.

        Args:
            key: Cache key to delete
        """
        if not self.client:
            raise RuntimeError("Redis client not initialized")

        await self.client.delete(key)

    async def exists(self, key: str) -> bool:
        """Check if key exists in cache.

        Args:
            key: Cache key

        Returns:
            True if key exists, False otherwise
        """
        if not self.client:
            raise RuntimeError("Redis client not initialized")

        return await self.client.exists(key) > 0

    async def health_check(self) -> bool:
        """Check Redis connectivity.

        Returns:
            True if Redis is accessible, False otherwise
        """
        try:
            if not self.client:
                return False

            await self.client.ping()
            return True
        except Exception as e:
            logger.error("Redis health check failed", error=str(e))
            return False
