"""Tests for MCPRegistryRepository against a real Postgres instance."""

import pytest

from src.database import MCPRegistryRepository, ServerAlreadyExistsError, ServerNotFoundError
from src.schemas import (
    HealthUpdateRequest,
    PublishVersionRequest,
    RegisterServerRequest,
    RegisterToolInput,
    UpdateServerRequest,
)


def _register_request(**overrides) -> RegisterServerRequest:
    defaults = dict(
        name="echo-tools",
        version="1.0.0",
        description="Sample echo tools MCP server",
        endpoint_url="http://echo-tools-mcp-server:8000/mcp",
        owner_id="user-1",
        owner_name="Alice",
        owner_email="alice@example.com",
        tags=["sample", "text-utils"],
        tools=[
            RegisterToolInput(name="echo", description="Echo back text", input_schema={"type": "object"}),
            RegisterToolInput(name="word_count", description="Count words", input_schema={"type": "object"}),
        ],
    )
    defaults.update(overrides)
    return RegisterServerRequest(**defaults)


@pytest.mark.asyncio
async def test_register_server_creates_server_version_and_tools(session):
    repo = MCPRegistryRepository(session)
    server = await repo.register_server(_register_request())

    assert server.name == "echo-tools"
    assert server.tool_count == 2
    assert server.current_version.version == "1.0.0"
    assert server.health.status == "unknown"


@pytest.mark.asyncio
async def test_register_duplicate_name_raises(session):
    repo = MCPRegistryRepository(session)
    await repo.register_server(_register_request())

    with pytest.raises(ServerAlreadyExistsError):
        await repo.register_server(_register_request())


@pytest.mark.asyncio
async def test_get_server_by_id_and_name(session):
    repo = MCPRegistryRepository(session)
    registered = await repo.register_server(_register_request())

    by_id = await repo.get_server(registered.id)
    by_name = await repo.get_server_by_name("echo-tools")

    assert by_id is not None and by_id.id == registered.id
    assert by_name is not None and by_name.id == registered.id


@pytest.mark.asyncio
async def test_get_server_returns_none_for_unknown_id(session):
    repo = MCPRegistryRepository(session)
    assert await repo.get_server("00000000-0000-0000-0000-000000000000") is None
    assert await repo.get_server("not-a-uuid") is None


@pytest.mark.asyncio
async def test_search_servers_by_query_and_tag(session):
    repo = MCPRegistryRepository(session)
    await repo.register_server(_register_request())

    by_query, total_query = await repo.search_servers(query="echo")
    assert total_query == 1 and by_query[0].name == "echo-tools"

    by_tag, total_tag = await repo.search_servers(tags=["sample"])
    assert total_tag == 1

    no_match, total_none = await repo.search_servers(query="nonexistent")
    assert total_none == 0 and no_match == []


@pytest.mark.asyncio
async def test_search_tools_namespaces_by_server_name(session):
    repo = MCPRegistryRepository(session)
    await repo.register_server(_register_request())

    tools, total = await repo.search_tools(query="echo")
    assert total == 1
    assert tools[0].tool_id == "echo-tools.echo"

    all_tools, all_total = await repo.search_tools()
    assert all_total == 2


@pytest.mark.asyncio
async def test_publish_version_replaces_tool_catalog(session):
    repo = MCPRegistryRepository(session)
    server = await repo.register_server(_register_request())

    updated = await repo.publish_version(
        server.id,
        PublishVersionRequest(
            version="2.0.0",
            changelog="Removed word_count, added reverse",
            tools=[
                RegisterToolInput(name="echo", description="v2", input_schema={}),
                RegisterToolInput(name="reverse", description="Reverse text", input_schema={}),
            ],
        ),
    )

    assert updated.current_version.version == "2.0.0"
    assert updated.tool_count == 2

    tools, total = await repo.search_tools()
    names = {t.name for t in tools}
    assert names == {"echo", "reverse"}, "old version's word_count tool should no longer be current"


@pytest.mark.asyncio
async def test_publish_version_for_unknown_server_raises(session):
    repo = MCPRegistryRepository(session)
    with pytest.raises(ServerNotFoundError):
        await repo.publish_version(
            "00000000-0000-0000-0000-000000000000",
            PublishVersionRequest(version="1.0.0"),
        )


@pytest.mark.asyncio
async def test_version_history_newest_first(session):
    repo = MCPRegistryRepository(session)
    server = await repo.register_server(_register_request())
    await repo.publish_version(server.id, PublishVersionRequest(version="2.0.0"))
    await repo.publish_version(server.id, PublishVersionRequest(version="3.0.0"))

    history = await repo.get_version_history(server.id)
    assert [v.version for v in history] == ["3.0.0", "2.0.0", "1.0.0"]


@pytest.mark.asyncio
async def test_update_server_metadata(session):
    repo = MCPRegistryRepository(session)
    server = await repo.register_server(_register_request())

    updated = await repo.update_server(server.id, UpdateServerRequest(description="new description"))
    assert updated.description == "new description"
    # Unset fields should remain unchanged
    assert updated.endpoint_url == server.endpoint_url


@pytest.mark.asyncio
async def test_update_health_reflected_in_discovery(session):
    repo = MCPRegistryRepository(session)
    server = await repo.register_server(_register_request())

    updated = await repo.update_health(server.id, HealthUpdateRequest(status="healthy", message="all good"))
    assert updated is True

    refreshed = await repo.get_server(server.id)
    assert refreshed.health.status == "healthy"
    assert refreshed.health.message == "all good"


@pytest.mark.asyncio
async def test_delete_server_removes_it(session):
    repo = MCPRegistryRepository(session)
    server = await repo.register_server(_register_request())

    assert await repo.delete_server(server.id) is True
    assert await repo.get_server(server.id) is None
    # Deleting again is a no-op, not an error
    assert await repo.delete_server(server.id) is False
