"""Request/response models for the MCP Gateway API."""

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class ToolSchema(BaseModel):
    """Discovered tool metadata, namespaced by its owning MCP server.

    tool_id is "{server_id}.{tool_name}" so tools with the same short
    name on different servers never collide when routing invocations.
    """

    tool_id: str = Field(..., description="Namespaced tool ID: '{server_id}.{tool_name}'")
    server_id: str = Field(..., description="ID of the MCP server that owns this tool")
    name: str = Field(..., description="Tool name as reported by the MCP server")
    description: Optional[str] = Field(None, description="Tool description")
    input_schema: dict[str, Any] = Field(default_factory=dict, description="JSON Schema for tool arguments")


class ToolListResponse(BaseModel):
    """Response for GET /tools."""

    tools: list[ToolSchema] = Field(default_factory=list)


class ToolInvokeRequest(BaseModel):
    """Request body for POST /tools/invoke.

    Matches the contract documented in CLAUDE.md:
        {"tool_id": tool_id, "args": args}
    """

    tool_id: str = Field(..., description="Namespaced tool ID, e.g. 'echo-tools.echo'")
    args: dict[str, Any] = Field(default_factory=dict, description="Tool arguments")


class ToolInvokeErrorCode(str, Enum):
    """Machine-readable error codes for tool invocation failures."""

    TOOL_NOT_FOUND = "TOOL_NOT_FOUND"
    SERVER_UNAVAILABLE = "SERVER_UNAVAILABLE"
    SERVER_AUTH_FAILED = "SERVER_AUTH_FAILED"
    INVALID_ARGUMENTS = "INVALID_ARGUMENTS"
    TOOL_EXECUTION_ERROR = "TOOL_EXECUTION_ERROR"
    TIMEOUT = "TIMEOUT"
    UNAUTHORIZED = "UNAUTHORIZED"


class ToolInvokeResponse(BaseModel):
    """Response body for POST /tools/invoke on success."""

    tool_id: str
    success: bool
    result: Any = Field(None, description="Tool result content")
    error: Optional[str] = Field(None, description="Error message, only set if success is False")
    error_code: Optional[ToolInvokeErrorCode] = Field(None, description="Machine-readable error code")


__all__ = [
    "ToolSchema",
    "ToolListResponse",
    "ToolInvokeRequest",
    "ToolInvokeErrorCode",
    "ToolInvokeResponse",
]
