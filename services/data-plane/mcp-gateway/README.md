# MCP Gateway

Central routing layer for Model Context Protocol (MCP) tool servers.

**Location:** `services/data-plane/mcp-gateway/`
**Port:** 8002
**Type:** FastAPI + official `mcp` Python SDK
**Language:** Python 3.11+

---

## Overview

Per CLAUDE.md's architecture: **agents never invoke MCP servers directly**. This
gateway discovers tool schemas from every registered MCP server, exposes them
under a single namespaced catalog, and routes tool invocations to the correct
backing server. This keeps agents decoupled from the transport, authentication,
and connection details of individual MCP servers, and lets new servers be
registered via configuration alone.

## Architecture

```
Agent / Service
    |
    | POST /tools/invoke {"tool_id": "echo-tools.echo", "args": {...}}
    v
MCP Gateway (this service)
    | 1. Look up tool_id in the ToolRegistry (cached tool catalog)
    | 2. Resolve the owning MCP server
    | 3. Get an MCPClient for that server
    v
MCPClient (src/mcp_client/)
    | Opens a streamable-HTTP MCP session, authenticates with the
    | server's configured API key, calls the tool, translates the
    | result/error into the gateway's own exception types
    v
MCP Server (e.g. echo-tools)
```

### Components

- **`src/mcp_client/`** -- MCP client wrapper. Opens a fresh streamable-HTTP
  session per call (see module docstring for why), exposes `list_tools()`
  and `call_tool()`, and maps MCP/transport failures onto
  `MCPServerUnavailableError`, `MCPServerAuthError`, `MCPToolExecutionError`,
  and `MCPTimeoutError`.
- **`src/registry.py`** -- the tool abstraction. Discovers and caches tools
  from every registered server under a namespaced `{server_id}.{tool_name}`
  ID, refreshing on a TTL. A server that's temporarily unreachable keeps its
  previously known tools rather than disappearing from the catalog.
- **`src/config.py`** -- server registry configuration. Servers are declared
  via the `MCP_SERVERS` environment variable (a JSON array), so adding a new
  MCP server is a config change, not a code change.
- **`src/auth.py`** -- inbound gateway authentication (shared-secret API key
  on `/tools/*`, distinct from each server's own outbound credentials).
- **`src/api/`** -- the HTTP API: `/tools`, `/tools/{tool_id}`,
  `/tools/invoke`, `/tools/refresh`.

## API

### `GET /tools`

List every tool currently discovered across all registered servers.

```bash
curl http://localhost:8002/tools
```

```json
{
  "tools": [
    {
      "tool_id": "echo-tools.echo",
      "server_id": "echo-tools",
      "name": "echo",
      "description": "Echo back the provided text unchanged.",
      "input_schema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}
    }
  ]
}
```

### `GET /tools/{tool_id}`

Get a single tool's schema. Returns `404` (`TOOL_NOT_FOUND`) if unknown.

### `POST /tools/invoke`

Invoke a tool. This is the endpoint documented in CLAUDE.md's
"Tool Invocation (via MCP Gateway)" pattern.

```bash
curl -X POST http://localhost:8002/tools/invoke \
  -H "Content-Type: application/json" \
  -d '{"tool_id": "echo-tools.echo", "args": {"text": "hello"}}'
```

```json
{"tool_id": "echo-tools.echo", "success": true, "result": "hello", "error": null, "error_code": null}
```

**Error handling design:** a tool that runs but reports failure (bad
arguments, an internal error) returns HTTP 200 with `success: false` and a
machine-readable `error_code`, not an HTTP error -- from an agent's
perspective this is a normal outcome for its reasoning loop to handle, not
an exceptional gateway failure. `tool_id` not found in the registry, or its
server not registered, is the exception: that's caller error and returns a
proper `404`.

| `error_code`           | Meaning                                              |
|-------------------------|-------------------------------------------------------|
| `TOOL_NOT_FOUND`         | Raised as HTTP 404, not returned in the body          |
| `SERVER_UNAVAILABLE`     | Couldn't connect to the MCP server                    |
| `SERVER_AUTH_FAILED`     | MCP server rejected the gateway's API key             |
| `TOOL_EXECUTION_ERROR`   | Tool ran but reported an error (e.g. bad arguments)   |
| `TIMEOUT`                | Request exceeded the server's configured timeout      |
| `UNAUTHORIZED`           | Raised as HTTP 401, not returned in the body          |

### `POST /tools/refresh`

Force an immediate re-discovery of tools from all servers, bypassing the cache TTL.

### `GET /health/live`, `GET /health/ready`, `GET /metrics`, `GET /config`

Standard health/observability endpoints. `/health/ready` reports
per-server reachability without failing the probe itself -- one
unreachable MCP server shouldn't make the gateway itself unready.

## Authentication

Two independent authentication boundaries:

1. **Inbound** (caller -> gateway): if `MCP_GATEWAY_API_KEY` is set, every
   `/tools/*` request must include it as `X-Gateway-API-Key`. Unset by
   default for local development.
2. **Outbound** (gateway -> MCP server): each server entry in `MCP_SERVERS`
   carries its own `api_key`, sent as `X-API-Key` when the gateway calls
   that server. A caller's gateway credentials are never reused as, or
   confused with, a specific server's credentials.

## Configuration

```bash
# JSON array of registered MCP servers
MCP_SERVERS='[{"id": "echo-tools", "url": "http://echo-tools-mcp-server:8000/mcp", "api_key": "..."}]'

# Optional: require this key on all /tools/* requests
MCP_GATEWAY_API_KEY=

# How long discovered tool schemas are cached before re-querying servers
MCP_TOOL_CACHE_TTL_SECONDS=60.0
```

## Registering a New MCP Server

Per CLAUDE.md's workflow, adding a server is a configuration change:

1. Add an entry to `MCP_SERVERS` with a unique `id`, its streamable-HTTP
   `url`, and an `api_key` if it requires one.
2. Restart the gateway (or call `POST /tools/refresh` once it's reachable).
3. Its tools appear under `{id}.{tool_name}` in `GET /tools`.

## Sample MCP Server: echo-tools

`services/sample-mcp-servers/echo-tools/` is a minimal reference MCP server
(no database, no LLM calls) exposing three tools: `echo`, `get_current_time`,
and `word_count`. It enforces a shared-secret `X-API-Key` on every request
except health checks, and doubles as the gateway's integration-test target
(see `tests/conftest.py`, which starts it as a subprocess).

## Running Locally

```bash
# Start the sample MCP server
cd services/sample-mcp-servers/echo-tools
MCP_SERVER_API_KEY=dev-key uv run uvicorn src.server:app --port 8931

# Start the gateway, pointing at it
cd services/data-plane/mcp-gateway
export MCP_SERVERS='[{"id": "echo-tools", "url": "http://localhost:8931/mcp", "api_key": "dev-key"}]'
uv run uvicorn src.main:app --port 8002
```

## Testing

```bash
cd services/data-plane/mcp-gateway
pytest tests/ -v
```

`tests/conftest.py` starts a real `echo-tools` server subprocess for the
session, so tests exercise the actual MCP protocol over HTTP rather than
mocking it.

## Known Limitations

- **Docker build context**: `pyproject.toml` declares `platform-sdk` as a
  relative `file://` path dependency, but `docker-compose.yml`'s build
  context for this service is scoped to its own directory, so the SDK is
  unreachable during `docker build`. This affects every gateway service
  with a `platform-sdk` dependency (api-gateway, litellm-service), not
  just this one; fixing it requires changing build contexts to the repo
  root across `docker-compose.yml`. See the comment in `Dockerfile`.
