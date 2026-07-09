# Enterprise Agent Platform

A production-grade, open-source, Kubernetes-ready AI Agent Platform for hosting, orchestrating, discovering, and observing AI agents built with LangGraph, LangChain, and Google ADK.

## 🎯 Overview

Enterprise Agent Platform is a complete system for managing AI agents at scale with built-in discovery, orchestration, monitoring, and observability. The platform is designed to run on 8GB Apple Silicon Macs locally and scale to enterprise Kubernetes clusters in production.

### Core Features

✅ **Multi-agent Orchestration** — LangGraph for reasoning, Temporal for durability  
✅ **Agent Discovery** — Complete agent registry with search, versioning, health monitoring  
✅ **Provider-agnostic LLM Access** — LiteLLM proxy for all LLM calls  
✅ **Tool Management** — MCP Gateway for Model Context Protocol integration  
✅ **Full Observability** — OpenTelemetry, Prometheus, Grafana, Jaeger, Langfuse  
✅ **Production Security** — JWT auth, RBAC, Vault secrets management  
✅ **Kubernetes Native** — Helm charts, health probes, scalable architecture  
✅ **Local Development** — Docker Compose optimized for 8GB Macs  
✅ **Control Plane** — Backstage developer portal with registries  

---

## 📦 What's Built

### Services Completed

| Service | Purpose | Port | Status |
|---------|---------|------|--------|
| **Kong (API Gateway)** | Sole gateway — external + internal traffic | 8000 | ✅ Complete |
| **LiteLLM Service** | Provider-agnostic LLM access | 8001 | ✅ Complete |
| **Platform API** | Core API infrastructure | 7000 | ✅ Complete |
| **Agent Registry** | Agent discovery & management | 8003 | ✅ Complete |
| **Platform SDK** | Shared libraries & utilities | — | ✅ Complete |
| **Sample: Google ADK Agent** | Conversational agent | 8010 | ✅ Complete |
| **Sample: Research Agent** | LangGraph multi-step agent | 8011 | ✅ Complete |
| **Docker Compose Stack** | Local dev environment | — | ✅ Complete |

### Infrastructure

| Component | Purpose | Status |
|-----------|---------|--------|
| PostgreSQL + pgvector | Database with embeddings | ✅ Ready |
| Redis | Caching & sessions | ✅ Ready |
| MinIO | S3-compatible storage | ✅ Ready |
| Kafka (KRaft) | Event streaming | ✅ Ready |
| Temporal | Workflow orchestration | ✅ Ready |
| Prometheus | Metrics collection | ✅ Ready |
| Grafana | Dashboard visualization | ✅ Ready |
| Jaeger | Distributed tracing | ✅ Ready |
| Langfuse | LLM monitoring | ✅ Ready |
| Vault | Secrets management | ✅ Ready |
| Backstage | Control plane portal | ✅ Ready |

---

## 🚀 Quick Start

### Prerequisites

```bash
# Check requirements
python --version          # Python 3.11+
docker --version          # Docker 20+
docker compose version    # v2+

# Install uv package manager (if not installed)
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 1. Clone & Setup

```bash
# Clone repository
git clone <repository>
cd Agent_Platform

# Bootstrap Python environment
uv sync

# Install pre-commit hooks
pre-commit install
```

### 2. Create Environment

```bash
# Copy environment template
cp .env.example .env

# Edit if needed (optional - defaults work for local dev)
# vi .env
```

### 3. Start Services

```bash
# Option A: Lightweight (Core only - 750MB)
docker compose --profile core up -d

# Option B: Development (Platform stack - 3.4GB) ← RECOMMENDED
docker compose --profile platform up -d

# Option C: Full with Monitoring (5GB)
docker compose --profile observability up -d

# Option D: Complete Stack (6-7GB)
docker compose --profile gateways up -d

# Wait for services to be healthy
docker compose ps
```

### 4. Verify Services

```bash
# Check all services
docker compose ps

# Health checks (via Kong -- the platform's sole API Gateway)
curl http://localhost:8000/agent-registry/health/live
curl http://localhost:8000/litellm/health/live

# Or check individual services directly (host-mapped ports, bypassing Kong)
curl http://localhost:7000/health/live   # Platform API
curl http://localhost:8003/health/live   # Agent Registry

# Kong Admin API (TLS)
curl -sk https://localhost:8444/status
```

### 5. Access UIs

```
Kong Gateway:       http://localhost:8000
Platform API:       http://localhost:7000/docs
Agent Registry:     http://localhost:8003/docs
Grafana:            http://localhost:3001 (admin/admin)
Jaeger:             http://localhost:16686
Prometheus:         http://localhost:9090
Backstage:          http://localhost:3000
Temporal UI:        http://localhost:8080
MinIO:              http://localhost:9001
```

---

## 🏗️ Architecture

### System Design

```
┌─────────────────────────────────────────────────────────────────┐
│                         Client Applications                     │
└────────────────┬────────────────────────────────────────────────┘
                 │
       ┌─────────▼─────────┐
       │   Kong (Port 8000)   │  Sole API Gateway -- external AND
       │   Sole API Gateway   │  internal service-to-service traffic
       └─────────┬─────────┘
                 │
     ┌───────────┴───────────┐
     │                       │
