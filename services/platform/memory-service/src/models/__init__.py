"""Database models for the Memory Service.

Long-term memory and session records live in PostgreSQL (with pgvector
for semantic search over embeddings); short-term memory lives entirely
in Redis (see src/database/redis_store.py) since it's explicitly
transient and doesn't need durability or a relational schema.

Note: no column is named `metadata`. SQLAlchemy's DeclarativeBase
reserves that attribute name for the class's own table metadata; a
column named `metadata` raises `InvalidRequestError: Attribute name
'metadata' is reserved` at class-definition time (a real bug found and
avoided in services/control-plane/agent-registry during an earlier session
of this project). Free-form key/value data uses `extra_metadata` instead.
"""

import uuid
from datetime import datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, Column, DateTime, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import declarative_base

Base = declarative_base()

# text-embedding-3-small (the default embedding model, see src/config.py)
# produces 1536-dimensional vectors. Configurable at table-definition
# time only -- pgvector columns have a fixed dimension, so changing
# embedding models to one with a different dimension requires a schema
# migration, not just a config change.
DEFAULT_EMBEDDING_DIMENSIONS = 1536


def _utcnow() -> datetime:
    """Current UTC time, used as a SQLAlchemy column default."""
    return datetime.now(timezone.utc)


class LongTermMemory(Base):
    """A durable, searchable memory entry belonging to an agent and/or user.

    Long-term memory is the platform's persistent knowledge store: facts,
    preferences, past decisions, or summaries an agent should be able to
    recall across sessions, indefinitely (until explicitly deleted),
    unlike short-term/session memory which expires.
    """

    __tablename__ = "long_term_memories"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Ownership / scoping. Both are nullable so a memory can be scoped to
    # just an agent (shared across all that agent's users), just a user
    # (shared across all agents that user interacts with), or both
    # (this specific agent's memory of this specific user).
    agent_id = Column(String(255), nullable=True, index=True)
    user_id = Column(String(255), nullable=True, index=True)

    content = Column(Text, nullable=False)
    embedding = Column(Vector(DEFAULT_EMBEDDING_DIMENSIONS), nullable=True)

    # Freeform categorization, e.g. "preference", "fact", "decision".
    memory_type = Column(String(100), nullable=False, default="fact")
    tags = Column(JSON, default=list, nullable=False)
    extra_metadata = Column(JSON, default=dict, nullable=False)

    # Simple recency/frequency signal for future ranking or eviction
    # policies; incremented every time this memory is retrieved.
    access_count = Column(Integer, default=0, nullable=False)
    last_accessed_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    __table_args__ = (
        Index("idx_long_term_memories_agent_id", "agent_id"),
        Index("idx_long_term_memories_user_id", "user_id"),
        Index("idx_long_term_memories_memory_type", "memory_type"),
        Index("idx_long_term_memories_created_at", "created_at"),
        # IVFFlat index for approximate nearest-neighbor cosine search.
        # Postgres builds this lazily via Alembic/init in
        # src/database/__init__.py after the table has some data, since
        # IVFFlat's cluster quality depends on there being rows to
        # sample from at index-creation time; see initialize().
    )


class Session(Base):
    """A conversational session's durable record.

    The session's live message history lives in Redis (see
    SessionMemoryStore); this row is what survives Redis TTL expiry --
    session metadata, start/end times, and a final summary once the
    session ends, so "what happened in session X" remains answerable
    long after the live short-term memory has expired.
    """

    __tablename__ = "sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(String(255), nullable=False, index=True)
    user_id = Column(String(255), nullable=True, index=True)

    status = Column(String(50), nullable=False, default="active")  # active, ended
    summary = Column(Text, nullable=True)
    extra_metadata = Column(JSON, default=dict, nullable=False)

    started_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)
    ended_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("idx_sessions_agent_id", "agent_id"),
        Index("idx_sessions_user_id", "user_id"),
        Index("idx_sessions_status", "status"),
    )


__all__ = ["Base", "LongTermMemory", "Session", "DEFAULT_EMBEDDING_DIMENSIONS"]
