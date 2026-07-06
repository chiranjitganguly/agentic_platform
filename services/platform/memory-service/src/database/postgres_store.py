"""PostgreSQL-backed storage: long-term memory and session records.

Uses platform_sdk.PostgreSQLPool for connection management, consistent
with every other platform service, plus pgvector for semantic search
over embeddings.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import and_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from platform_sdk import PostgreSQLPool, get_logger

from src.models import Base, LongTermMemory, Session
from src.schemas import (
    LongTermMemoryResponse,
    SemanticSearchResult,
    UpdateLongTermMemoryRequest,
)

logger = get_logger(__name__)


class MemoryNotFoundError(Exception):
    """Raised when a referenced long-term memory does not exist."""


class SessionNotFoundError(Exception):
    """Raised when a referenced session does not exist."""


async def initialize_schema(pool: PostgreSQLPool) -> None:
    """Create the pgvector extension and all tables if they don't already exist.

    Safe to call on every startup: CREATE EXTENSION/TABLE IF NOT EXISTS
    are idempotent.
    """
    async with pool.engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)
    logger.info("memory_service_schema_initialized")


class LongTermMemoryStore:
    """Repository for long-term memory: storage, retrieval, and semantic search."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize the store.

        Args:
            session: Database session for this unit of work
        """
        self.session = session

    async def store(
        self,
        content: str,
        agent_id: Optional[str],
        user_id: Optional[str],
        memory_type: str,
        tags: list[str],
        extra_metadata: dict,
        embedding: Optional[list[float]],
    ) -> LongTermMemoryResponse:
        """Store a new long-term memory entry.

        Args:
            content: Memory content
            agent_id: Owning agent, if scoped to one
            user_id: Owning user, if scoped to one
            memory_type: Category label
            tags: Searchable tags
            extra_metadata: Additional structured metadata
            embedding: Precomputed embedding vector, or None to skip semantic search support

        Returns:
            The stored memory
        """
        memory = LongTermMemory(
            id=uuid.uuid4(),
            content=content,
            agent_id=agent_id,
            user_id=user_id,
            memory_type=memory_type,
            tags=tags,
            extra_metadata=extra_metadata,
            embedding=embedding,
        )
        self.session.add(memory)
        await self.session.commit()

        logger.info(
            "long_term_memory_stored",
            memory_id=str(memory.id),
            agent_id=agent_id,
            user_id=user_id,
            has_embedding=embedding is not None,
        )

        return self._to_response(memory)

    async def get(self, memory_id: str, track_access: bool = True) -> Optional[LongTermMemoryResponse]:
        """Retrieve a long-term memory by ID.

        Args:
            memory_id: Memory ID
            track_access: Whether to bump access_count/last_accessed_at

        Returns:
            The memory, or None if not found or memory_id isn't a valid UUID
        """
        memory = await self._get_by_id(memory_id)
        if memory is None:
            return None

        if track_access:
            memory.access_count += 1
            memory.last_accessed_at = datetime.now(timezone.utc)
            await self.session.commit()

        return self._to_response(memory)

    async def update(
        self, memory_id: str, request: UpdateLongTermMemoryRequest, embedding: Optional[list[float]]
    ) -> Optional[LongTermMemoryResponse]:
        """Update a long-term memory's content or metadata.

        Args:
            memory_id: Memory ID
            request: Fields to update; unset fields are left unchanged
            embedding: New embedding if content changed and embed=True was requested; None to leave unchanged

        Returns:
            The updated memory, or None if not found
        """
        memory = await self._get_by_id(memory_id)
        if memory is None:
            return None

        if request.content is not None:
            memory.content = request.content
            if embedding is not None:
                memory.embedding = embedding
        if request.tags is not None:
            memory.tags = request.tags
        if request.extra_metadata is not None:
            memory.extra_metadata = request.extra_metadata

        memory.updated_at = datetime.now(timezone.utc)
        await self.session.commit()

        logger.info("long_term_memory_updated", memory_id=memory_id)
        return self._to_response(memory)

    async def delete(self, memory_id: str) -> bool:
        """Delete a long-term memory.

        Args:
            memory_id: Memory ID

        Returns:
            True if found and deleted, False otherwise
        """
        memory = await self._get_by_id(memory_id)
        if memory is None:
            return False

        await self.session.delete(memory)
        await self.session.commit()

        logger.info("long_term_memory_deleted", memory_id=memory_id)
        return True

    async def semantic_search(
        self,
        query_embedding: list[float],
        agent_id: Optional[str] = None,
        user_id: Optional[str] = None,
        memory_type: Optional[str] = None,
        limit: int = 10,
        min_similarity: float = 0.0,
    ) -> list[SemanticSearchResult]:
        """Search long-term memories by cosine similarity to a query embedding.

        Args:
            query_embedding: Embedding of the search query
            agent_id: Restrict to this agent's memories
            user_id: Restrict to this user's memories
            memory_type: Restrict to this memory type
            limit: Maximum results
            min_similarity: Minimum cosine similarity (0-1) to include a result

        Returns:
            Results ordered by similarity descending
        """
        conditions = [LongTermMemory.embedding.is_not(None)]
        if agent_id:
            conditions.append(LongTermMemory.agent_id == agent_id)
        if user_id:
            conditions.append(LongTermMemory.user_id == user_id)
        if memory_type:
            conditions.append(LongTermMemory.memory_type == memory_type)

        # pgvector's cosine_distance is 0 (identical) to 2 (opposite);
        # similarity = 1 - distance maps that to the more intuitive
        # 1 (identical) to -1 (opposite) that callers expect.
        distance = LongTermMemory.embedding.cosine_distance(query_embedding)
        similarity = (1 - distance).label("similarity")

        stmt = select(LongTermMemory, similarity).where(and_(*conditions)).order_by(distance).limit(limit)

        rows = (await self.session.execute(stmt)).all()

        results = [
            SemanticSearchResult(memory=self._to_response(memory), similarity=float(sim))
            for memory, sim in rows
            if sim >= min_similarity
        ]

        logger.info(
            "semantic_search_completed",
            result_count=len(results),
            agent_id=agent_id,
            user_id=user_id,
        )

        return results

    async def _get_by_id(self, memory_id: str) -> Optional[LongTermMemory]:
        """Look up a memory ORM row by ID, tolerating invalid UUID strings."""
        try:
            memory_uuid = uuid.UUID(memory_id)
        except ValueError:
            return None

        stmt = select(LongTermMemory).where(LongTermMemory.id == memory_uuid)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    @staticmethod
    def _to_response(memory: LongTermMemory) -> LongTermMemoryResponse:
        """Convert a LongTermMemory ORM row to its response schema."""
        return LongTermMemoryResponse(
            id=str(memory.id),
            content=memory.content,
            agent_id=memory.agent_id,
            user_id=memory.user_id,
            memory_type=memory.memory_type,
            tags=memory.tags,
            extra_metadata=memory.extra_metadata,
            access_count=memory.access_count,
            has_embedding=memory.embedding is not None,
            created_at=memory.created_at,
            updated_at=memory.updated_at,
        )


class SessionStore:
    """Repository for session durable records (metadata, not live message history)."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize the store.

        Args:
            session: Database session for this unit of work
        """
        self.session = session

    async def start(self, agent_id: str, user_id: Optional[str], extra_metadata: dict) -> Session:
        """Create a new session record.

        Args:
            agent_id: Agent this session belongs to
            user_id: User this session belongs to, if applicable
            extra_metadata: Additional structured metadata

        Returns:
            The created Session ORM row (caller composes the response, since
            message_count comes from Redis, not this store)
        """
        record = Session(
            id=uuid.uuid4(),
            agent_id=agent_id,
            user_id=user_id,
            status="active",
            extra_metadata=extra_metadata,
        )
        self.session.add(record)
        await self.session.commit()

        logger.info("session_started", session_id=str(record.id), agent_id=agent_id, user_id=user_id)
        return record

    async def get(self, session_id: str) -> Optional[Session]:
        """Get a session record by ID.

        Args:
            session_id: Session ID

        Returns:
            The Session ORM row, or None if not found or session_id isn't a valid UUID
        """
        try:
            session_uuid = uuid.UUID(session_id)
        except ValueError:
            return None

        stmt = select(Session).where(Session.id == session_uuid)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def end(self, session_id: str, summary: Optional[str]) -> Optional[Session]:
        """Mark a session as ended, optionally recording a summary.

        Args:
            session_id: Session ID
            summary: Final summary of the session, if any

        Returns:
            The updated Session ORM row, or None if not found
        """
        record = await self.get(session_id)
        if record is None:
            return None

        record.status = "ended"
        record.summary = summary
        record.ended_at = datetime.now(timezone.utc)
        await self.session.commit()

        logger.info("session_ended", session_id=session_id)
        return record


__all__ = [
    "initialize_schema",
    "LongTermMemoryStore",
    "SessionStore",
    "MemoryNotFoundError",
    "SessionNotFoundError",
]
