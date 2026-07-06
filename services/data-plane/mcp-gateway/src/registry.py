"""Tool registry: discovers and caches tool schemas across all registered servers.

This is the gateway's "tool abstraction" layer. Callers work with a flat
namespace of tool_id -> schema without knowing which MCP server backs a
tool, its transport, or its authentication requirements. Per CLAUDE.md,
this is what lets the MCP Gateway "auto-discover and route invocations"
and prevents agents from needing to know about individual MCP servers.
"""

import asyncio
import time
from typing import Optional

from platform_sdk import get_logger

from src.mcp_client import MCPClientError, MCPClientPool
from src.models import ToolSchema

logger = get_logger(__name__)


class ToolRegistry:
    """Discovers tools from all registered MCP servers and caches the results."""

    def __init__(self, client_pool: MCPClientPool, cache_ttl_seconds: float = 60.0) -> None:
        """Initialize the registry.

        Args:
            client_pool: Pool of MCP clients for all registered servers
            cache_ttl_seconds: How long a discovery result is cached before refresh
        """
        self.client_pool = client_pool
        self.cache_ttl_seconds = cache_ttl_seconds
        self._tools_by_id: dict[str, ToolSchema] = {}
        self._last_refresh: float = 0.0
        self._refresh_lock = asyncio.Lock()

    @staticmethod
    def make_tool_id(server_id: str, tool_name: str) -> str:
        """Build the namespaced tool ID for a given server + tool name."""
        return f"{server_id}.{tool_name}"

    async def refresh(self, force: bool = False) -> None:
        """Re-query all registered servers for their current tool lists.

        Servers that fail to respond are skipped (their previously
        cached tools remain available) rather than failing the whole
        refresh, since one unreachable MCP server shouldn't take down
        discovery for every other server.

        Args:
            force: Refresh even if the cache hasn't expired
        """
        async with self._refresh_lock:
            if not force and (time.monotonic() - self._last_refresh) < self.cache_ttl_seconds:
                return

            discovered: dict[str, ToolSchema] = {}

            for server_id, client in self.client_pool.all_clients():
                try:
                    tools = await client.list_tools()
                except MCPClientError as e:
                    logger.warning(
                        "Failed to discover tools from server, keeping previous cache entries",
                        server_id=server_id,
                        error=str(e),
                    )
                    # Preserve any previously known tools for this server so a
                    # transient outage doesn't erase its tools from the registry.
                    for tool_id, schema in self._tools_by_id.items():
                        if schema.server_id == server_id:
                            discovered[tool_id] = schema
                    continue

                for tool in tools:
                    tool_id = self.make_tool_id(server_id, tool.name)
                    discovered[tool_id] = ToolSchema(
                        tool_id=tool_id,
                        server_id=server_id,
                        name=tool.name,
                        description=tool.description,
                        input_schema=tool.inputSchema or {},
                    )

            self._tools_by_id = discovered
            self._last_refresh = time.monotonic()
            logger.info("Tool registry refreshed", tool_count=len(discovered))

    async def list_tools(self) -> list[ToolSchema]:
        """List all currently known tools, refreshing the cache if it's stale."""
        await self.refresh()
        return list(self._tools_by_id.values())

    async def get_tool(self, tool_id: str) -> Optional[ToolSchema]:
        """Look up a tool by its namespaced ID, refreshing the cache if it's stale.

        Args:
            tool_id: Namespaced tool ID, e.g. "echo-tools.echo"

        Returns:
            The tool's schema, or None if not found on any registered server
        """
        await self.refresh()
        return self._tools_by_id.get(tool_id)


__all__ = ["ToolRegistry"]
