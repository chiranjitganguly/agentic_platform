"""MCP Gateway API routes.

Implements the contract documented in CLAUDE.md's "Tool Invocation (via
MCP Gateway)" section: agents never invoke MCP servers directly, they
call this gateway's /tools/invoke endpoint with {"tool_id", "args"}.
"""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status

from platform_sdk import get_logger

from src.auth import require_gateway_api_key
from src.mcp_client import (
    MCPClientError,
    MCPServerAuthError,
    MCPServerUnavailableError,
    MCPTimeoutError,
    MCPToolExecutionError,
)
from src.models import (
    ToolInvokeErrorCode,
    ToolInvokeRequest,
    ToolInvokeResponse,
    ToolListResponse,
    ToolSchema,
)
from src.registry import ToolRegistry

logger = get_logger(__name__)

router = APIRouter(dependencies=[Depends(require_gateway_api_key)])


def get_registry(request: Request) -> ToolRegistry:
    """Retrieve the ToolRegistry attached to the app during startup."""
    return request.app.state.tool_registry


@router.get("/tools", response_model=ToolListResponse)
async def list_tools(registry: ToolRegistry = Depends(get_registry)) -> ToolListResponse:
    """List all tools currently discovered across every registered MCP server."""
    tools = await registry.list_tools()
    return ToolListResponse(tools=tools)


@router.get("/tools/{tool_id}", response_model=ToolSchema)
async def get_tool(tool_id: str, registry: ToolRegistry = Depends(get_registry)) -> ToolSchema:
    """Get the schema for a single tool by its namespaced ID."""
    tool = await registry.get_tool(tool_id)
    if tool is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": f"Tool not found: {tool_id}", "code": ToolInvokeErrorCode.TOOL_NOT_FOUND.value},
        )
    return tool


@router.post("/tools/invoke", response_model=ToolInvokeResponse)
async def invoke_tool(
    body: ToolInvokeRequest,
    registry: ToolRegistry = Depends(get_registry),
) -> ToolInvokeResponse:
    """Invoke a tool by its namespaced ID.

    Error handling: rather than raising an HTTPException for every tool
    failure, invocation errors are returned as a 200 response with
    success=False and a machine-readable error_code. This lets callers
    (agents) distinguish "the gateway itself failed" (5xx/4xx from
    FastAPI) from "the tool ran through the gateway fine but the tool
    itself reported an error" (a normal, expected outcome an agent's
    reasoning loop should handle, not an exception to catch).

    TOOL_NOT_FOUND and UNAUTHORIZED are the exception: those indicate
    caller error (bad tool_id, missing gateway credentials) and are
    raised as proper 4xx HTTP errors instead.
    """
    tool = await registry.get_tool(body.tool_id)
    if tool is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": f"Tool not found: {body.tool_id}",
                "code": ToolInvokeErrorCode.TOOL_NOT_FOUND.value,
            },
        )

    client = registry.client_pool.get(tool.server_id)
    if client is None:
        # Should be unreachable: a tool can't be in the registry without
        # its server also being in the pool, but guard against drift.
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": f"Tool '{body.tool_id}' has no backing server registered",
                "code": ToolInvokeErrorCode.SERVER_UNAVAILABLE.value,
            },
        )

    logger.info("Invoking tool", tool_id=body.tool_id, server_id=tool.server_id)

    try:
        result = await client.call_tool(tool.name, body.args)
        return ToolInvokeResponse(tool_id=body.tool_id, success=True, result=result)

    except MCPToolExecutionError as e:
        logger.warning("Tool execution failed", tool_id=body.tool_id, error=str(e))
        return ToolInvokeResponse(
            tool_id=body.tool_id,
            success=False,
            error=str(e),
            error_code=ToolInvokeErrorCode.TOOL_EXECUTION_ERROR,
        )

    except MCPTimeoutError as e:
        logger.error("Tool invocation timed out", tool_id=body.tool_id, error=str(e))
        return ToolInvokeResponse(
            tool_id=body.tool_id,
            success=False,
            error=str(e),
            error_code=ToolInvokeErrorCode.TIMEOUT,
        )

    except MCPServerAuthError as e:
        logger.error("MCP server rejected gateway credentials", tool_id=body.tool_id, error=str(e))
        return ToolInvokeResponse(
            tool_id=body.tool_id,
            success=False,
            error=str(e),
            error_code=ToolInvokeErrorCode.SERVER_AUTH_FAILED,
        )

    except MCPServerUnavailableError as e:
        logger.error("MCP server unavailable", tool_id=body.tool_id, error=str(e))
        return ToolInvokeResponse(
            tool_id=body.tool_id,
            success=False,
            error=str(e),
            error_code=ToolInvokeErrorCode.SERVER_UNAVAILABLE,
        )

    except MCPClientError as e:
        # Any MCPClientError subclass not explicitly handled above.
        logger.error("Unexpected MCP client error", tool_id=body.tool_id, error=str(e))
        return ToolInvokeResponse(
            tool_id=body.tool_id,
            success=False,
            error=str(e),
            error_code=ToolInvokeErrorCode.SERVER_UNAVAILABLE,
        )


@router.post("/tools/refresh")
async def refresh_tools(registry: ToolRegistry = Depends(get_registry)) -> dict[str, Any]:
    """Force an immediate re-discovery of tools from all registered servers."""
    await registry.refresh(force=True)
    tools = await registry.list_tools()
    return {"refreshed": True, "tool_count": len(tools)}


__all__ = ["router"]
