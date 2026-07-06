# Memory Service

Long-term memory, short-term memory, semantic search, and session memory for agents.

**Location:** `services/platform/memory-service/`
**Port:** 8007
**Type:** FastAPI + SQLAlchemy (async) + PostgreSQL/pgvector + Redis
**Language:** Python 3.11+

---

## Overview

Agents need two different kinds of memory with very different durability
and access-pattern requirements, plus a way to tie them together per
conversation:

- **Long-term memory** (PostgreSQL): durable knowledge -- facts,
  preferences, past decisions -- that should be retrievable indefinitely,
  scoped to an agent and/or a user, and searchable both by exact filters
  and **semantically** (via pgvector cosine similarity over embeddings).
- **Short-term memory** (Redis): bounded, TTL-backed conversational
  buffers modeling an agent's immediate working context (the last N
  turns). Deliberately not durable -- if it's worth keeping past the
  buffer's TTL, it belongs in long-term memory instead.
- **Session memory**: a session's durable record (status, start/end
  time, final summary) lives in Postgres; its live message history
  lives in Redis via the same short-term mechanics. Ending a session
  clears the live Redis buffer but keeps the Postgres record (with its
  summary) queryable indefinitely.

## Data Model

```
LongTermMemory (Postgres)
 |- content, embedding (pgvector, 1536-dim)
 |- agent_id, user_id (either/both/neither for flexible scoping)
 |- memory_type, tags, extra_metadata
 |- access_count, last_accessed_at (bumped on every read by default)

Session (Postgres)
 |- agent_id, user_id, status (active/ended), summary
 |- started_at, ended_at
 |- (live message count/history comes from Redis, not this table)

Short-term buffers (Redis, key-per-buffer)
 |- memory:short-term:{key}      -- general-purpose buffers
 |- memory:session-messages:session:{session_id} -- session message history
```

**Note on column naming:** no column is named `metadata`. SQLAlchemy's
DeclarativeBase reserves that attribute name for the class's own table
metadata; a column named `metadata` raises `InvalidRequestError` at
class-definition time (a real bug found in an earlier session of this
project, in `services/control-plane/agent-registry`). Free-form data uses
`extra_metadata` instead throughout this service.

## API

### Long-term memory

```
POST   /memory/long-term              Store a memory (optionally embedding it)
GET    /memory/long-term/{id}         Retrieve by ID (increments access_count)
PATCH  /memory/long-term/{id}         Update content/tags/metadata
DELETE /memory/long-term/{id}         Delete
```

```bash
curl -X POST http://localhost:8007/memory/long-term \
  -H "Content-Type: application/json" \
  -d '{
    "content": "The user prefers dark mode in all applications",
    "agent_id": "research-agent",
    "user_id": "user-123",
    "memory_type": "preference",
    "tags": ["ui"]
  }'
```

### Semantic search

```
POST /memory/search
```

```bash
curl -X POST http://localhost:8007/memory/search \
  -H "Content-Type: application/json" \
  -d '{"query": "what theme does the user like", "agent_id": "research-agent", "limit": 5}'
```

Returns results ranked by cosine similarity (1.0 = identical, down
toward 0 for unrelated content), each carrying its `similarity` score.
Results are always scoped to memories that have an embedding (memories
stored with `embed: false` are excluded from search but still
retrievable/updatable by ID). Returns `503` if the configured LLM
provider can't generate an embedding for the query -- semantic search
is unavailable, not silently wrong, when embeddings can't be produced.

### Short-term memory

```
POST   /memory/short-term/{key}       Append an item, trimming to max size
GET    /memory/short-term/{key}       Get current contents + remaining TTL
DELETE /memory/short-term/{key}       Clear the buffer
```

```bash
curl -X POST http://localhost:8007/memory/short-term/conv-abc123 \
  -H "Content-Type: application/json" \
  -d '{"role": "user", "content": "What is the capital of France?"}'

curl http://localhost:8007/memory/short-term/conv-abc123
```