┌────▼──────────┐  ┌────────▼────────┐
│  Platform API │  │ Agent Registry  │  Control & Discovery
│  (Port 7000)  │  │  (Port 8003)    │
└────┬──────────┘  └────────┬────────┘
     │                       │
     │    ┌──────────────────┤
     │    │                  │
┌────▼────▼───┐  ┌──────────▼───────┐
│  LiteLLM     │  │  MCP Gateway     │  Gateways & Integration
│  Proxy       │  │  (Port 8002)     │
│  (Port 8001) │  └──────────────────┘
└──────────────┘
     │
     ├─────────────────────────────────────┐
     │                                     │
┌────▼─────────┐  ┌──────────────────┐    │
│ PostgreSQL   │  │ Redis            │    │
│ + pgvector   │  │ (Caching)        │    │
└──────────────┘  └──────────────────┘    │
     │                                     │
     ├─────────────────────────────────────┤
     │                                     │
┌────▼──────────────────┐  ┌────────────┐ │
│ Kafka (KRaft Mode)    │  │ MinIO      │ │  Data Layer
│ (Event Streaming)     │  │ (Storage)  │ │
└───────────────────────┘  └────────────┘ │
     │                                     │
     └─────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│              Observability Stack                            │
├──────────────────────────────────────────────────────────────┤
│ Prometheus (9090) ← Prometheus (9090) ← Metrics             │
│ Grafana (3001) ← Datasource: Prometheus                     │
│ Jaeger (16686) ← Traces (OTLP)                              │
│ Langfuse (3002) ← LLM Monitoring                            │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│              Control Plane (Backstage)                      │
├──────────────────────────────────────────────────────────────┤
│ Backstage (3000) ← Agent Registry ← Agents                  │
│                 ← MCP Registry ← Tools                      │
│                 ← Workflow Registry ← Temporal              │
└──────────────────────────────────────────────────────────────┘
```

### Service Layers

**Entry Point** (Kong - Port 8000)
- Sole API Gateway — external AND internal service-to-service traffic
- Path-prefixed declarative routing to every backend
- DB-less/declarative, no Kong-managed database
- Admin API on 8444 (TLS) for inspection

**API Layer** (Platform API - Port 7000)
- FastAPI application (accessed via Kong)
- Health checks & metrics
- JWT authentication ready
- OpenTelemetry tracing
- Structured logging

**Discovery Layer** (Agent Registry - Port 8003)
- Agent registration & discovery (accessed via Kong)
- Full-text search
- Versioning & health tracking
- Ownership management
- Tag-based organization

**Gateway Layer**
- LiteLLM Service (8001) - All LLM access (routed via Kong)
- MCP Gateway (8002) - Tool routing (routed via Kong)

**Data Layer**
- PostgreSQL - Primary database
- Redis - Caching
- MinIO - Object storage
- Kafka - Event streaming

**Observability Layer**
- Prometheus - Metrics
- Grafana - Dashboards
- Jaeger - Tracing
- Langfuse - LLM monitoring

---

## 🚪 API Gateway (Kong)

### Overview

Kong OSS is the platform's **sole** API Gateway — for both external/inbound
traffic and internal service-to-service calls. There is no separate custom
gateway; every backend service has a route declared in Kong's declarative
config, and every service that calls another service does so through its
Kong route rather than the target's own Compose hostname or Kubernetes
Service DNS name directly.

**Config:** `infrastructure/docker/kong.yml` (local) / `infrastructure/helm/kong/values.yaml` (production)  
**Proxy port:** 8000 (HTTP), 8443 (HTTPS)  
**Admin API:** 8444 (TLS)  
**Mode:** DB-less/declarative — no Kong-managed database  

### Routing

All requests route through Kong using path prefixes, stripped before
forwarding:

```
http://localhost:8000/platform-api/*      →  Platform API (7000)
http://localhost:8000/agent-registry/*    →  Agent Registry (8003)
http://localhost:8000/mcp-registry/*      →  MCP Registry (8004)
http://localhost:8000/litellm/*           →  LiteLLM Service (8001)
http://localhost:8000/mcp-gateway/*       →  MCP Gateway (8002)
http://localhost:8000/memory-service/*    →  Memory Service (8007)
http://localhost:8000/artifact-service/*  →  Artifact Service (8008)
http://localhost:8000/agent-runtime/*     →  Agent Runtime (8005)
http://localhost:8000/workflow-engine/*   →  Workflow Engine (8006)
http://localhost:8000/research-agent/*    →  research-agent (8011)
http://localhost:8000/google-adk-agent/*  →  google-adk-agent (8010)
http://localhost:8000/portal/*            →  Backstage (3000)
```

### Example Usage

**Discover Agent (through Kong):**
```bash
curl http://localhost:8000/agent-registry/api/v1/discover/by-name/my-agent
```

**Check a service's health (through Kong):**
```bash
curl http://localhost:8000/litellm/health/live
```

**Kong Admin API status:**
```bash
curl -sk https://localhost:8444/status
```

### Configuration

Every inter-service `*_URL` environment variable across `docker-compose.yml`
points at Kong, not the target service's own hostname, e.g.:

```
LITELLM_SERVICE_URL=http://kong:8000/litellm
MCP_GATEWAY_URL=http://kong:8000/mcp-gateway
AGENT_REGISTRY_URL=http://kong:8000/agent-registry
```

When adding a new backend service, add its route to both
`infrastructure/docker/kong.yml` and `infrastructure/helm/kong/values.yaml`
in the same change — they must stay in sync.

---

## 🧠 LiteLLM Service

### Overview

Provider-agnostic LLM access with intelligent provider selection, automatic retries, and smart fallback. Centralized gateway for all LLM requests with support for multiple providers.

**Location:** `services/control-plane/litellm-service/`  
**Port:** 8001  
**Type:** FastAPI application  
**Language:** Python 3.11  

### Supported Providers

| Provider | Models | Config | Priority | Status |
|----------|--------|--------|----------|--------|
| **OpenAI** | gpt-4, gpt-4-turbo, gpt-3.5-turbo | OPENAI_API_KEY | 100 (Primary) | ✅ Active |
| **Azure OpenAI** | gpt-4, gpt-35-turbo | AZURE_API_KEY, AZURE_API_BASE | 200 | ✅ Active |
| **Anthropic** | claude-3-opus, sonnet, haiku | ANTHROPIC_API_KEY | 150 | ✅ Active |
| **Ollama** | llama2, mistral, neural-chat | OLLAMA_BASE_URL | 300 (Local) | ✅ Active |
| **vLLM** | Meta Llama 2, Mistral | VLLM_BASE_URL | 400 (Local) | ✅ Active |

### Architecture

```
LiteLLM Service (8001)
  ├─ Provider Abstraction
  │  └─ 5 provider implementations
  ├─ Intelligent Selection
  │  ├─ Preferred provider
  │  ├─ Priority-based routing
  │  └─ Health-aware fallback
  ├─ Retry Logic
  │  ├─ Exponential backoff
  │  ├─ Per-provider config
  │  └─ Detailed logging
  ├─ Fallback Strategy
  │  ├─ Auto-fallback
  │  ├─ Fallback history
  │  └─ Health monitoring
  └─ Observability
     ├─ Prometheus metrics
     ├─ OpenTelemetry tracing
     └─ Structured logging
