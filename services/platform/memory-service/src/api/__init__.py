"""API routes for the Memory Service.

Four capabilities, one per router:
  - long_term_router:  durable, searchable memory (Postgres)
  - semantic_router:   pgvector cosine-similarity search over long-term memory
  - short_term_router: bounded, TTL-backed conversational buffers (Redis)
  - session_router:    session lifecycle (Postgres record + Redis live messages)
"""

from typing import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from platform_sdk import get_logger, tracer

from src.database import LongTermMemoryStore, SessionMessageStore, SessionStore, ShortTermMemoryStore
from src.embeddings import EmbeddingError, EmbeddingService
from src.schemas import (
    AppendShortTermMemoryRequest,
    EndSessionRequest,
    LongTermMemoryResponse,
    SemanticSearchRequest,
    SemanticSearchResponse,
    SessionMessageRequest,
    SessionResponse,
    ShortTermMemoryItem,
    ShortTermMemoryResponse,
    StartSessionRequest,
    StoreLongTermMemoryRequest,
    UpdateLongTermMemoryRequest,
)

logger = get_logger(__name__)

long_term_router = APIRouter(prefix="/memory/long-term", tags=["long-term-memory"])
semantic_router = APIRouter(prefix="/memory/search", tags=["semantic-search"])
short_term_router = APIRouter(prefix="/memory/short-term", tags=["short-term-memory"])
session_router = APIRouter(prefix="/memory/sessions", tags=["session-memory"])


async def get_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding a database session scoped to this request.

    Uses Depends(get_session) with an async generator, not a bare
    Depends(Database) or a manually-drained `async for ... : return`
    (both are documented, reproduced bugs from earlier services in this
    platform -- see services/control-plane/mcp-registry/src/api's
    get_session docstring for the session-lifecycle corruption this
    specific pattern avoids).
    """
    pool = request.app.state.postgres_pool
    async for session in pool.get_session():
        yield session


def get_embedding_service(request: Request) -> EmbeddingService:
    """FastAPI dependency retrieving the app-level EmbeddingService."""
    return request.app.state.embedding_service


def get_short_term_store(request: Request) -> ShortTermMemoryStore:
    """FastAPI dependency retrieving the app-level ShortTermMemoryStore."""
    return request.app.state.short_term_store


def get_session_message_store(request: Request) -> SessionMessageStore:
    """FastAPI dependency retrieving the app-level SessionMessageStore."""
    return request.app.state.session_message_store


# ---------------------------------------------------------------------------
# Long-term memory
# ---------------------------------------------------------------------------


@long_term_router.post("", response_model=LongTermMemoryResponse, status_code=status.HTTP_201_CREATED)
async def store_long_term_memory(
    body: StoreLongTermMemoryRequest,
    db_session: AsyncSession = Depends(get_session),
    embedding_service: EmbeddingService = Depends(get_embedding_service),
) -> LongTermMemoryResponse:
    """Store a new long-term memory, optionally generating an embedding for semantic search."""
    with tracer.start_as_current_span("store_long_term_memory"):
        embedding = None
        if body.embed:
            try:
                embedding = await embedding_service.embed(body.content)
            except EmbeddingError as e:
                # A memory is still useful without an embedding (it just
                # won't surface in semantic search until re-embedded),
                # so a failed embedding call shouldn't fail the whole
                # store request -- log and continue without one.
                logger.warning("embedding_generation_failed_storing_without", error=str(e))

        store = LongTermMemoryStore(db_session)
        return await store.store(
            content=body.content,
            agent_id=body.agent_id,
            user_id=body.user_id,
            memory_type=body.memory_type,
            tags=body.tags,
            extra_metadata=body.extra_metadata,
            embedding=embedding,
        )


@long_term_router.get("/{memory_id}", response_model=LongTermMemoryResponse)
async def get_long_term_memory(
    memory_id: str,
    db_session: AsyncSession = Depends(get_session),
) -> LongTermMemoryResponse:
    """Retrieve a long-term memory by ID."""
    with tracer.start_as_current_span("get_long_term_memory"):
        store = LongTermMemoryStore(db_session)
        memory = await store.get(memory_id)
        if memory is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Memory not found: {memory_id}")
        return memory


@long_term_router.patch("/{memory_id}", response_model=LongTermMemoryResponse)
async def update_long_term_memory(
    memory_id: str,
    body: UpdateLongTermMemoryRequest,
    db_session: AsyncSession = Depends(get_session),
    embedding_service: EmbeddingService = Depends(get_embedding_service),
) -> LongTermMemoryResponse:
    """Update a long-term memory's content or metadata."""
    with tracer.start_as_current_span("update_long_term_memory"):
        embedding = None
        if body.content is not None and body.embed:
            try:
                embedding = await embedding_service.embed(body.content)
            except EmbeddingError as e:
                logger.warning("embedding_generation_failed_on_update", error=str(e))

        store = LongTermMemoryStore(db_session)
        memory = await store.update(memory_id, body, embedding)
        if memory is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Memory not found: {memory_id}")
        return memory


