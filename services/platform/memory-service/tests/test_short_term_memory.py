"""Tests for ShortTermMemoryStore against a real Redis instance."""

import pytest

from src.schemas import ShortTermMemoryItem


def _item(role: str, content: str) -> ShortTermMemoryItem:
    return ShortTermMemoryItem(role=role, content=content)


@pytest.mark.asyncio
async def test_append_and_get_preserves_order(short_term_store):
    await short_term_store.append("conv-1", _item("user", "first"))
    await short_term_store.append("conv-1", _item("assistant", "second"))

    items, ttl = await short_term_store.get("conv-1")

    assert [i.content for i in items] == ["first", "second"]
    assert ttl is not None and ttl > 0


@pytest.mark.asyncio
async def test_get_nonexistent_key_returns_empty(short_term_store):
    items, ttl = await short_term_store.get("does-not-exist")
    assert items == []
    assert ttl is None


@pytest.mark.asyncio
async def test_buffer_trims_to_max_items(short_term_store):
    # fixture configures default_max_items=5
    for i in range(8):
        await short_term_store.append("conv-trim", _item("user", f"message-{i}"))

    items, _ = await short_term_store.get("conv-trim")

    assert len(items) == 5
    # Oldest messages (0, 1, 2) should have been trimmed; the most
    # recent 5 (3-7) are kept, in chronological order.
    assert [i.content for i in items] == [f"message-{n}" for n in range(3, 8)]


@pytest.mark.asyncio
async def test_clear_empties_the_buffer(short_term_store):
    await short_term_store.append("conv-clear", _item("user", "hello"))
    await short_term_store.clear("conv-clear")

    items, ttl = await short_term_store.get("conv-clear")
    assert items == []
    assert ttl is None


@pytest.mark.asyncio
async def test_per_call_max_items_override(short_term_store):
    for i in range(5):
        await short_term_store.append("conv-override", _item("user", f"m{i}"), max_items=2)

    items, _ = await short_term_store.get("conv-override")
    assert len(items) == 2
    assert [i.content for i in items] == ["m3", "m4"]


@pytest.mark.asyncio
async def test_distinct_keys_do_not_interfere(short_term_store):
    await short_term_store.append("conv-a", _item("user", "a-message"))
    await short_term_store.append("conv-b", _item("user", "b-message"))

    items_a, _ = await short_term_store.get("conv-a")
    items_b, _ = await short_term_store.get("conv-b")

    assert [i.content for i in items_a] == ["a-message"]
    assert [i.content for i in items_b] == ["b-message"]
