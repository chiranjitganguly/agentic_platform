"""MCP Gateway configuration.

Servers are configured via a single environment variable,
MCP_SERVERS, containing a JSON array so the gateway can register an
arbitrary number of MCP servers without code changes:

    MCP_SERVERS='[
      {"id": "echo-tools", "url": "http://echo-tools-mcp:8000/mcp", "api_key": "..."}
    ]'

This mirrors CLAUDE.md's "MCP Gateway auto-discovers and routes
invocations" workflow: registering a new MCP server is a configuration
change, not a code change.
"""

import json
import os
from typing import Optional

from pydantic import BaseModel, Field


class MCPServerConfig(BaseModel):
    """Configuration for a single registered MCP server."""

    id: str = Field(..., description="Unique server ID, used as a namespace for its tools")
    url: str = Field(..., description="MCP server streamable-HTTP endpoint URL")
    api_key: Optional[str] = Field(None, description="API key sent as X-API-Key when calling this server")
    timeout_seconds: float = Field(default=30.0, description="Per-request timeout for this server")


class GatewaySettings(BaseModel):
    """MCP Gateway configuration."""

    servers: list[MCPServerConfig] = Field(default_factory=list)
    gateway_api_key: Optional[str] = Field(
        None,
        description="If set, required as X-Gateway-API-Key on all inbound /tools/* requests",
    )
    tool_cache_ttl_seconds: float = Field(
        default=60.0,
        description="How long discovered tool schemas are cached before re-querying servers",
    )

    @classmethod
    def from_env(cls) -> "GatewaySettings":
        """Load configuration from environment variables."""
        raw_servers = os.getenv("MCP_SERVERS", "[]")
        try:
            parsed = json.loads(raw_servers)
        except json.JSONDecodeError as e:
            raise ValueError(f"MCP_SERVERS is not valid JSON: {e}") from e

        servers = [MCPServerConfig.model_validate(entry) for entry in parsed]

        return cls(
            servers=servers,
            gateway_api_key=os.getenv("MCP_GATEWAY_API_KEY") or None,
            tool_cache_ttl_seconds=float(os.getenv("MCP_TOOL_CACHE_TTL_SECONDS", "60.0")),
        )


def get_gateway_settings() -> GatewaySettings:
    """Get gateway configuration (re-reads environment on each call)."""
    return GatewaySettings.from_env()


__all__ = ["MCPServerConfig", "GatewaySettings", "get_gateway_settings"]
