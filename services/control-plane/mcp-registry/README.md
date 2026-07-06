# MCP Registry

Registration, discovery, search, and versioning for MCP servers and their tools.

**Location:** `services/control-plane/mcp-registry/`
**Port:** 8004
**Type:** FastAPI + SQLAlchemy (async) + PostgreSQL
**Language:** Python 3.11+

---

## Overview

Distinct from the [MCP Gateway](../../gateways/mcp-gateway/): the Gateway is the
**runtime path** for calling tools (live discovery from the servers themselves,
authentication, invocation, retries, dead-letter handling). The Registry is the
**catalog** -- what MCP servers and tools exist, who owns them, which versions
have been published, and how to find them by name, tag, or free-text search.

This mirrors [Agent Registry](../../platform/agent-registry/)'s role for agents,
scoped to MCP servers instead, per CLAUDE.md's "Adding a New MCP Server" workflow:
register a server with its tools, and it becomes discoverable and searchable
platform-wide.

## Data Model

```
MCPServer
 |- id, name (unique), description, endpoint_url, transport, auth_type
 |- ownership (owner_id, owner_name, owner_email, team)
 |- health (status, checked_at, message)
 |- tags, extra_metadata
 |- current_version
 |
 |-- MCPServerVersion (1:N)  -- full version history, immutable once published
 |
 |-- MCPTool (1:N)  -- tools for a specific server_version; publishing a new
                        version replaces the current tool catalog
```

Tool IDs returned by search are namespaced as `{server_name}.{tool_name}`
(e.g. `echo-tools.echo`), matching the MCP Gateway's own namespacing
convention so a tool's identity is consistent across both services.

**Note on tool metadata:** the registry stores whatever tool metadata a
caller declares at registration/publish time -- it does not connect to
the MCP server itself to discover tools live. That's the Gateway's job.
Keeping these responsibilities separate means the registry stays a fast,
simple catalog lookup and the gateway remains the single place that
actually talks to MCP servers at request time.

## API

All routes are mounted under `/api/v1` (matching Agent Registry's
convention, which the API Gateway's routing config assumes).

### Register

```
POST /api/v1/servers
```

```bash
curl -X POST http://localhost:8004/api/v1/servers \
  -H "Content-Type: application/json" \
  -d '{
    "name": "echo-tools",
    "version": "1.0.0",
    "description": "Sample echo tools MCP server",
    "endpoint_url": "http://echo-tools-mcp-server:8000/mcp",
    "owner_id": "user-1",
    "owner_name": "Alice",
    "owner_email": "alice@example.com",
    "tags": ["sample", "text-utils"],
    "tools": [
      {"name": "echo", "description": "Echo back text", "input_schema": {"type": "object"}}
    ]
  }'
```

Returns `409` if the name is already registered.

### Discover

```
GET /api/v1/discover/{server_id}
GET /api/v1/discover/by-name/{name}
```

### Search

```
GET /api/v1/search/servers?query=echo&tags=sample&owner_id=user-1
GET /api/v1/search/tools?query=echo&server_id={id}
```

Tool search results are scoped to each server's **current** version only
-- a tool removed in a new version stops appearing in search immediately.

### Versioning

```
POST /api/v1/servers/{server_id}/versions   -- publish a new version, replacing the tool catalog
GET  /api/v1/servers/{server_id}/versions   -- full version history, newest first
```

### Other

```
PATCH  /api/v1/servers/{server_id}          -- update description/endpoint/tags/metadata
POST   /api/v1/servers/{server_id}/health   -- update health status
DELETE /api/v1/servers/{server_id}          -- delete a server and all its versions/tools
GET    /health/live, /health/ready, /metrics
```

## Configuration

```bash
DATABASE_URL=postgresql://agent_user:dev-password@postgres:5432/agent_platform
```

## Running Locally

Requires a real PostgreSQL instance -- the models use
`sqlalchemy.dialects.postgresql.ARRAY`/`UUID` and a GIN index, which
don't exist outside Postgres.

```bash
docker run -d --name mcp-registry-pg -p 5433:5432 \
  -e POSTGRES_USER=agent_user -e POSTGRES_PASSWORD=dev-password \
  -e POSTGRES_DB=agent_platform postgres:16-alpine

export DATABASE_URL=postgresql://agent_user:dev-password@localhost:5433/agent_platform
uv run uvicorn src.main:app --port 8004
```

## Testing

```bash
TEST_DATABASE_URL=postgresql://agent_user:dev-password@localhost:5433/agent_platform \
  pytest tests/ -v
```

Tests run against a real Postgres instance (see `tests/conftest.py`), not
mocks or a different dialect, and truncate registry tables between tests.
`tests/test_api.py::test_sequential_requests_do_not_corrupt_session_lifecycle`
is a regression test for a session-lifecycle bug found during development
(see the docstring on `src/api/get_session`): an earlier version of the
session dependency extracted a session from an async generator via
`async for session in ...: return session` instead of using
`Depends(get_session)` properly, which worked on a single isolated request
but corrupted SQLAlchemy's session state on a subsequent request against
the same running app, raising `IllegalStateChangeError`.

## Known Limitations

- **Docker build context**: `pyproject.toml` declares `platform-sdk` as a
  relative `file://` path dependency, but `docker-compose.yml`'s build
  context for this service is scoped to its own directory, so the SDK is
  unreachable during `docker build`. This is a platform-wide issue
  affecting every service with a `platform-sdk` dependency (api-gateway,
  litellm-service, mcp-gateway), not just this one; fixing it requires
  changing build contexts to the repo root across `docker-compose.yml`.
  See the comment in `Dockerfile`.
