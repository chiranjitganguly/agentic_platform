# Agent Registry Service

Complete agent discovery, registration, and management service for the Enterprise Agent Platform.

## Overview

The Agent Registry Service provides:

- **Agent Registration** — Register new agents with metadata
- **Agent Discovery** — Find agents by ID or name
- **Full-Text Search** — Search agents by query, tags, capabilities
- **Version Management** — Publish and track agent versions
- **Health Monitoring** — Track agent health status and uptime
- **Ownership Tracking** — Manage agent ownership and team assignment
- **Tag System** — Organize agents with tags
- **Capability Discovery** — Search agents by supported capabilities

## Quick Start

### Local Development

```bash
cd services/control-plane/agent-registry
python -m uvicorn src.main:app --reload
```

Access:
- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/health/live

### Docker

```bash
docker build -t agent-registry:latest .
docker run -p 8000:8000 \
  -e DATABASE_URL=postgresql://user:pass@host/db \
  agent-registry:latest
```

## API Endpoints

### Register Agent

```
POST /api/v1/agents
```

Request:
```json
{
  "name": "my-agent",
  "version": "1.0.0",
  "description": "Agent description",
  "owner_id": "user-123",
  "owner_name": "John Doe",
  "owner_email": "john@example.com",
  "team": "ai-team",
  "capabilities": ["chat", "search", "analysis"],
  "tags": ["production", "llm"],
  "extra_metadata": {"custom": "data"}
}
```

Response: `201 Created` with full agent details

### Discover Agent

```
GET /api/v1/discover/{agent_id}
GET /api/v1/discover/by-name/{agent_name}
```

Returns complete agent details including version, health, ownership.

### Search Agents

```
POST /api/v1/search
```

Request:
```json
{
  "query": "search term",
  "tags": ["production"],
  "capabilities": ["chat"],
  "owner_id": "user-123",
  "limit": 50,
  "offset": 0
}
```

Convenience endpoints:
```
GET /api/v1/search/by-tag/{tag}
GET /api/v1/search/by-capability/{capability}
```

### Publish Version

```
POST /api/v1/agents/{agent_id}/versions
```

Request:
```json
{
  "version": "2.0.0",
  "is_stable": true,
  "changelog": "Version 2.0 features..."
}
```

### Update Health Status

```
PATCH /api/v1/agents/{agent_id}/health
```

Query parameters:
- `status`: "healthy", "degraded", or "unhealthy"
- `uptime`: uptime percentage (0-100)
- `message`: optional status message

### Update Agent Metadata

```
PATCH /api/v1/agents/{agent_id}
```

Request (all optional):
```json
{
  "description": "New description",
  "capabilities": ["chat", "search"],
  "tags": ["updated"],
  "extra_metadata": {"key": "value"}
}
```

## Database Schema

### agents table

```sql
CREATE TABLE agents (
  id UUID PRIMARY KEY,
  name VARCHAR(255) UNIQUE NOT NULL,
  description TEXT NOT NULL,
  current_version VARCHAR(50) NOT NULL,
  owner_id VARCHAR(255) NOT NULL,
  owner_name VARCHAR(255) NOT NULL,
  owner_email VARCHAR(255) NOT NULL,
  team VARCHAR(255),
  health_status VARCHAR(50) DEFAULT 'healthy',
  health_checked_at TIMESTAMP,
  uptime_percentage FLOAT DEFAULT 100.0,
  health_message TEXT,
  capabilities TEXT[] DEFAULT '{}',
  tags TEXT[] DEFAULT '{}',
  metadata JSONB DEFAULT '{}',
  created_at TIMESTAMP DEFAULT now(),
  updated_at TIMESTAMP DEFAULT now()
);
```

### agent_versions table

```sql
CREATE TABLE agent_versions (
  id UUID PRIMARY KEY,
  agent_id UUID NOT NULL,
  version VARCHAR(50) NOT NULL,
  is_stable BOOLEAN DEFAULT true,
  changelog TEXT,
  released_at TIMESTAMP DEFAULT now(),
  download_count INTEGER DEFAULT 0,
  created_at TIMESTAMP DEFAULT now()
);
```

## Features

### Full-Text Search

Search agents by:
- **Query**: Searches name and description
- **Tags**: Filter by tag (multi-select)
- **Capabilities**: Filter by capability (multi-select)
- **Owner**: Filter by owner ID

Example:
```bash
curl -X POST http://localhost:8000/api/v1/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "language model",
    "tags": ["production", "gpt4"],
    "capabilities": ["chat", "analysis"],
    "limit": 20
  }'
```

### Version Management

Track multiple versions per agent:
- Semantic versioning (1.0.0, 2.0.1, etc.)
- Stability flags (stable vs. beta)
- Changelog tracking
- Download counters

### Health Monitoring

Monitor agent health:
- Status: healthy, degraded, unhealthy
- Uptime percentage
- Last check timestamp
- Optional status message

### Ownership & Teams

Manage agent ownership:
- Owner ID, name, email
- Team assignment
- Query agents by owner

## Architecture

```
FastAPI Application
    ↓
API Routes (agents, discovery, search)
    ↓
Repository Pattern (AgentRepository)
    ↓
SQLAlchemy ORM
    ↓
PostgreSQL Database
```

## Testing

```bash
pytest                      # All tests
pytest --cov=src          # With coverage
pytest tests/test_agents.py -v  # Specific test
```

## Integration

### Docker Compose

```yaml
agent-registry:
  build:
    context: ./services/control-plane/agent-registry
  ports:
    - "8003:8000"
  environment:
    DATABASE_URL: postgresql://user:pass@postgres:5432/db
    LOG_LEVEL: INFO
    OTEL_EXPORTER_OTLP_ENDPOINT: http://jaeger:4317
```

### Kubernetes

```bash
helm install agent-registry ./infrastructure/helm/agent-registry/
```

## Observability

### Metrics

```
agent_registry_requests_total{method, endpoint, status}
agent_registry_request_duration_seconds{method, endpoint}
```

### Tracing

All endpoints emit OpenTelemetry spans to Jaeger.

### Logging

Structured JSON logs with operation context.

## Development

### Add New Endpoint

1. Create route in `src/api/__init__.py`
2. Use `AgentRepository` for data access
3. Add tracing and logging
4. Add tests in `tests/`

### Add New Search Filter

1. Update `SearchAgentsRequest` schema
2. Add condition in `AgentRepository.search_agents()`
3. Update endpoint with new parameter

### Database Migrations

Use Alembic:

```bash
alembic revision --autogenerate -m "Add new column"
alembic upgrade head
```

## Error Handling

- `201 Created`: Agent registered successfully
- `400 Bad Request`: Validation error
- `404 Not Found`: Agent not found
- `409 Conflict`: Agent name already exists
- `500 Internal Server Error`: Server error

## Performance

- Indexed queries on name, owner_id, created_at
- GIN indexes on tags and capabilities for array queries
- Connection pooling (10 base, 5 overflow)
- Pagination support (limit/offset)

## Future Enhancements

- [ ] Agent ratings/reviews
- [ ] Dependency tracking (agent A requires agent B)
- [ ] Usage analytics
- [ ] Agent approval workflow
- [ ] SLA tracking
- [ ] Integration tests with mock database
