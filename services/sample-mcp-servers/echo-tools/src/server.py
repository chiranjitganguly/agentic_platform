"""Echo Tools MCP Server.

A minimal, reference MCP server exposing a handful of pure text/utility
tools over the streamable-HTTP MCP transport. Demonstrates:

- Defining tools with the FastMCP high-level API
- Enforcing a shared-secret API key on every request (matches the
  authentication contract the MCP Gateway expects when calling out to
  registered servers)
- Running as a standalone ASGI app suitable for docker-compose

This server intentionally has no external dependencies (no database, no
LLM calls) so it can double as an integration-test target for the MCP
Gateway without needing other services up.
"""

import contextlib
import os
from collections import Counter
from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from src.logging import logger

MCP_SERVER_API_KEY = os.getenv("MCP_SERVER_API_KEY", "dev-mcp-server-key")

mcp = FastMCP(name="echo-tools", stateless_http=True)

word_count_totals: Counter[str] = Counter()


@mcp.tool()
def echo(text: str) -> str:
    """Echo back the provided text unchanged.

    Args:
        text: Text to echo back
    """
    logger.info("tool_invoked", tool="echo", text_length=len(text))
    return text


@mcp.tool()
def get_current_time(timezone_name: str = "UTC") -> str:
    """Get the current time in ISO 8601 format.

    Args:
        timezone_name: Only "UTC" is currently supported
    """
    logger.info("tool_invoked", tool="get_current_time", timezone_name=timezone_name)
    if timezone_name.upper() != "UTC":
        raise ValueError(f"Unsupported timezone: {timezone_name!r}. Only 'UTC' is supported.")
    return datetime.now(timezone.utc).isoformat()


@mcp.tool()
def word_count(text: str) -> dict[str, int]:
    """Count words and characters in the provided text.

    Args:
        text: Text to analyze
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")

    words = text.split()
    word_count_totals["invocations"] += 1
    word_count_totals["total_words"] += len(words)

    logger.info("tool_invoked", tool="word_count", word_count=len(words))

    return {
        "word_count": len(words),
        "character_count": len(text),
        "line_count": text.count("\n") + 1 if text else 0,
    }


class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    """Rejects requests without a valid shared-secret API key.

    Health and readiness checks are exempt so container orchestration
    (Docker healthcheck) doesn't need the secret.
    """

    EXEMPT_PATHS = {"/health/live", "/health/ready"}

    async def dispatch(self, request: Request, call_next):
        if request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)

        provided_key = request.headers.get("X-API-Key")
        if provided_key != MCP_SERVER_API_KEY:
            return JSONResponse(
                {"error": "Unauthorized", "code": "INVALID_API_KEY"},
                status_code=401,
            )

        return await call_next(request)


async def liveness(_: Request) -> Response:
    """Liveness probe."""
    return JSONResponse({"status": "alive"})


async def readiness(_: Request) -> Response:
    """Readiness probe."""
    return JSONResponse({"status": "ready"})


def create_app() -> Starlette:
    """Build the combined ASGI app: MCP streamable-HTTP + health routes + auth.

    FastMCP's streamable_http_app() returns a Starlette app whose lifespan
    starts its StreamableHTTPSessionManager task group. Mounting that app
    under an outer Starlette app does NOT automatically run its lifespan,
    so without explicitly chaining it the session manager is never
    started and every MCP request fails with "Task group is not
    initialized. Make sure to use run()." The fix is to run the mounted
    app's lifespan from within the outer app's own lifespan.
    """
    mcp_app = mcp.streamable_http_app()

    @contextlib.asynccontextmanager
    async def lifespan(_: Starlette):
        async with contextlib.AsyncExitStack() as stack:
            await stack.enter_async_context(mcp_app.router.lifespan_context(mcp_app))
            yield

    app = Starlette(
        routes=[
            Route("/health/live", liveness),
            Route("/health/ready", readiness),
        ],
        middleware=[Middleware(APIKeyAuthMiddleware)],
        lifespan=lifespan,
    )
    # Mount the MCP app under root so /mcp (FastMCP's default streamable
    # HTTP path) is reachable; health routes above take precedence.
    app.mount("/", mcp_app)
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
