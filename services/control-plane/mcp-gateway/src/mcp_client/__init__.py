"""MCP client wrapper: connection lifecycle, tool discovery, and invocation.

Wraps the official `mcp` Python SDK's streamable-HTTP transport and
ClientSession, translating MCP's own error surface (CallToolResult with
isError=True, McpError, connection failures) into the gateway's own
exception types so the API layer has one place to map errors to HTTP
responses.

A fresh ClientSession is opened per call rather than held open
indefinitely. MCP streamable-HTTP sessions are cheap to establish and
this avoids the class of long-lived-connection bugs (stale sessions
after a server restart, one bad session poisoning all future calls)
that a persistent-session-pool design would introduce for comparatively
little benefit at gateway-level tool-call volumes.
"""

from typing import Any, Optional

import anyio
from mcp import ClientSession, McpError
from mcp.client.streamable_http import streamablehttp_client
from mcp.types import Tool as MCPTool

from platform_sdk import get_logger

from src.config import MCPServerConfig

logger = get_logger(__name__)


class MCPClientError(Exception):
    """Base error for MCP client operations."""


class MCPServerUnavailableError(MCPClientError):
    """Raised when the MCP server cannot be reached or the connection fails."""


class MCPServerAuthError(MCPClientError):
    """Raised when the MCP server rejects our credentials."""


class MCPToolExecutionError(MCPClientError):
    """Raised when a tool call completes but the tool itself reported an error."""

    def __init__(self, message: str, tool_name: str) -> None:
        """Initialize with the tool's own error message.

        Args:
            message: Error message reported by the tool/server
            tool_name: Name of the tool that failed
        """
        super().__init__(message)
        self.tool_name = tool_name


class MCPTimeoutError(MCPClientError):
    """Raised when a request to the MCP server exceeds its timeout."""