Every append refreshes the buffer's TTL, so an active conversation
never expires mid-use but disappears shortly after activity stops.
Trimming keeps the most recent `max_items` entries (oldest dropped
first).

### Session memory

```
POST /memory/sessions                        Start a session
GET  /memory/sessions/{id}                    Get session details + live message count
POST /memory/sessions/{id}/messages           Append a message (409 if session has ended)
GET  /memory/sessions/{id}/messages           Get full live message history
POST /memory/sessions/{id}/end                End the session, optionally with a summary
```

```bash
SESSION_ID=$(curl -s -X POST http://localhost:8007/memory/sessions \
  -H "Content-Type: application/json" \
  -d '{"agent_id": "research-agent", "user_id": "user-123"}' | jq -r .id)

curl -X POST http://localhost:8007/memory/sessions/$SESSION_ID/messages \
  -H "Content-Type: application/json" \
  -d '{"role": "user", "content": "What'\''s the weather?"}'

curl -X POST http://localhost:8007/memory/sessions/$SESSION_ID/end \
  -H "Content-Type: application/json" \
  -d '{"summary": "User asked about the weather."}'

# Still queryable after ending -- the Postgres record persists even
# though the live Redis message buffer was cleared:
curl http://localhost:8007/memory/sessions/$SESSION_ID
```

### Health & metrics

```
GET /health/live    Liveness probe
GET /health/ready   Readiness (checks both Postgres and Redis connectivity)
GET /metrics        Prometheus metrics
```

## Configuration

```bash
DATABASE_URL=postgresql://agent_user:dev-password@postgres:5432/agent_platform
REDIS_URL=redis://:dev-password@redis:6379
LITELLM_SERVICE_URL=http://litellm-service:8001
EMBEDDING_MODEL=text-embedding-3-small   # must match the pgvector column's dimension
```

## Running Locally

Requires real PostgreSQL (with the `vector` extension) and Redis
instances -- the long-term memory model uses
`pgvector.sqlalchemy.Vector` and `cosine_distance` queries that don't
exist outside Postgres+pgvector, so testing against SQLite or mocks
would exercise different code than what runs in production.

```bash
docker run -d --name memory-pg -p 5436:5432 \
  -e POSTGRES_USER=agent_user -e POSTGRES_PASSWORD=dev-password \
  -e POSTGRES_DB=agent_platform pgvector/pgvector:pg16

docker run -d --name memory-redis -p 6380:6379 redis:7-alpine

export DATABASE_URL=postgresql://agent_user:dev-password@localhost:5436/agent_platform
export REDIS_URL=redis://localhost:6380
uv run uvicorn src.main:app --port 8007
```

The pgvector extension and all tables are created automatically on
startup (`initialize_schema()`), idempotently.

## Testing

```bash
TEST_DATABASE_URL=postgresql://agent_user:dev-password@localhost:5436/agent_platform \
TEST_REDIS_URL=redis://localhost:6380 \
  pytest tests/ -v
```

Tests run against real Postgres+pgvector and Redis instances (see
`tests/conftest.py`), truncating tables / flushing this service's Redis
key namespace between tests.

## Known Limitations

- **Docker build context**: `pyproject.toml` declares `platform-sdk` as
  a relative `file://` path dependency, but `docker-compose.yml`'s
  build context for this service is scoped to its own directory, so
  the SDK is unreachable during `docker build`. This is a platform-wide
  issue affecting every service with a `platform-sdk` dependency
  (api-gateway, litellm-service, mcp-gateway, mcp-registry), not
  specific to this service; fixing it requires changing build contexts
  to the repo root across `docker-compose.yml`. See the comment in
  `Dockerfile`.
- **Semantic search is exact, not indexed**: `LongTermMemoryStore.semantic_search`
  does a full cosine-distance scan; there's no IVFFlat/HNSW index yet.
  Fine at demo/small scale, but should be added
  (`CREATE INDEX ... USING ivfflat (embedding vector_cosine_ops)`) once
  the table has enough rows to make an approximate index worthwhile.
