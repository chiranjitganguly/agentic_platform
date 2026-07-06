"""Tests for MCPClient against a real echo-tools MCP server subprocess."""

import pytest

from src.config import MCPServerConfig
from src.mcp_client import (
    MCPClient,
    MCPServerAuthError,
    MCPServerUnavailableError,
    MCPToolExecutionError,
)


def _config(echo_server_url: str, api_key: str, **overrides) -> MCPServerConfig:
    return MCPServerConfig(
        id="echo-tools",
        url=f"{echo_server_url}/mcp",
        api_key=api_key,
        **overrides,
    )


@pytest.mark.asyncio
async def test_list_tools_returns_all_registered_tools(echo_server_url, echo_server_api_key):
    client = MCPClient(_config(echo_server_url, echo_server_api_key))
    tools = await client.list_tools()
    names = {t.name for t in tools}
    assert names == {"echo", "get_current_time", "word_count"}


@pytest.mark.asyncio
async def test_call_tool_echo_returns_input_unchanged(echo_server_url, echo_server_api_key):
    client = MCPClient(_config(echo_server_url, echo_server_api_key))
    result = await client.call_tool("echo", {"text": "hello"})
    assert result == "hello"


@pytest.mark.asyncio
async def test_call_tool_word_count_returns_structured_result(echo_server_url, echo_server_api_key):
    client = MCPClient(_config(echo_server_url, echo_server_api_key))
    result = await client.call_tool("word_count", {"text": "one two three"})
    assert result == {"word_count": 3, "character_count": 13, "line_count": 1}


@pytest.mark.asyncio
async def test_call_tool_with_invalid_args_raises_tool_execution_error(echo_server_url, echo_server_api_key):
    client = MCPClient(_config(echo_server_url, echo_server_api_key))
    with pytest.raises(MCPToolExecutionError):
        await client.call_tool("get_current_time", {"timezone_name": "PST"})


@pytest.mark.asyncio
async def test_wrong_api_key_raises_auth_error_not_unavailable(echo_server_url):
    client = MCPClient(_config(echo_server_url, "wrong-key"))
    with pytest.raises(MCPServerAuthError):
        await client.list_tools()


@pytest.mark.asyncio
async def test_unreachable_server_raises_unavailable_error(unused_tcp_port_factory=None):
    client = MCPClient(
        MCPServerConfig(
            id="dead-server",
            url="http://127.0.0.1:19999/mcp",
            api_key="x",
            timeout_seconds=2.0,
        )
    )
    with pytest.raises(MCPServerUnavailableError):
        await client.list_tools()