class MCPClient:
    """Client for a single registered MCP server.

    One instance per server in the registry. Each method opens its own
    transport + session for the duration of the call.
    """

    def __init__(self, server_config: MCPServerConfig) -> None:
        """Initialize the client for a specific server.

        Args:
            server_config: Connection details for the target MCP server
        """
        self.server_config = server_config

    def _headers(self) -> dict[str, str]:
        """Build request headers, including the server's API key if configured."""
        headers = {}
        if self.server_config.api_key:
            headers["X-API-Key"] = self.server_config.api_key
        return headers

    async def list_tools(self) -> list[MCPTool]:
        """Fetch the list of tools this server currently exposes.

        Returns:
            List of MCP Tool definitions (name, description, input schema)

        Raises:
            MCPServerUnavailableError: Connection/transport failure
            MCPServerAuthError: Server rejected the API key
            MCPTimeoutError: Request exceeded the server's configured timeout
        """
        try:
            with anyio.fail_after(self.server_config.timeout_seconds):
                async with streamablehttp_client(self.server_config.url, headers=self._headers()) as (
                    read,
                    write,
                    _,
                ):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        result = await session.list_tools()
                        return result.tools

        except TimeoutError as e:
            raise MCPTimeoutError(
                f"Timed out listing tools from server '{self.server_config.id}' "
                f"after {self.server_config.timeout_seconds}s"
            ) from e
        except McpError as e:
            raise self._map_mcp_error(e) from e
        except Exception as e:  # noqa: BLE001 - network/transport errors vary widely
            self._raise_for_connection_error(e)

    async def call_tool(self, tool_name: str, args: dict[str, Any]) -> Any:
        """Invoke a tool on this server.

        Args:
            tool_name: Name of the tool as reported by the server (not namespaced)
            args: Tool arguments

        Returns:
            The tool's result content

        Raises:
            MCPServerUnavailableError: Connection/transport failure
            MCPServerAuthError: Server rejected the API key
            MCPToolExecutionError: The tool ran but reported a failure
            MCPTimeoutError: Request exceeded the server's configured timeout
        """
        # Note: the tool-error branch below deliberately does NOT raise
        # MCPToolExecutionError from inside the nested `async with`
        # blocks. anyio's streamablehttp_client/ClientSession manage
        # internal task groups; raising while they're still open gets
        # re-wrapped as an ExceptionGroup/BaseExceptionGroup on unwind,
        # which the `except MCPToolExecutionError: raise` below can't
        # catch (the exception type at that point is ExceptionGroup,
        # not MCPToolExecutionError), so it fell through to the generic
        # `except Exception` handler and was misreported as a connection
        # failure. Instead, the error is captured as plain data here and
        # raised only after both context managers have exited cleanly.
        tool_error: Optional[str] = None
        tool_result: Any = None

        try:
            with anyio.fail_after(self.server_config.timeout_seconds):
                async with streamablehttp_client(self.server_config.url, headers=self._headers()) as (
                    read,
                    write,
                    _,
                ):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        result = await session.call_tool(tool_name, args)

                        if result.isError:
                            tool_error = self._extract_text(result.content)
                        else:
                            tool_result = self._extract_content(result.content)

        except TimeoutError as e:
            raise MCPTimeoutError(
                f"Timed out calling tool '{tool_name}' on server "
                f"'{self.server_config.id}' after {self.server_config.timeout_seconds}s"
            ) from e
        except McpError as e:
            raise self._map_mcp_error(e) from e
        except Exception as e:  # noqa: BLE001 - network/transport errors vary widely
            self._raise_for_connection_error(e)

        if tool_error is not None:
            raise MCPToolExecutionError(tool_error, tool_name=tool_name)

        return tool_result

    def _map_mcp_error(self, error: McpError) -> MCPClientError:
        """Translate a protocol-level McpError into our exception hierarchy."""
        message = str(error)
        if "unauthorized" in message.lower() or "401" in message:
            return MCPServerAuthError(f"Server '{self.server_config.id}' rejected credentials: {message}")
        return MCPServerUnavailableError(f"Server '{self.server_config.id}' returned a protocol error: {message}")

    def _raise_for_connection_error(self, error: BaseException) -> None:
        """Raise the appropriate MCPClientError for a low-level connection failure.

        anyio's streamablehttp_client/ClientSession run inside nested
        task groups, so the underlying cause (e.g. an httpx
        HTTPStatusError for a 401) usually arrives wrapped in one or
        more ExceptionGroup/BaseExceptionGroup layers whose own
        top-level message is just "unhandled errors in a TaskGroup
        (N sub-exception(s))" -- it never contains "401" itself.
        Checking only str(error) here would never detect an auth
        failure, so we walk .exceptions recursively to find the real
        cause before classifying.
        """
        message = str(error)
        root_cause = self._find_root_cause(error)
        root_message = str(root_cause)

        logger.error(
            "MCP server connection failed",
            server_id=self.server_config.id,
            url=self.server_config.url,
            error=message,
            root_cause=root_message,
        )

        if "401" in root_message or "unauthorized" in root_message.lower():
            raise MCPServerAuthError(
                f"Server '{self.server_config.id}' rejected credentials: {root_message}"
            ) from error
        raise MCPServerUnavailableError(f"Could not reach server '{self.server_config.id}': {root_message}") from error

    @staticmethod
    def _find_root_cause(error: BaseException) -> BaseException:
        """Walk nested ExceptionGroup/BaseExceptionGroup layers to the first real cause.

        Takes the first sub-exception at each level, which is
        sufficient here since these task groups only ever run a single
        inner task (one HTTP connection attempt), so there is at most
        one meaningful sub-exception per group in practice.
        """
        current = error
        while hasattr(current, "exceptions") and current.exceptions:  # type: ignore[attr-defined]
            current = current.exceptions[0]  # type: ignore[attr-defined]
        return current

    @staticmethod
    def _extract_text(content: list[Any]) -> str:
        """Extract concatenated text from MCP content blocks, for error messages."""
        parts = [getattr(block, "text", str(block)) for block in content]
        return " ".join(parts) if parts else "Tool execution failed with no error detail"

    @staticmethod
    def _extract_content(content: list[Any]) -> Any:
        """Extract a JSON-friendly result from MCP content blocks.

        Text blocks are returned as their raw text (attempting JSON
        decoding since many tools return structured data as a JSON
        string); a single text block is unwrapped rather than left in a
        one-element list, matching typical caller expectations.
        """
        import json

        texts = []
        for block in content:
            text = getattr(block, "text", None)
            if text is not None:
                try:
                    texts.append(json.loads(text))
                except json.JSONDecodeError:
                    texts.append(text)
            else:
                texts.append(str(block))

        if len(texts) == 1:
            return texts[0]
        return texts


class MCPClientPool:
    """Registry of MCPClient instances, one per configured server."""

    def __init__(self, server_configs: list[MCPServerConfig]) -> None:
        """Initialize the pool from a list of server configurations.

        Args:
            server_configs: Servers to register
        """
        self._clients: dict[str, MCPClient] = {config.id: MCPClient(config) for config in server_configs}

    def get(self, server_id: str) -> Optional[MCPClient]:
        """Get the client for a given server ID, or None if not registered."""
        return self._clients.get(server_id)

    def server_ids(self) -> list[str]:
        """List all registered server IDs."""
        return list(self._clients.keys())

    def all_clients(self) -> list[tuple[str, MCPClient]]:
        """List all (server_id, client) pairs."""
        return list(self._clients.items())


__all__ = [
    "MCPClient",
    "MCPClientPool",
    "MCPClientError",
    "MCPServerUnavailableError",
    "MCPServerAuthError",
    "MCPToolExecutionError",
    "MCPTimeoutError",
]