```

### Endpoints

```
POST /v1/chat/completions              Chat completion (OpenAI-compatible)
POST /v1/embeddings                    Text embeddings
GET  /v1/models                        List available models
GET  /v1/providers                     Provider configuration
GET  /health/live                      Liveness probe
GET  /health/ready                     Readiness (checks providers)
GET  /metrics                          Prometheus metrics
GET  /config                           Current configuration
```

### Provider Selection Algorithm

1. **Try preferred provider** (if specified and healthy)
2. **Sort by priority** (lower = higher priority)
3. **Select first healthy provider** supporting the model
4. **If enable_fallback=true**: try any remaining healthy provider
5. **Raise error** if no provider available

### Retry Strategy

```
Per-provider configuration:
  max_retries: 3 (configurable)
  retry_delay: 1.0s (exponential backoff: 1s, 2s, 4s, ...)
  
Retries on:
  - Timeout
  - Rate limit (429)
  - Server errors (5xx)
  
No retry on:
  - Authentication failure (401)
  - Invalid input (400)
```

### Example Usage

**Chat Completion (through gateway):**
```bash
curl -X POST http://localhost:8000/litellm/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4",
    "messages": [{"role": "user", "content": "Hello"}],
    "temperature": 0.7,
    "enable_fallback": true
  }'

# Response:
{
  "content": "Hello! How can I help?",
  "model": "gpt-4",
  "provider": "openai",
  "usage": {
    "prompt_tokens": 10,
    "completion_tokens": 15,
    "total_tokens": 25
  },
  "finish_reason": "stop",
  "provider_fallback_count": 0
}
```

**Embeddings:**
```bash
curl -X POST http://localhost:8000/litellm/v1/embeddings \
  -H "Content-Type: application/json" \
  -d '{
    "model": "text-embedding-3-small",
    "text": "Sample text"
  }'
