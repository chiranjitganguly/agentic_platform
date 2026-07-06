"""MCP Gateway Service - central routing layer for Model Context Protocol tools.

Per CLAUDE.md: agents never invoke MCP servers directly. This service
discovers tool schemas from all registered MCP servers, exposes them
under a single namespaced catalog, and routes /tools/invoke calls to
the correct backing server.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from prometheus_client import REGISTRY, Counter, Histogram, generate_latest

from platform_sdk import (
    Settings,
    correlation_id_middleware,
    error_handler_middleware,
    get_logger,
    setup_logging,
    setup_observability,
)

from src.api import router as tools_router
from src.config import get_gateway_settings
from src.mcp_client import MCPClientPool
from src.registry import ToolRegistry

settings = Settings()
setup_logging(settings.log_level, settings.log_format)

logger = get_logger(__name__)

tool_invocations = Counter(
    "mcp_gateway_tool_invocations_total",
    "Total tool invocations",
    ["tool_id", "success"],
)
tool_invocation_duration = Histogram(
    "mcp_gateway_tool_invocation_duration_seconds",
    "Tool invocation duration",
    ["tool_id"],
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize the MCP client pool and tool registry at startup."""
    gateway_settings = get_gateway_settings()

    if not gateway_settings.servers:
        logger.warning(
            "No MCP servers configured (MCP_SERVERS is empty); "
            "/tools will return an empty list until servers are registered"
        )

    client_pool = MCPClientPool(gateway_settings.servers)
    tool_registry = ToolRegistry(client_pool, cache_ttl_seconds=gateway_settings.tool_cache_ttl_seconds)

    # Warm the cache at startup, but don't fail service startup if a
    # server is temporarily unreachable; discovery is retried lazily
    # on the next request past the cache TTL.
    await tool_registry.refresh(force=True)

    app.state.client_pool = client_pool
    app.state.tool_registry = tool_registry

    logger.info(
        "MCP Gateway started",
        registered_servers=client_pool.server_ids(),
    )

    yield

    logger.info("MCP Gateway shutting down")


app = FastAPI(
    title="MCP Gateway",
    description="Central routing layer for Model Context Protocol tool servers",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)
setup_observability(settings, app=app)

# Register middleware as ASGI-http middleware functions (not classes), so we use
# app.middleware("http") instead of add_middleware(). Execution wraps in reverse
# registration order, so register in the order we want them to execute outermost-in:
# error handling first (outermost), then correlation ID (innermost).
app.middleware("http")(correlation_id_middleware)
app.middleware("http")(error_handler_middleware)

app.include_router(tools_router)


@app.get("/health/live")
async def liveness() -> dict[str, str]:
    """Liveness probe."""
    return {"status": "alive"}


@app.get("/health/ready")
async def readiness() -> dict[str, object]:
    """Readiness probe - reports per-server reachability without failing the probe.

    A single unreachable MCP server should not make the gateway itself
    unready; it should just have fewer tools available. This endpoint
    surfaces per-server status for observability rather than gating on it.
    """
    client_pool: MCPClientPool = app.state.client_pool
    server_status: dict[str, bool] = {}

    for server_id, client in client_pool.all_clients():
        try:
            await client.list_tools()
            server_status[server_id] = True
        except Exception:  # noqa: BLE001 - readiness probe must not raise
            server_status[server_id] = False

    return {"status": "ready", "servers": server_status}


@app.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics endpoint."""
    return generate_latest(REGISTRY).decode("utf-8")


@app.get("/config")
async def config() -> dict[str, object]:
    """Get gateway configuration (server IDs only, never API keys)."""
    client_pool: MCPClientPool = app.state.client_pool
    return {
        "service": "mcp-gateway",
        "version": "0.1.0",
        "registered_servers": client_pool.server_ids(),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
