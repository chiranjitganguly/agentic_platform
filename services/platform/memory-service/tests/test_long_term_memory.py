"""Tests for LongTermMemoryStore, including semantic search, against real Postgres+pgvector."""

import pytest

from src.models import DEFAULT_EMBEDDING_DIMENSIONS
from src.schemas import UpdateLongTermMemoryRequest


def _embedding(primary: float, secondary: float) -> list[float]:
    """Build a 2-axis test embedding: dim 0 and dim 1 carry signal, the rest is flat background.

    A one-hot-style vector (single 1.0, rest zeros) gives every pair of
    distinct "on" dimensions equal cosine similarity to each other,
    which can't distinguish "closely related" from "unrelated" -- this
    graduated version can.
    """
    vec = [0.01] * DEFAULT_EMBEDDING_DIMENSIONS
    vec[0] = primary
    vec[1] = secondary
    return vec


@pytest.mark.asyncio
async def test_store_and_get(long_term_store):
    stored = await long_term_store.store(
        content="The user prefers dark mode",
        agent_id="agent-1",
        user_id="user-1",
        memory_type="preference",
        tags=["ui"],
        extra_metadata={"source": "settings"},
        embedding=None,
    )
    assert stored.has_embedding is False
    assert stored.access_count == 0

    fetched = await long_term_store.get(stored.id)
    assert fetched.content == "The user prefers dark mode"
    assert fetched.access_count == 1, "get() should increment access_count by default"


@pytest.mark.asyncio
async def test_get_nonexistent_returns_none(long_term_store):
    assert await long_term_store.get("00000000-0000-0000-0000-000000000000") is None
    assert await long_term_store.get("not-a-uuid") is None


@pytest.mark.asyncio
async def test_get_without_tracking_access_does_not_increment(long_term_store):
    stored = await long_term_store.store(
        content="test",
        agent_id=None,
        user_id=None,
        memory_type="fact",
        tags=[],
        extra_metadata={},
        embedding=None,
    )
    fetched = await long_term_store.get(stored.id, track_access=False)
    assert fetched.access_count == 0


@pytest.mark.asyncio
async def test_update_content_and_tags(long_term_store):
    stored = await long_term_store.store(
        content="original",
        agent_id=None,
        user_id=None,
        memory_type="fact",
        tags=["a"],
        extra_metadata={},
        embedding=None,
    )

    updated = await long_term_store.update(
        stored.id,
        UpdateLongTermMemoryRequest(content="revised", tags=["a", "b"], embed=False),
        embedding=None,
    )
    assert updated.content == "revised"
    assert updated.tags == ["a", "b"]


@pytest.mark.asyncio
async def test_update_nonexistent_returns_none(long_term_store):
    result = await long_term_store.update(
        "00000000-0000-0000-0000-000000000000",
        UpdateLongTermMemoryRequest(content="x"),
        embedding=None,
    )
    assert result is None


@pytest.mark.asyncio
async def test_delete_removes_memory(long_term_store):
    stored = await long_term_store.store(
        content="to be deleted",
        agent_id=None,
        user_id=None,
        memory_type="fact",
        tags=[],
        extra_metadata={},
        embedding=None,
    )
    assert await long_term_store.delete(stored.id) is True
    assert await long_term_store.get(stored.id) is None
    assert await long_term_store.delete(stored.id) is False


@pytest.mark.asyncio
async def test_semantic_search_ranks_by_similarity(long_term_store):
    hiking = await long_term_store.store(
        content="The user likes hiking in the mountains",
        agent_id="agent-search",
        user_id=None,
        memory_type="fact",
        tags=[],
        extra_metadata={},
        embedding=_embedding(1.0, 0.0),
    )
    food = await long_term_store.store(
        content="The user's favorite food is pizza",
        agent_id="agent-search",
        user_id=None,
        memory_type="fact",
        tags=[],
        extra_metadata={},
        embedding=_embedding(0.0, 1.0),
    )
    trails = await long_term_store.store(
        content="The user enjoys mountain trails and nature walks",
        agent_id="agent-search",
        user_id=None,
        memory_type="fact",
        tags=[],
        extra_metadata={},
        embedding=_embedding(0.8, 0.1),
    )

    results = await long_term_store.semantic_search(
        query_embedding=_embedding(1.0, 0.0),
        agent_id="agent-search",
    )

    assert [r.memory.id for r in results] == [hiking.id, trails.id, food.id]
    assert results[0].similarity > results[1].similarity > results[2].similarity


@pytest.mark.asyncio
async def test_semantic_search_min_similarity_filters_weak_matches(long_term_store):
    await long_term_store.store(
        content="close match",
        agent_id="agent-filter",
        user_id=None,
        memory_type="fact",
        tags=[],
        extra_metadata={},
        embedding=_embedding(1.0, 0.0),
    )
    await long_term_store.store(
        content="unrelated",
        agent_id="agent-filter",
        user_id=None,
        memory_type="fact",
        tags=[],
        extra_metadata={},
        embedding=_embedding(0.0, 1.0),
    )

    unfiltered = await long_term_store.semantic_search(query_embedding=_embedding(1.0, 0.0), agent_id="agent-filter")
    filtered = await long_term_store.semantic_search(
        query_embedding=_embedding(1.0, 0.0), agent_id="agent-filter", min_similarity=0.9
    )

    assert len(unfiltered) == 2
    assert len(filtered) == 1


@pytest.mark.asyncio
async def test_semantic_search_scoped_by_agent_id(long_term_store):
    await long_term_store.store(
        content="agent A's memory",
        agent_id="agent-a",
        user_id=None,
        memory_type="fact",
        tags=[],
        extra_metadata={},
        embedding=_embedding(1.0, 0.0),
    )

    results = await long_term_store.semantic_search(query_embedding=_embedding(1.0, 0.0), agent_id="agent-b")
    assert results == []


@pytest.mark.asyncio
async def test_semantic_search_excludes_memories_without_embeddings(long_term_store):
    await long_term_store.store(
        content="no embedding",
        agent_id="agent-noembed",
        user_id=None,
        memory_type="fact",
        tags=[],
        extra_metadata={},
        embedding=None,
    )
    results = await long_term_store.semantic_search(query_embedding=_embedding(1.0, 0.0), agent_id="agent-noembed")
    assert results == []