```

**List Models:**
```bash
curl http://localhost:8000/litellm/v1/models
```

**Provider Info:**
```bash
curl http://localhost:8000/litellm/v1/providers
```

### Configuration

Via environment variables (docker-compose):

```
# Provider Configuration (all optional)
OPENAI_API_KEY=sk-...
OPENAI_PRIORITY=100

ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_PRIORITY=150

AZURE_API_KEY=...
AZURE_API_BASE=https://xxx.openai.azure.com/
AZURE_PRIORITY=200

OLLAMA_BASE_URL=http://ollama:11434
OLLAMA_PRIORITY=300

VLLM_BASE_URL=http://vllm:8000
VLLM_PRIORITY=400

# Global Settings
DEFAULT_LLM_PROVIDER=openai
LITELLM_CACHE_ENABLED=true
LITELLM_LOG_TOKENS=true
```

### Features

✅ **Provider Abstraction** — Unified interface for all providers  
✅ **Intelligent Selection** — Priority-based with health awareness  
✅ **Automatic Retries** — Exponential backoff (1s, 2s, 4s)  
✅ **Smart Fallback** — Automatic fallback to alternative providers  
✅ **Health Monitoring** — Continuous health checks on all providers  
✅ **Metrics Collection** — Request counts, duration, errors, token usage  
✅ **OpenTelemetry** — Distributed tracing to Jaeger  
✅ **OpenAI Compatible** — Works with OpenAI SDK and libraries  

### Request Flow

```
Client (localhost:8000)
  → POST /litellm/v1/chat/completions
  → Kong routes to litellm-service
  → LiteLLM Service (8001)
    ├─ Select provider (priority-based)
    ├─ Retry with exponential backoff
    └─ Fallback to alternative if needed
  → Selected Provider (OpenAI, Azure, Anthropic, Ollama, vLLM)
  → Response with metrics & fallback count
```

---

## 📡 Platform API Service

### Overview

Core API infrastructure providing foundational endpoints, health checks, metrics, and middleware for authentication and observability.

**Location:** `services/platform/api/`  
**Port:** 7000 (host) → 8000 (container)  
**Type:** FastAPI application  
**Language:** Python 3.11  

### Endpoints

#### Health Checks

```
GET /health/live       → Liveness probe (is service running?)
GET /health/ready      → Readiness probe (ready for traffic?)
```

**Example:**
```bash
curl http://localhost:7000/health/live
# Response: {"status": "healthy", "checks": {"service": true}}
```

#### Status Information

```
GET /                           → Service info
GET /api/v1/status/info         → Service metadata
GET /api/v1/status/ready-detailed → Detailed component status
```

**Example:**
```bash
curl http://localhost:7000/api/v1/status/info
# Response: {
#   "service": "platform-api",
#   "version": "0.1.0",
#   "status": "running"
# }
```

#### System

```
GET /metrics           → Prometheus metrics
GET /docs              → Swagger UI
GET /redoc             → ReDoc
GET /openapi.json      → OpenAPI schema
```

### Key Features

- **100% Type Hints** — Full mypy strict mode compliance
- **Structured Logging** — JSON output via platform-sdk
- **OpenTelemetry Integration** — Automatic span creation
- **Prometheus Metrics** — Request tracking (count, duration)
- **Error Handling** — Consistent error responses
- **Middleware Stack** — Error, correlation ID, metrics
- **Dependency Injection** — Clean FastAPI patterns
- **No Business Logic** — Pure infrastructure foundation

### Testing Platform API

```bash
# Local development
cd services/platform/api
python -m uvicorn src.main:app --reload

# Docker
docker build -t platform-api:latest .
docker run -p 8000:8000 platform-api:latest

# Health check
curl http://localhost:8000/health/live

# View API docs
open http://localhost:8000/docs
```

### Code Structure

```
services/platform/api/
├── src/
│   ├── main.py              # FastAPI application
│   ├── api/
│   │   ├── health.py        # Health check endpoints
│   │   └── status.py        # Status endpoints
│   ├── middleware/          # Prometheus metrics
│   ├── dependencies/        # Dependency injection
│   └── models/              # Shared models
├── tests/                   # Test suite
├── Dockerfile               # Container
└── README.md                # Service documentation
```

---

## 🔍 Agent Registry Service

### Overview

Complete agent discovery and management system enabling agents to register, be discovered, and be managed across the platform.

**Location:** `services/control-plane/agent-registry/`  
**Port:** 8003 (host) → 8000 (container)  
**Type:** FastAPI + SQLAlchemy + PostgreSQL  
**Language:** Python 3.11  

### Core Features

**1. Agent Registration** ✅
- Register agents with metadata
- Unique name enforcement
- Ownership tracking (user, email, team)
- Initial version creation (1.0.0)
- Custom metadata support

**2. Agent Discovery** ✅
- Get by ID
- Get by name
- Complete details with all metadata
- Version history
- Health status

**3. Full-Text Search** ✅
- Query-based search (name + description)
- Tag filtering (multi-select)
- Capability filtering (multi-select)
- Owner filtering
- Pagination (limit/offset)

**4. Version Management** ✅
- Publish new versions
- Semantic versioning (1.0.0, 2.0.1, etc.)
- Stability flags (stable vs. beta)
- Changelog tracking
- Download counters

**5. Health Status** ✅
- Status tracking (healthy, degraded, unhealthy)
- Uptime percentage monitoring
- Last check timestamp
- Optional status message

**6. Ownership Tracking** ✅
- Owner ID, name, email
- Team assignment
- Owner-based queries

**7. Tag System** ✅
- Multiple tags per agent
- Tag-based search
- GIN index optimization

**8. Custom Metadata** ✅
- JSONB storage
- Flexible structure
- Full storage/retrieval

### Endpoints

#### Registration

```
POST /api/v1/agents
Content-Type: application/json