@long_term_router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_long_term_memory(memory_id: str, db_session: AsyncSession = Depends(get_session)) -> None:
    """Delete a long-term memory."""
    with tracer.start_as_current_span("delete_long_term_memory"):
        store = LongTermMemoryStore(db_session)
        deleted = await store.delete(memory_id)
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Memory not found: {memory_id}")


# ---------------------------------------------------------------------------
# Semantic search
# ---------------------------------------------------------------------------


@semantic_router.post("", response_model=SemanticSearchResponse)
async def semantic_search(
    body: SemanticSearchRequest,
    db_session: AsyncSession = Depends(get_session),
    embedding_service: EmbeddingService = Depends(get_embedding_service),
) -> SemanticSearchResponse:
    """Search long-term memory by semantic similarity to a natural language query."""
    with tracer.start_as_current_span("semantic_search"):
        try:
            query_embedding = await embedding_service.embed(body.query)
        except EmbeddingError as e:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Could not generate query embedding: {e}",
            ) from e

        store = LongTermMemoryStore(db_session)
        results = await store.semantic_search(
            query_embedding=query_embedding,
            agent_id=body.agent_id,
            user_id=body.user_id,
            memory_type=body.memory_type,
            limit=body.limit,
            min_similarity=body.min_similarity,
        )

        return SemanticSearchResponse(query=body.query, results=results)


# ---------------------------------------------------------------------------
# Short-term memory
# ---------------------------------------------------------------------------


@short_term_router.post("/{key}", status_code=status.HTTP_201_CREATED)
async def append_short_term_memory(
    key: str,
    body: AppendShortTermMemoryRequest,
    store: ShortTermMemoryStore = Depends(get_short_term_store),
) -> dict[str, str]:
    """Append an item to a short-term memory buffer, trimming to the configured max size."""
    with tracer.start_as_current_span("append_short_term_memory"):
        item = ShortTermMemoryItem(role=body.role, content=body.content, extra_metadata=body.extra_metadata)
        await store.append(key, item)
        return {"key": key, "status": "appended"}


@short_term_router.get("/{key}", response_model=ShortTermMemoryResponse)
async def get_short_term_memory(
    key: str,
    store: ShortTermMemoryStore = Depends(get_short_term_store),
) -> ShortTermMemoryResponse:
    """Get the current contents of a short-term memory buffer."""
    with tracer.start_as_current_span("get_short_term_memory"):
        items, ttl = await store.get(key)
        return ShortTermMemoryResponse(
            key=key,
            items=items,
            max_items=store.default_max_items,
            ttl_seconds=ttl,
        )


@short_term_router.delete("/{key}", status_code=status.HTTP_204_NO_CONTENT)
async def clear_short_term_memory(key: str, store: ShortTermMemoryStore = Depends(get_short_term_store)) -> None:
    """Clear a short-term memory buffer entirely."""
    with tracer.start_as_current_span("clear_short_term_memory"):
        await store.clear(key)


