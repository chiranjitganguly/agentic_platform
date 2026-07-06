"""Tests for session memory (SessionStore + SessionMessageStore together) against real Postgres+Redis."""

import pytest

from src.schemas import ShortTermMemoryItem


@pytest.mark.asyncio
async def test_start_session_creates_active_record(session_store):
    record = await session_store.start(agent_id="agent-1", user_id="user-1", extra_metadata={"channel": "web"})

    assert record.agent_id == "agent-1"
    assert record.user_id == "user-1"
    assert record.status == "active"
    assert record.ended_at is None


@pytest.mark.asyncio
async def test_get_nonexistent_session_returns_none(session_store):
    assert await session_store.get("00000000-0000-0000-0000-000000000000") is None
    assert await session_store.get("not-a-uuid") is None


@pytest.mark.asyncio
async def test_end_session_records_summary_and_timestamp(session_store):
    record = await session_store.start(agent_id="agent-1", user_id=None, extra_metadata={})
    ended = await session_store.end(str(record.id), summary="Session recap")

    assert ended.status == "ended"
    assert ended.summary == "Session recap"
    assert ended.ended_at is not None


@pytest.mark.asyncio
async def test_end_nonexistent_session_returns_none(session_store):
    assert await session_store.end("00000000-0000-0000-0000-000000000000", summary="x") is None


@pytest.mark.asyncio
async def test_session_messages_survive_independently_of_postgres_record(session_store, session_message_store):
    """The live message buffer (Redis) and the durable record (Postgres) are separate stores.

    This test exercises them together the way the API layer does: a
    session's messages accumulate in Redis while the Postgres record
    tracks only metadata, and ending the session clears Redis but
    leaves the Postgres record (with a summary) queryable.
    """
    record = await session_store.start(agent_id="agent-1", user_id="user-1", extra_metadata={})
    session_id = str(record.id)

    await session_message_store.append(session_id, ShortTermMemoryItem(role="user", content="Hi"))
    await session_message_store.append(session_id, ShortTermMemoryItem(role="assistant", content="Hello!"))

    assert await session_message_store.count(session_id) == 2

    ended = await session_store.end(session_id, summary="Greeting exchanged")
    await session_message_store.clear(session_id)

    assert ended.status == "ended"
    assert ended.summary == "Greeting exchanged"
    assert await session_message_store.count(session_id) == 0

    # The durable record must still be fetchable after the live buffer is gone.
    refetched = await session_store.get(session_id)
    assert refetched is not None
    assert refetched.summary == "Greeting exchanged"


@pytest.mark.asyncio
async def test_session_message_buffer_namespace_does_not_collide_with_short_term(
    session_message_store, short_term_store
):
    """SessionMessageStore and ShortTermMemoryStore use distinct Redis key
    namespaces even if a caller reuses the same identifier for both."""
    shared_id = "shared-identifier"

    await session_message_store.append(shared_id, ShortTermMemoryItem(role="user", content="session message"))
    await short_term_store.append(shared_id, ShortTermMemoryItem(role="user", content="general buffer message"))

    session_messages = await session_message_store.get_all(shared_id)
    general_items, _ = await short_term_store.get(shared_id)

    assert [m.content for m in session_messages] == ["session message"]
    assert [i.content for i in general_items] == ["general buffer message"]