{
  "name": "my-agent",
  "version": "1.0.0",
  "description": "Agent description",
  "owner_id": "user-123",
  "owner_name": "John Doe",
  "owner_email": "john@example.com",
  "team": "ai-team",
  "capabilities": ["chat", "search"],
  "tags": ["production"],
  "metadata": {}
}

Response: 201 Created
{
  "id": "uuid",
  "name": "my-agent",
  "description": "...",
  "current_version": {...},
  "ownership": {...},
  "health_status": {...},
  "capabilities": [...],
  "tags": [...],
  "metadata": {},
  "created_at": "...",
  "updated_at": "..."
}
```

#### Discovery

```
GET /api/v1/discover/{agent_id}
GET /api/v1/discover/by-name/{agent_name}

Response: 200 OK
{...full agent details...}
```

#### Search

```
POST /api/v1/search
{
  "query": "search term",
  "tags": ["tag1", "tag2"],
  "capabilities": ["chat"],
  "owner_id": "user-123",
  "limit": 50,
  "offset": 0
}

Response: 200 OK
{
  "total": 42,
  "limit": 50,
  "offset": 0,
  "agents": [{...}, {...}]
}
```

Convenience endpoints:
```
GET /api/v1/search/by-tag/{tag}?limit=50&offset=0
GET /api/v1/search/by-capability/{capability}?limit=50&offset=0
```

#### Version Management

```
POST /api/v1/agents/{agent_id}/versions
{
  "version": "2.0.0",
  "is_stable": true,
  "changelog": "New features..."
}

Response: 200 OK
{...updated agent with new version...}
```

#### Health Status

```
PATCH /api/v1/agents/{agent_id}/health?status=healthy&uptime=99.5&message=All+systems+operational

Response: 200 OK
{...updated agent with new health status...}
```

#### Metadata Update

```
PATCH /api/v1/agents/{agent_id}
{
  "description": "New description",
  "capabilities": ["chat", "search"],
  "tags": ["updated"],
  "metadata": {"key": "value"}
}

Response: 200 OK
{...updated agent...}
```

### Database Schema

**agents table**
```sql
├─ id (UUID PK)
├─ name (VARCHAR, UNIQUE, indexed)
├─ description (TEXT)
├─ current_version (VARCHAR)
├─ owner_id (VARCHAR, indexed)
├─ owner_name (VARCHAR)
├─ owner_email (VARCHAR)
├─ team (VARCHAR, nullable)
├─ health_status (VARCHAR: healthy/degraded/unhealthy)
├─ health_checked_at (TIMESTAMP)
├─ uptime_percentage (FLOAT)
├─ health_message (TEXT)
├─ capabilities (ARRAY, GIN indexed)
├─ tags (ARRAY, GIN indexed)
├─ metadata (JSONB)
├─ created_at (TIMESTAMP, indexed)
└─ updated_at (TIMESTAMP)
```

**agent_versions table**
```sql
├─ id (UUID PK)
├─ agent_id (UUID FK, indexed)
├─ version (VARCHAR)
├─ is_stable (BOOLEAN)
├─ changelog (TEXT)
├─ released_at (TIMESTAMP, indexed)
├─ download_count (INTEGER)
└─ created_at (TIMESTAMP)
```

### Testing Agent Registry

```bash
# Register agent
curl -X POST http://localhost:8003/api/v1/agents \
  -H "Content-Type: application/json" \
  -d '{
    "name": "test-agent",
    "version": "1.0.0",
    "description": "Test agent",
    "owner_id": "user-1",
    "owner_name": "Test User",
    "owner_email": "test@example.com",
    "capabilities": ["chat"],
    "tags": ["test"]
  }'

# Discover agent
curl http://localhost:8003/api/v1/discover/by-name/test-agent

# Search agents
curl -X POST http://localhost:8003/api/v1/search \
  -H "Content-Type: application/json" \
  -d '{"query": "test", "limit": 10}'

