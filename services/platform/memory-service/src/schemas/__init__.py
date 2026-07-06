"""API request/response schemas for the Memory Service."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Long-term memory
# ---------------------------------------------------------------------------


class StoreLongTermMemoryRequest(BaseModel):
    """Request to store a new long-term memory entry."""

    content: str = Field(..., description="The memory content, in natural language")
    agent_id: Optional[str] = Field(None, description="Owning agent, if scoped to one")
    user_id: Optional[str] = Field(None, description="Owning user, if scoped to one")
    memory_type: str = Field(default="fact", description="Category: fact, preference, decision, etc.")
    tags: list[str] = Field(default_factory=list, description="Searchable tags")
    extra_metadata: dict[str, Any] = Field(default_factory=dict, description="Additional structured metadata")
    embed: bool = Field(
        default=True,
        description="Whether to generate an embedding for semantic search. Set False to skip the LLM call.",
    )


class LongTermMemoryResponse(BaseModel):
    """A stored long-term memory entry."""

    id: str
    content: str
    agent_id: Optional[str]
    user_id: Optional[str]
    memory_type: str
    tags: list[str]
    extra_metadata: dict[str, Any]
    access_count: int
    has_embedding: bool = Field(..., description="Whether this memory has a vector embedding (searchable semantically)")
    created_at: datetime
    updated_at: datetime


class UpdateLongTermMemoryRequest(BaseModel):
    """Request to update an existing long-term memory's content or metadata."""

    content: Optional[str] = Field(None, description="New content; re-embedded if embed=True")
    tags: Optional[list[str]] = None
    extra_metadata: Optional[dict[str, Any]] = None
    embed: bool = Field(default=True, description="Re-generate the embedding if content changed")


class SemanticSearchRequest(BaseModel):
    """Request to search long-term memory by semantic similarity."""

    query: str = Field(..., description="Natural language query to search for")
    agent_id: Optional[str] = Field(None, description="Restrict search to this agent's memories")
    user_id: Optional[str] = Field(None, description="Restrict search to this user's memories")
    memory_type: Optional[str] = Field(None, description="Restrict search to this memory type")
    limit: int = Field(default=10, ge=1, le=100, description="Maximum results")
    min_similarity: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Minimum cosine similarity (0=unrelated, 1=identical) to include a result",
    )


class SemanticSearchResult(BaseModel):
    """A single semantic search hit."""

    memory: LongTermMemoryResponse
    similarity: float = Field(..., description="Cosine similarity to the query, 0-1")


class SemanticSearchResponse(BaseModel):
    """Semantic search results, ranked by similarity descending."""

    query: str
    results: list[SemanticSearchResult]


# ---------------------------------------------------------------------------
# Short-term memory
# ---------------------------------------------------------------------------


class ShortTermMemoryItem(BaseModel):
    """A single short-term memory entry (e.g. one conversational turn)."""

    role: str = Field(..., description="e.g. 'user', 'assistant', 'system'")
    content: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now())
    extra_metadata: dict[str, Any] = Field(default_factory=dict)


class AppendShortTermMemoryRequest(BaseModel):
    """Request to append an item to a short-term memory buffer."""

    role: str = Field(..., description="e.g. 'user', 'assistant', 'system'")
    content: str
    extra_metadata: dict[str, Any] = Field(default_factory=dict)


class ShortTermMemoryResponse(BaseModel):
    """The current contents of a short-term memory buffer."""

    key: str = Field(..., description="Buffer identifier (typically a session or conversation ID)")
    items: list[ShortTermMemoryItem]
    max_items: int
    ttl_seconds: Optional[int] = Field(None, description="Remaining TTL in seconds, or None if no expiry is set")


# ---------------------------------------------------------------------------
# Session memory
# ---------------------------------------------------------------------------


class StartSessionRequest(BaseModel):
    """Request to start a new session."""

    agent_id: str = Field(..., description="Agent this session belongs to")
    user_id: Optional[str] = Field(None, description="User this session belongs to, if applicable")
    extra_metadata: dict[str, Any] = Field(default_factory=dict)


class SessionResponse(BaseModel):
    """A session's durable record."""

    id: str
    agent_id: str
    user_id: Optional[str]
    status: str
    summary: Optional[str]
    extra_metadata: dict[str, Any]
    started_at: datetime
    ended_at: Optional[datetime]
    message_count: int = Field(..., description="Number of messages currently in this session's short-term buffer")


class EndSessionRequest(BaseModel):
    """Request to end a session, optionally recording a summary."""

    summary: Optional[str] = Field(None, description="Final summary of the session, if any")


class SessionMessageRequest(BaseModel):
    """Request to append a message to a session's conversation history."""

    role: str = Field(..., description="e.g. 'user', 'assistant', 'system'")
    content: str
    extra_metadata: dict[str, Any] = Field(default_factory=dict)


__all__ = [
    "StoreLongTermMemoryRequest",
    "LongTermMemoryResponse",
    "UpdateLongTermMemoryRequest",
    "SemanticSearchRequest",
    "SemanticSearchResult",
    "SemanticSearchResponse",
    "ShortTermMemoryItem",
    "AppendShortTermMemoryRequest",
    "ShortTermMemoryResponse",
    "StartSessionRequest",
    "SessionResponse",
    "EndSessionRequest",
    "SessionMessageRequest",
]
