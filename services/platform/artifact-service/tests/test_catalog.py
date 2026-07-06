"""Tests for ArtifactCatalog (the Postgres-backed catalog layer) against a real Postgres instance."""

import pytest

from src.database import ArtifactAlreadyExistsError
from src.schemas import UpdateArtifactRequest


@pytest.mark.asyncio
async def test_register_and_get(catalog):
    artifact = await catalog.register(
        object_key="report/agent-1/abc-report.txt",
        filename="report.txt",
        content_type="text/plain",
        size_bytes=67,
        checksum_md5="deadbeef",
        agent_id="agent-1",
        user_id="user-1",
        category="report",
        tags=["important"],
        extra_metadata={"source": "upload"},
        description="Q1 report",
    )
    assert artifact.filename == "report.txt"

    fetched = await catalog.get(artifact.id)
    assert fetched.object_key == "report/agent-1/abc-report.txt"


@pytest.mark.asyncio
async def test_register_duplicate_object_key_raises(catalog):
    await catalog.register(
        object_key="dup-key",
        filename="a.txt",
        content_type="text/plain",
        size_bytes=1,
        checksum_md5=None,
        agent_id=None,
        user_id=None,
        category="general",
        tags=[],
        extra_metadata={},
        description=None,
    )
    with pytest.raises(ArtifactAlreadyExistsError):
        await catalog.register(
            object_key="dup-key",
            filename="b.txt",
            content_type="text/plain",
            size_bytes=2,
            checksum_md5=None,
            agent_id=None,
            user_id=None,
            category="general",
            tags=[],
            extra_metadata={},
            description=None,
        )


@pytest.mark.asyncio
async def test_get_nonexistent_returns_none(catalog):
    assert await catalog.get("00000000-0000-0000-0000-000000000000") is None
    assert await catalog.get("not-a-uuid") is None


@pytest.mark.asyncio
async def test_get_by_object_key(catalog):
    await catalog.register(
        object_key="find-me",
        filename="find-me.txt",
        content_type="text/plain",
        size_bytes=1,
        checksum_md5=None,
        agent_id=None,
        user_id=None,
        category="general",
        tags=[],
        extra_metadata={},
        description=None,
    )
    found = await catalog.get_by_object_key("find-me")
    assert found is not None
    assert found.filename == "find-me.txt"
    assert await catalog.get_by_object_key("does-not-exist") is None


@pytest.mark.asyncio
async def test_update_metadata(catalog):
    artifact = await catalog.register(
        object_key="update-me",
        filename="a.txt",
        content_type="text/plain",
        size_bytes=1,
        checksum_md5=None,
        agent_id=None,
        user_id=None,
        category="general",
        tags=["a"],
        extra_metadata={},
        description=None,
    )
    updated = await catalog.update(artifact.id, UpdateArtifactRequest(tags=["a", "b"], description="updated"))
    assert updated.tags == ["a", "b"]
    assert updated.description == "updated"


@pytest.mark.asyncio
async def test_update_nonexistent_returns_none(catalog):
    result = await catalog.update("00000000-0000-0000-0000-000000000000", UpdateArtifactRequest(description="x"))
    assert result is None


@pytest.mark.asyncio
async def test_delete_returns_deleted_entry_then_none(catalog):
    artifact = await catalog.register(
        object_key="delete-me",
        filename="a.txt",
        content_type="text/plain",
        size_bytes=1,
        checksum_md5=None,
        agent_id=None,
        user_id=None,
        category="general",
        tags=[],
        extra_metadata={},
        description=None,
    )
    deleted = await catalog.delete(artifact.id)
    assert deleted.object_key == "delete-me"
    assert await catalog.get(artifact.id) is None
    assert await catalog.delete(artifact.id) is None


@pytest.mark.asyncio
async def test_search_by_free_text_query(catalog):
    await catalog.register(
        object_key="k1",
        filename="quarterly-report.pdf",
        content_type="application/pdf",
        size_bytes=1,
        checksum_md5=None,
        agent_id=None,
        user_id=None,
        category="general",
        tags=[],
        extra_metadata={},
        description=None,
    )
    await catalog.register(
        object_key="k2",
        filename="notes.txt",
        content_type="text/plain",
        size_bytes=1,
        checksum_md5=None,
        agent_id=None,
        user_id=None,
        category="general",
        tags=[],
        extra_metadata={},
        description="unrelated notes",
    )

    results, total = await catalog.search(query="report")
    assert total == 1
    assert results[0].filename == "quarterly-report.pdf"


@pytest.mark.asyncio
async def test_search_scoped_by_agent_and_category(catalog):
    await catalog.register(
        object_key="k1",
        filename="a.txt",
        content_type="text/plain",
        size_bytes=1,
        checksum_md5=None,
        agent_id="agent-a",
        user_id=None,
        category="cat-a",
        tags=[],
        extra_metadata={},
        description=None,
    )
    await catalog.register(
        object_key="k2",
        filename="b.txt",
        content_type="text/plain",
        size_bytes=1,
        checksum_md5=None,
        agent_id="agent-b",
        user_id=None,
        category="cat-b",
        tags=[],
        extra_metadata={},
        description=None,
    )

    results, total = await catalog.search(agent_id="agent-a")
    assert total == 1 and results[0].object_key == "k1"

    results, total = await catalog.search(category="cat-b")
    assert total == 1 and results[0].object_key == "k2"


@pytest.mark.asyncio
async def test_search_by_tags_requires_all_given_tags(catalog):
    await catalog.register(
        object_key="k1",
        filename="a.txt",
        content_type="text/plain",
        size_bytes=1,
        checksum_md5=None,
        agent_id=None,
        user_id=None,
        category="general",
        tags=["x", "y"],
        extra_metadata={},
        description=None,
    )
    await catalog.register(
        object_key="k2",
        filename="b.txt",
        content_type="text/plain",
        size_bytes=1,
        checksum_md5=None,
        agent_id=None,
        user_id=None,
        category="general",
        tags=["x"],
        extra_metadata={},
        description=None,
    )

    results, total = await catalog.search(tags=["x"])
    assert total == 2

    results, total = await catalog.search(tags=["x", "y"])
    assert total == 1 and results[0].object_key == "k1"


@pytest.mark.asyncio
async def test_search_pagination(catalog):
    for i in range(5):
        await catalog.register(
            object_key=f"k{i}",
            filename=f"f{i}.txt",
            content_type="text/plain",
            size_bytes=1,
            checksum_md5=None,
            agent_id=None,
            user_id=None,
            category="general",
            tags=[],
            extra_metadata={},
            description=None,
        )

    page1, total = await catalog.search(limit=2, offset=0)
    page2, _ = await catalog.search(limit=2, offset=2)

    assert total == 5
    assert len(page1) == 2
    assert len(page2) == 2
    assert {a.object_key for a in page1}.isdisjoint({a.object_key for a in page2})