# Publish version
curl -X POST http://localhost:8003/api/v1/agents/[ID]/versions \
  -H "Content-Type: application/json" \
  -d '{
    "version": "2.0.0",
    "is_stable": true,
    "changelog": "Major update"
  }'

# Update health
curl -X PATCH "http://localhost:8003/api/v1/agents/[ID]/health?status=healthy&uptime=99.8"

# View docs
open http://localhost:8003/docs
```

---

## 📦 Platform SDK

### Overview

Shared library providing reusable components for all services including configuration, logging, tracing, database clients, middleware, and models.

**Location:** `sdk/platform-sdk/`  
**Language:** Python 3.11  

### 13 Reusable Modules

1. **config.py** — Centralized Settings class (Pydantic)
   - Environment-based configuration
   - Validation and defaults
   - Development/staging/production profiles

2. **logging.py** — Structured JSON logging
   - structlog integration
   - JSON output formatting
   - Module-level loggers

3. **observability.py** — OpenTelemetry setup
   - Jaeger exporter
   - Prometheus metrics
   - Tracer creation

4. **clients/** — Database & service clients
   - PostgreSQL (async pool)
   - Redis (async, with TTL)
   - MinIO (S3-compatible)
   - Kafka (producer/consumer)
   - LiteLLM (LLM access)
   - Temporal (workflow)
   - All with health_check() methods

5. **auth/jwt.py** — JWT token management
   - Token creation with claims
   - Token verification
   - Configurable expiration

6. **middleware/** — FastAPI middleware
   - error_handler_middleware
   - correlation_id_middleware
   - auth_middleware

7. **models.py** — Shared Pydantic models
   - AgentCard
   - HealthResponse
   - ErrorResponse
   - Pagination metadata

8. **exceptions.py** — Typed exceptions
   - PlatformError (base)
   - ValidationError
   - NotFoundError
   - AuthenticationError
   - AuthorizationError
   - DatabaseError
   - ExternalServiceError

9. **utils/decorators.py** — Useful decorators
   - @async_retry (exponential backoff)
   - @async_trace (OpenTelemetry spans)
   - @rate_limit (call limiting)

### Usage in Services

```python
from platform_sdk import (
    Settings,
    get_logger,
    setup_logging,
    setup_observability,
    tracer,
    error_handler_middleware,
    correlation_id_middleware,
    HealthResponse,
)

# Setup
settings = Settings()
setup_logging(settings.log_level, settings.log_format)
setup_observability(settings)

logger = get_logger(__name__)

# Use in code
logger.info("event", detail="value")
with tracer.start_as_current_span("operation"):
    # code here
    pass
```

---

## 🧪 Sample Agents

### Google ADK Agent

Conversational agent using Google ADK framework.

**Location:** `services/sample-agents/google-adk-agent/`  
**Port:** 8010  
**Type:** Session-based conversation  

**Features:**
- Multi-turn conversation
- Session state management
- Context preservation
- Uses LiteLLM for LLM calls
- Full observability

**Run:**
```bash
docker compose --profile gateways up -d google-adk-agent
curl -X POST http://localhost:8010/invoke \
  -H "Content-Type: application/json" \
  -d '{"query": "Hello", "session_id": "test"}'
```

### Research Agent

Multi-step reasoning agent using LangGraph.

**Location:** `services/sample-agents/research-agent/`  
**Port:** 8011  
**Type:** Multi-step reasoning  

**Features:**
- Iterative research workflow
- Web search capability
- Analysis and synthesis
- LangGraph state machine
- Full tracing

**Run:**
```bash
docker compose --profile gateways up -d research-agent
curl -X POST http://localhost:8011/invoke \
  -H "Content-Type: application/json" \
  -d '{"query": "Research quantum computing", "max_iterations": 3}'
```

---

## 🐳 Docker Compose Stack

### Overview

Production-quality Docker Compose configuration optimized for 8GB Apple Silicon Macs using OrbStack.

**File:** `docker-compose.yml`  
**Profiles:** core, platform, observability, gateways  

### Profile Selection

| Profile | Services | Memory | Startup | Best For |
|---------|----------|--------|---------|----------|
| **core** | PostgreSQL, Redis, MinIO | 750MB | 30s | Database dev |
| **platform** | + Kafka, Temporal, Vault, Backstage, APIs | 2.6GB | 60s | Full dev ⭐ |
| **observability** | + Prometheus, Grafana, Jaeger, Langfuse | 2.2GB | 60s | Monitoring |
| **gateways** | + LiteLLM, MCP, Sample Agents | 6-7GB | 120s | Complete stack |

### Start Commands

```bash
# Lightweight
docker compose --profile core up -d

# Development (recommended)
docker compose --profile platform up -d

# With monitoring
docker compose --profile observability up -d

