"""Redis-backed storage: short-term memory and live session message buffers.

Short-term memory is a bounded, TTL-backed list per key (conversation ID,
session ID, etc.) -- fast, transient, and explicitly not durable. This
is a deliberate design choice: short-term memory is meant to model an
agent's immediate working context (the last N turns), not permanent
history. Long-term memory (Postgres) is where anything worth keeping
indefinitely should be promoted to.

Uses platform_sdk.RedisClient's underlying redis.asyncio client
directly for list operations (RedisClient itself only exposes
get/set/delete/exists, none of which fit a bounded list), rather than
adding those methods to the shared client -- they're specific enough to
this service's needs that duplicating a handful of thin wrappers here
is clearer than growing the shared client's surface for one caller.
"""

import json
from datetime import datetime
from typing import Optional

from platform_sdk import RedisClient, get_logger

from src.schemas import ShortTermMemoryItem

logger = get_logger(__name__)

SHORT_TERM_KEY_PREFIX = "memory:short-term:"
SESSION_MESSAGES_KEY_PREFIX = "memory:session-messages:"


def _short_term_key(key: str) -> str:
    return f"{SHORT_TERM_KEY_PREFIX}{key}"


def _session_messages_key(session_id: str) -> str:
    return f"{SESSION_MESSAGES_KEY_PREFIX}{session_id}"


class ShortTermMemoryStore:
    """Bounded, TTL-backed conversational buffers keyed by an arbitrary string.

    Each buffer is a Redis list capped at max_items (oldest items are
    trimmed off, not the newest -- LPUSH + LTRIM keeps the most recent
    max_items entries). Every append refreshes the TTL, so an actively
    used buffer never expires mid-conversation but goes away shortly
    after activity stops.
    """

    def __init__(self, redis_client: RedisClient, default_ttl_seconds: int, default_max_items: int) -> None:
        """Initialize the store.

        Args:
            redis_client: Underlying Redis connection wrapper
            default_ttl_seconds: Default buffer expiry, refreshed on every append
            default_max_items: Default maximum items retained per buffer
        """
        self.redis_client = redis_client
        self.default_ttl_seconds = default_ttl_seconds
        self.default_max_items = default_max_items

    async def append(
        self,
        key: str,
        item: ShortTermMemoryItem,
        ttl_seconds: Optional[int] = None,
        max_items: Optional[int] = None,
    ) -> None:
        """Append an item to a short-term memory buffer, trimming to max_items.

        Args:
            key: Buffer identifier
            item: Item to append
            ttl_seconds: Override the default TTL for this buffer
            max_items: Override the default max size for this buffer
        """
        client = self._require_client()
        redis_key = _short_term_key(key)
        effective_max_items = max_items if max_items is not None else self.default_max_items
        effective_ttl = ttl_seconds if ttl_seconds is not None else self.default_ttl_seconds

        payload = json.dumps(
            {
                "role": item.role,
                "content": item.content,
                "timestamp": item.timestamp.isoformat(),
                "extra_metadata": item.extra_metadata,
            }
        )

        # RPUSH appends to the tail (chronological order preserved on
        # read with LRANGE 0 -1); LTRIM keeps only the last max_items
        # entries by trimming from the head once the list grows past it.
        await client.rpush(redis_key, payload)
        await client.ltrim(redis_key, -effective_max_items, -1)
        await client.expire(redis_key, effective_ttl)

        logger.info("short_term_memory_appended", key=key, max_items=effective_max_items)

    async def get(self, key: str) -> tuple[list[ShortTermMemoryItem], Optional[int]]:
        """Retrieve a short-term memory buffer's current contents.

        Args:
            key: Buffer identifier

        Returns:
            Tuple of (items in chronological order, remaining TTL in seconds or None)
        """
        client = self._require_client()
        redis_key = _short_term_key(key)

        raw_items = await client.lrange(redis_key, 0, -1)
        ttl = await client.ttl(redis_key)

        items = [self._deserialize(raw) for raw in raw_items]
        # redis TTL returns -2 (key doesn't exist) or -1 (no expiry set);
        # neither is a meaningful "seconds remaining" for callers.
        ttl_seconds = ttl if ttl is not None and ttl >= 0 else None

        return items, ttl_seconds

    async def clear(self, key: str) -> None:
        """Delete a short-term memory buffer entirely.

        Args:
            key: Buffer identifier
        """
        client = self._require_client()
        await client.delete(_short_term_key(key))
        logger.info("short_term_memory_cleared", key=key)

    def _require_client(self):
        """Get the underlying redis.asyncio client, raising clearly if not initialized."""
        if self.redis_client.client is None:
            raise RuntimeError("RedisClient not initialized")
        return self.redis_client.client

    @staticmethod
    def _deserialize(raw: str) -> ShortTermMemoryItem:
        """Parse a stored JSON payload back into a ShortTermMemoryItem."""
        data = json.loads(raw)
        return ShortTermMemoryItem(
            role=data["role"],
            content=data["content"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            extra_metadata=data.get("extra_metadata", {}),
        )


class SessionMessageStore:
    """Live message history for an active session.

    A thin, session-specific wrapper around ShortTermMemoryStore: reuses
    the same bounded-buffer mechanics, but under a distinct key
    namespace so session messages and general-purpose short-term memory
    buffers (which may be keyed by conversation ID, not session ID)
    don't collide if a caller happens to reuse the same identifier for
    both purposes.
    """

    def __init__(self, redis_client: RedisClient, default_ttl_seconds: int, default_max_items: int) -> None:
        """Initialize the store.

        Args:
            redis_client: Underlying Redis connection wrapper
            default_ttl_seconds: Default buffer expiry, refreshed on every append
            default_max_items: Default maximum messages retained per session
        """
        self._store = ShortTermMemoryStore(redis_client, default_ttl_seconds, default_max_items)

    async def append(self, session_id: str, item: ShortTermMemoryItem) -> None:
        """Append a message to a session's live history."""
        await self._store.append(f"session:{session_id}", item)

    async def get_all(self, session_id: str) -> list[ShortTermMemoryItem]:
        """Get all messages currently in a session's live history."""
        items, _ = await self._store.get(f"session:{session_id}")
        return items

    async def count(self, session_id: str) -> int:
        """Count messages currently in a session's live history."""
        items = await self.get_all(session_id)
        return len(items)

    async def clear(self, session_id: str) -> None:
        """Delete a session's live history (called when a session ends)."""
        await self._store.clear(f"session:{session_id}")


__all__ = ["ShortTermMemoryStore", "SessionMessageStore"]