# ---------------------------------------------------------------------------
# Session memory
# ---------------------------------------------------------------------------


@session_router.post("", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
async def start_session(
    body: StartSessionRequest,
    db_session: AsyncSession = Depends(get_session),
) -> SessionResponse:
    """Start a new session."""
    with tracer.start_as_current_span("start_session"):
        store = SessionStore(db_session)
        record = await store.start(body.agent_id, body.user_id, body.extra_metadata)
        return _session_to_response(record, message_count=0)


@session_router.get("/{session_id}", response_model=SessionResponse)
async def get_session_details(
    session_id: str,
    db_session: AsyncSession = Depends(get_session),
    message_store: SessionMessageStore = Depends(get_session_message_store),
) -> SessionResponse:
    """Get a session's details, including its current live message count."""
    with tracer.start_as_current_span("get_session_details"):
        store = SessionStore(db_session)
        record = await store.get(session_id)
        if record is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Session not found: {session_id}")

        message_count = await message_store.count(session_id)
        return _session_to_response(record, message_count)


@session_router.post("/{session_id}/messages", status_code=status.HTTP_201_CREATED)
async def add_session_message(
    session_id: str,
    body: SessionMessageRequest,
    db_session: AsyncSession = Depends(get_session),
    message_store: SessionMessageStore = Depends(get_session_message_store),
) -> dict[str, str]:
    """Append a message to a session's live conversation history."""
    with tracer.start_as_current_span("add_session_message"):
        store = SessionStore(db_session)
        record = await store.get(session_id)
        if record is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Session not found: {session_id}")
        if record.status != "active":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Session is not active: {session_id}")

        item = ShortTermMemoryItem(role=body.role, content=body.content, extra_metadata=body.extra_metadata)
        await message_store.append(session_id, item)
        return {"session_id": session_id, "status": "appended"}


@session_router.get("/{session_id}/messages", response_model=list[ShortTermMemoryItem])
async def get_session_messages(
    session_id: str,
    db_session: AsyncSession = Depends(get_session),
    message_store: SessionMessageStore = Depends(get_session_message_store),
) -> list[ShortTermMemoryItem]:
    """Get a session's full live conversation history."""
    with tracer.start_as_current_span("get_session_messages"):
        store = SessionStore(db_session)
        record = await store.get(session_id)
        if record is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Session not found: {session_id}")

        return await message_store.get_all(session_id)


@session_router.post("/{session_id}/end", response_model=SessionResponse)
async def end_session(
    session_id: str,
    body: EndSessionRequest,
    db_session: AsyncSession = Depends(get_session),
    message_store: SessionMessageStore = Depends(get_session_message_store),
) -> SessionResponse:
    """End a session, optionally recording a summary, and clear its live message buffer.

    The durable Session record (with the summary, if provided) remains
    queryable indefinitely; only the live Redis message buffer is
    cleared, since that's the transient part.
    """
    with tracer.start_as_current_span("end_session"):
        store = SessionStore(db_session)

        message_count = await message_store.count(session_id)
        record = await store.end(session_id, body.summary)
        if record is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Session not found: {session_id}")

        await message_store.clear(session_id)

        return _session_to_response(record, message_count)


def _session_to_response(record, message_count: int) -> SessionResponse:
    """Convert a Session ORM row + live message count into the response schema."""
    return SessionResponse(
        id=str(record.id),
        agent_id=record.agent_id,
        user_id=record.user_id,
        status=record.status,
        summary=record.summary,
        extra_metadata=record.extra_metadata,
        started_at=record.started_at,
        ended_at=record.ended_at,
        message_count=message_count,
    )


router = APIRouter()
router.include_router(long_term_router)
router.include_router(semantic_router)
router.include_router(short_term_router)
router.include_router(session_router)

__all__ = ["router"]