# Full stack
docker compose --profile gateways up -d
```

### Service Ports

| Service | Port | URL | Notes |
|---------|------|-----|-------|
| **Kong (API Gateway)** | **8000** | **http://localhost:8000** | **MAIN ENTRY POINT — sole gateway, external + internal** |
| **LiteLLM Service** | **8001** | **http://localhost:8001/docs** | **LLM Provider Abstraction** |
| Platform API | 7000 | http://localhost:7000/docs | Via Kong: /platform-api/* |
| Agent Registry | 8003 | http://localhost:8003/docs | Via Kong: /agent-registry/* |
| MCP Gateway | 8002 | — | Via Kong: /mcp-gateway/* |
| PostgreSQL | 5432 | psql -h localhost -U agent_user | — |
| Redis | 6379 | redis-cli -a dev-password | — |
| MinIO | 9000-9001 | http://localhost:9001 | — |
| Kafka | 9092 | — | — |
| Temporal | 7233 | — | — |
| Temporal UI | 8080 | http://localhost:8080 | — |
| Prometheus | 9090 | http://localhost:9090 | — |
| Grafana | 3001 | http://localhost:3001 | — |
| Jaeger | 16686 | http://localhost:16686 | — |
| Langfuse | 3002 | http://localhost:3002 | — |
| Backstage | 3000 | http://localhost:3000 | — |
| Vault | 8200 | http://localhost:8200 | — |

### Management Commands

```bash
# View status
docker compose ps

# View logs
docker compose logs -f [service_name]

# Restart service
docker compose restart [service_name]

# Stop all
docker compose down

# Clean everything
docker compose down -v
```

### Health Checks

```bash
# Platform API
curl http://localhost:7000/health/live

# Agent Registry
curl http://localhost:8003/health/live

# PostgreSQL
docker compose exec postgres pg_isready -U agent_user

# Redis
redis-cli -a dev-password ping

# Jaeger
curl http://localhost:16686/api/services
```

---

## 🧪 Testing

### Test Structure

```
tests/
├── unit/              # Fast, isolated tests
├── integration/       # With real services
└── e2e/               # Full workflows
```

### Running Tests

```bash
# All tests
pytest

# Specific service
pytest services/platform/api/tests/

# With coverage
pytest --cov=services

# Watch mode
ptw

# Specific test
pytest services/platform/api/tests/test_health.py::test_liveness_probe -v
```

### Test Commands

```bash
# Platform API tests
cd services/platform/api
pytest tests/

# Agent Registry tests
cd services/control-plane/agent-registry
pytest tests/

# Platform SDK tests
cd sdk/platform-sdk
pytest tests/
```

---

## 🔐 Security

### Authentication

Services use JWT tokens via platform-sdk middleware:

```python
from platform_sdk import require_auth

@app.get("/secure")
async def secure_endpoint(user = Depends(require_auth)):
    return {"user": user}
```

### Configuration

All services configured via environment variables (no secrets in code):

```bash
# Copy example
cp .env.example .env

# Edit for your environment
vi .env

# Load when running
source .env
docker compose up -d
```

### Pre-commit Hooks

Automatic checks before commits:

```bash
# Install
pre-commit install

# Run manually
pre-commit run --all-files
```

---

## 📊 Monitoring & Observability

### Logging

All services output structured JSON logs:

```json
{
  "timestamp": "2026-07-05T12:00:00Z",
  "level": "INFO",
  "logger": "src.api",
  "event": "agent_registered",
  "agent_id": "uuid-123",
  "owner": "user-1"
}
```

### Metrics

Prometheus metrics available on all services:

```
# Request counts
service_requests_total{method="POST", endpoint="/agents", status="201"}

# Request duration
service_request_duration_seconds{method="GET", endpoint="/discover"}

# View in Prometheus
open http://localhost:9090
```

### Tracing

All operations traced to Jaeger:

```
# View traces
open http://localhost:16686

# Search by service: platform-api, agent-registry
# Search by operation: register_agent, search_agents
# Correlation IDs link requests across services
```

### Dashboards

Grafana pre-configured with Prometheus datasource:

```
open http://localhost:3001
Username: admin
Password: admin
```

---

## 📚 Development Workflow

### Code Quality

```bash
# Lint & format
ruff check services/ --fix
ruff format services/

# Type checking
mypy services/

# Pre-commit checks (automatic on commit)
pre-commit run --all-files
```

### Git Workflow

```bash
# Create feature branch
git checkout -b feature/description

# Make changes
# Run tests: pytest
# Lint: ruff check --fix

# Commit
git add .
git commit -m "feat: Description of changes"

# Push
git push origin feature/description

# Create pull request
```

### Common Development Tasks

```bash
# Start development stack
docker compose --profile platform up -d

# Run tests with coverage
pytest --cov=services --cov-report=html

# Start service locally
cd services/control-plane/agent-registry
python -m uvicorn src.main:app --reload

# View logs
docker compose logs -f agent-registry

# Rebuild service
docker compose up -d --build agent-registry
```

---

## 🚀 Deployment

### Kubernetes

```bash
# Deploy all services
helm install agent-platform ./infrastructure/helm/ \
  --namespace production \
  --values infrastructure/helm/values-production.yaml

