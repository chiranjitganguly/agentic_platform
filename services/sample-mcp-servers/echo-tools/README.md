# Echo Tools MCP Server

A minimal, reference MCP server used as the MCP Gateway's sample/integration-test
target. No database, no LLM calls, no external dependencies beyond the `mcp` SDK.

**Port:** 8000 (container) / 8020 (docker-compose host mapping)
**Transport:** MCP streamable-HTTP at `/mcp`

## Tools

| Tool               | Arguments                          | Returns                                          |
|---------------------|--------------------------------------|---------------------------------------------------|
| `echo`               | `text: str`                          | `text` unchanged                                   |
| `get_current_time`   | `timezone_name: str = "UTC"`         | Current time, ISO 8601 (only "UTC" is supported)   |
| `word_count`         | `text: str`                          | `{word_count, character_count, line_count}`        |

## Authentication

Every request except `/health/live` and `/health/ready` requires an
`X-API-Key` header matching `MCP_SERVER_API_KEY` (default: `dev-mcp-server-key`).
Requests without a valid key receive `401 Unauthorized`.

## Running Locally

```bash
uv sync
MCP_SERVER_API_KEY=dev-key uv run uvicorn src.server:app --port 8000
```

## Testing With a Real MCP Client

```python
import asyncio
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    async with streamablehttp_client(
        "http://localhost:8000/mcp",
        headers={"X-API-Key": "dev-key"},
    ) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool("echo", {"text": "hello"})
            print(result.content)

asyncio.run(main())
```

## Implementation Note: Lifespan Wiring

`FastMCP.streamable_http_app()` returns a `Starlette` app whose `lifespan`
starts its internal `StreamableHTTPSessionManager` task group. Mounting that
app under an outer `Starlette` app (as `src/server.py` does, to add the
API-key middleware and health routes) does **not** automatically run the
mounted app's lifespan. Without explicitly chaining it via
`mcp_app.router.lifespan_context`, every MCP request fails with
`RuntimeError: Task group is not initialized. Make sure to use run().`
See `create_app()` in `src/server.py` for the fix.