# Check deployment
kubectl get pods -n production
kubectl logs -f deployment/agent-registry -n production

# Update service
helm upgrade agent-platform ./infrastructure/helm/ \
  --namespace production
```

### Docker Compose (Production)

```bash
# Build images
docker compose build

# Run services
docker compose -f docker-compose.yml up -d

# View status
docker compose ps
```

### Environment Setup

For production, configure:

```bash
# Security
JWT_SECRET_KEY=<generate-strong-key>
POSTGRES_PASSWORD=<strong-password>
REDIS_PASSWORD=<strong-password>

# Logging
LOG_LEVEL=WARNING
LOG_FORMAT=json

# Observability
OTEL_SAMPLE_RATE=0.1
JAEGER_AGENT_HOST=<prod-jaeger>
JAEGER_AGENT_PORT=6831

# API
API_WORKERS=8
API_TIMEOUT=60
```

---

## 📖 Documentation

### Project Documentation

- **[CLAUDE.md](CLAUDE.md)** — Development guidance for Claude Code
- **[STRUCTURE.md](docs/STRUCTURE.md)** — Repository layout, service ports, deployment paths
- **[ARCHITECTURE.md](docs/ARCHITECTURE.md)** — System architecture

### Service Documentation

- **[Platform API README](services/platform/api/README.md)**
- **[Agent Registry README](services/control-plane/agent-registry/README.md)**
- **[Platform SDK README](sdk/platform-sdk/README.md)**
- **[Google ADK Agent README](services/sample-agents/google-adk-agent/README.md)**
- **[Research Agent README](services/sample-agents/research-agent/README.md)**

---

## 🎯 Architecture Decisions

### Why This Stack?

1. **FastAPI** — Modern, fast, built-in OpenAPI support
2. **PostgreSQL** — Proven, feature-rich, pgvector for embeddings
3. **LangGraph** — State-machine agents with full control
4. **Temporal** — Durable workflow orchestration
5. **LiteLLM** — Provider-agnostic LLM access
6. **OpenTelemetry** — Observability standard
7. **Docker Compose** — Local development on 8GB Macs
8. **Kubernetes** — Production scaling

### Design Principles

✅ **Async-first** — All I/O non-blocking  
✅ **Type-safe** — 100% type hints  
✅ **Observable** — Logging, tracing, metrics everywhere  
✅ **Modular** — Independent services, clear boundaries  
✅ **Testable** — Dependency injection, mocked tests  
✅ **Secure** — JWT auth, RBAC, secrets management  
✅ **Scalable** — Stateless services, connection pooling  

---

## 🔄 Project Status

### Completed ✅

- [x] Monorepo structure
- [x] Platform SDK (13 modules)
- [x] Platform API Service
- [x] Agent Registry Service (complete)
- [x] Google ADK Sample Agent
- [x] Research Sample Agent
- [x] Docker Compose Stack
- [x] Documentation

### Next Steps 🚧

- [ ] Additional sample agents
- [ ] MCP Registry Service
- [ ] Workflow Registry Service
- [ ] Backstage integration
- [ ] Kubernetes Helm charts (production-ready)
- [ ] End-to-end tests
- [ ] Performance benchmarks

---

## 🤝 Contributing

### Getting Help

1. **GitHub Issues** — Report bugs and request features
2. **GitHub Discussions** — Ask questions and share ideas
3. **Email** — chiranjitaws11@gmail.com
4. **Code Examples** — See service READMEs

### Development Guidelines

1. Check [CLAUDE.md](CLAUDE.md) for detailed development guidance
2. Run tests: `pytest --cov=services`
3. Lint code: `ruff check --fix && ruff format`
4. Type check: `mypy services/`
5. Commit with clear messages
6. Push and create pull request

---

## 📄 License

Apache License 2.0

---

## 📞 Support & Contact

**Repository:** https://github.com/your-repo/agent-platform  
**Issues:** https://github.com/your-repo/agent-platform/issues  
**Email:** chiranjitaws11@gmail.com  

---

## 🎓 Learning Resources

### Getting Started Guides

1. **[Quick Start](#-quick-start)** — 5-minute setup
2. **[Architecture](#-architecture)** — System design
3. **[Platform API](#-platform-api-service)** — First service
4. **[Agent Registry](#-agent-registry-service)** — Discovery system
5. **[Docker Compose](#-docker-compose-stack)** — Local development
6. **[Testing](#-testing)** — Writing tests

### Video Walkthroughs

(Links to be added)

### Example Projects

- Google ADK Agent: `services/sample-agents/google-adk-agent/`
- Research Agent: `services/sample-agents/research-agent/`

---

**Last Updated:** July 5, 2026  
**Version:** 0.1.0  
**Status:** Production-Ready (Core Services)
