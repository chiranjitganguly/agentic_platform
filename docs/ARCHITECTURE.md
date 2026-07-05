# Enterprise Agent Platform - System Architecture

Comprehensive documentation of the system design, components, interactions, and deployment patterns for the Enterprise Agent Platform.

**Last Updated:** July 5, 2026  
**Version:** 0.3.0  
**Status:** Production-Ready (Core Services + API Gateway + LiteLLM)

---

## Table of Contents

1. [System Overview](#system-overview)
2. [Architectural Layers](#architectural-layers)
3. [Core Services](#core-services)
4. [Infrastructure & Data Layer](#infrastructure--data-layer)
5. [Observability Stack](#observability-stack)
6. [Control Plane](#control-plane)
7. [Data Flow](#data-flow)
8. [Security Architecture](#security-architecture)
9. [Deployment Patterns](#deployment-patterns)
10. [Design Decisions](#design-decisions)
11. [Future Architecture](#future-architecture)

---

## System Overview

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Client Applications                         │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │            API Gateway (Port 6000)                           │  │
│  │  ├─ Universal routing endpoint                               │  │
│  │  ├─ Rate limiting (1000 req/min per IP)                      │  │
│  │  ├─ Upstream health checking                                 │  │
│  │  ├─ Request forwarding with headers                          │  │
│  │  ├─ Metrics collection                                       │  │
│  │  └─ OpenTelemetry tracing                                    │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                           │                                        │
│  ┌──────────────┬─────────┴──────────────┬──────────────────────┐  │
│  │              │                        │                      │  │
│  ▼              ▼                        ▼                      ▼  │
│ Platform API  Agent Registry          LiteLLM Service     MCP Gateway
│ (7000)        (8003)                  (8001)              (8002)
│ - Status      - Discovery             - Chat              - Tools
│ - Health      - Versions              - Embeddings        - Schemas
│ - Metrics     - Search                - Providers         - Discovery
│               - Tags                  - Fallback
│ - Status      - Discovery             - LLM routing       - Tools
│ - Health      - Versions              - Cost tracking     - Schemas
│ - Metrics     - Search                - Fallback          - Discovery
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
                            │
         ┌──────────────────┼──────────────────┐
         │                  │                  │
    ┌────▼─────┐    ┌──────▼────────┐   ┌────▼──────┐
    │PostgreSQL│    │Redis (Cache)  │   │MinIO      │
    │+ pgvector│    │+ Persistence  │   │(Storage)  │
    └──────────┘    └───────────────┘   └───────────┘
         │
    ┌────▼─────────────────────────────────┐
    │  Kafka (KRaft) - Event Streaming    │
    │  └─ Agent lifecycle events           │
    │  └─ Workflow state changes           │
    │  └─ Audit logs                       │
    └────┬─────────────────────────────────┘
         │
    ┌────▼──────────────────────────────────┐
    │  Temporal - Workflow Orchestration   │
    │  └─ Multi-step workflows             │
    │  └─ Durability guarantees            │
    │  └─ Compensation logic               │
    └────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────┐
│             Observability Stack (Complete)                           │
├──────────────────────────────────────────────────────────────────────┤
│ Prometheus (9090) ← Metrics Collection                              │
│ Grafana (3001) ← Dashboards & Visualization                        │
│ Jaeger (16686) ← Distributed Tracing (OpenTelemetry)               │
│ Langfuse (3002) ← LLM Monitoring & Cost Tracking                   │
└──────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────┐
│             Control Plane (Orchestration & Management)               │
├──────────────────────────────────────────────────────────────────────┤
│ Backstage (3000) - Developer Portal                                 │
│ ├─ Agent Registry UI                                                │
│ ├─ Workflow Registry                                                │
│ ├─ MCP Server Registry                                              │
│ └─ System Monitoring Dashboards                                     │
│                                                                      │
│ Vault (8200) - Secrets Management                                   │
│ ├─ API keys & credentials                                           │
│ ├─ LLM provider secrets                                             │
│ └─ Database passwords                                               │
└──────────────────────────────────────────────────────────────────────┘
```

### System Principles

**Core Design Principles:**

1. **Async-First Design** — All I/O operations are non-blocking
2. **Type Safety** — 100% type hints, mypy strict mode
3. **Observability** — Logging, tracing, metrics everywhere
4. **Modularity** — Clear service boundaries, API-based communication
5. **Provider Agnostic** — LiteLLM for all LLM access
6. **Twelve-Factor App** — Environment-based configuration
7. **Production Ready** — Health checks, graceful shutdown, error handling

---

## Architectural Layers

### 1. API Layer (Presentation & Interface)

**Purpose:** HTTP interfaces for system access and control

**Current Services:**
- **Platform API** (Port 7000)
  - Core infrastructure endpoints
  - Health checks (liveness/readiness)
  - Metrics export
  - OpenAPI documentation
  
- **Agent Registry** (Port 8003)
  - Agent registration & discovery
  - Version management
  - Search & filtering
  - Health status tracking

**Key Characteristics:**
- FastAPI for high performance
- Pydantic for request/response validation
- OpenAPI documentation auto-generated
- Comprehensive error handling
- JWT authentication ready

### 2. Service Layer (Business Logic)

**Purpose:** Core business operations and data management

**Current Services:**
- **Agent Registry Service**
  - Agent lifecycle management
  - Metadata persistence
  - Search & discovery logic
  - Health monitoring

**Future Services:**
- MCP Registry Service (Tool discovery)
- Workflow Registry Service (Workflow management)
- Agent Runtime (Agent execution)
- Workflow Engine (Temporal integration)

### 3. Gateway Layer (Integration & Routing)

**Purpose:** External service integration and protocol bridging

**Current Services:**
- **LiteLLM Service** (Port 8001)
  - Provider-agnostic LLM access
  - Intelligent provider selection
  - Automatic retries & fallback
  - Multi-provider support (OpenAI, Azure, Anthropic, Ollama, vLLM)
  
- **LiteLLM Proxy** (Port 8001, legacy)
  - All LLM access
  - Provider abstraction
  - Cost tracking
  - Fallback strategy

- **MCP Gateway** (Port 8002)
  - Tool routing
  - Schema discovery
  - Error handling

### 4. Data Layer (Persistence & Caching)

**Purpose:** Durable data storage and high-speed access

**Components:**

**PostgreSQL**
- All structured data
- ACID guarantees
- pgvector for embeddings
- Connection pooling

**Redis**
- Session state
- Query caching
- Rate limiting
- LRU eviction

**MinIO**
- Agent artifacts
- Conversation histories
- Model checkpoints
- S3-compatible API

**Kafka**
- Event streaming
- KRaft mode
- Pub/Sub pattern
- Durable persistence

**Temporal**
- Workflow state
- Execution history
- Compensation logic
- Retry policies

---

## Core Services

### API Gateway Service

**Location:** services/gateways/api-gateway/  
**Port:** 6000 (ENTRY POINT)  
**Technology:** FastAPI + Python 3.11  
**Purpose:** Central routing and orchestration layer

**Key Features:**
- Universal routing endpoint (`/{path:path}`)
- Rate limiting (1000 req/min per IP)
- Upstream health checking
- Request forwarding with header preservation
- Metrics collection & OpenTelemetry tracing
- Timeout handling (configurable per service)
- Error handling (502, 503, 504)

**Routing Configuration:**
- `/platform/*` → Platform API (7000)
- `/agents/*` → Agent Registry (8003)
- `/llm/*` → LiteLLM Service (8001)
- `/mcp/*` → MCP Gateway (8002)

### LiteLLM Service

**Location:** services/gateways/litellm-service/  
**Port:** 8001  
**Technology:** FastAPI + Python 3.11  
**Purpose:** Provider-agnostic LLM access with intelligent selection and fallback

**Supported Providers:**
- OpenAI (gpt-4, gpt-4-turbo, gpt-3.5-turbo) — Priority 100
- Azure OpenAI (gpt-4, gpt-35-turbo) — Priority 200
- Anthropic (claude-3-opus, sonnet, haiku) — Priority 150
- Ollama (local, llama2, mistral) — Priority 300
- vLLM (local, Meta Llama 2, Mistral) — Priority 400

**Key Features:**
- Provider abstraction layer (5 implementations)
- Intelligent provider selection algorithm
- Automatic retries with exponential backoff (1s, 2s, 4s)
- Smart fallback to alternative providers
- Continuous health monitoring
- Prometheus metrics collection
- OpenTelemetry distributed tracing
- OpenAI API compatibility
- Per-provider configuration

**Endpoints:**
- POST /v1/chat/completions — Chat completion
- POST /v1/embeddings — Text embeddings
- GET /v1/models — List available models
- GET /v1/providers — Provider configuration
- GET /health/live, /health/ready — Health checks
- GET /metrics — Prometheus metrics

**Provider Selection Algorithm:**
1. Try preferred provider (if specified & healthy)
2. Sort by priority (lower = higher)
3. Select first healthy provider supporting model
4. If fallback enabled: try any remaining provider
5. Raise error if no provider available

**Retry Strategy:**
- Max retries: 3 (per-provider configurable)
- Exponential backoff: 1s → 2s → 4s
- Retries on: timeout, rate-limit (429), server errors (5xx)
- No retry on: auth (401), invalid input (400)

### Platform API Service

**Location:** services/platform/api/  
**Port:** 7000  
**Technology:** FastAPI + Python 3.11  
**Purpose:** Foundation API infrastructure (accessed via Gateway at port 6000)

**Key Features:**
- 100% type-safe (mypy strict)
- OpenTelemetry integration
- Structured JSON logging
- Prometheus metrics
- Error handling middleware
- Correlation ID tracking

### Agent Registry Service

**Location:** services/platform/agent-registry/  
**Port:** 8003  
**Technology:** FastAPI + SQLAlchemy + PostgreSQL  
**Purpose:** Agent discovery and lifecycle management (accessed via Gateway at port 6000)

**Endpoints:** 12+ REST endpoints for:
- Registration
- Discovery
- Search (advanced, by tag, by capability)
- Version management
- Health status
- Metadata updates

**Database Schema:**
- agents table (20+ columns)
- agent_versions table (version history)
- GIN indexes for array searches
- Optimized for common queries

---

## Infrastructure & Data Layer

### PostgreSQL Database

- Version 16 (Alpine)
- pgvector extension
- Pool: 10 + 5 overflow
- Databases: agent_platform, backstage, temporal, litellm, langfuse

### Redis Cache

- Version 7 (Alpine)
- Max Memory: 512MB
- LRU eviction policy
- AOF persistence

### Kafka Event Streaming

- KRaft mode (no Zookeeper)
- 3 partitions default
- Topics: agent.lifecycle, workflow.*, audit.log

---

## Observability Stack

### Logging

- Structured JSON via platform-sdk
- All services → stdout
- Correlation IDs for tracing
- Log levels: DEBUG, INFO, WARNING, ERROR, CRITICAL

### Metrics

- Prometheus collection
- Service-level metrics
- Database metrics
- Cache hit rates
- LLM token tracking

### Tracing

- OpenTelemetry → Jaeger
- Span hierarchy
- Service name tags
- Configurable sampling

---

## Security Architecture

### Authentication & Authorization

- JWT tokens in Authorization header
- Token validation via middleware
- Configurable expiration (default: 24h)
- Claims-based authorization

### Data Protection

- TLS 1.3 for all external APIs
- Vault for secrets
- Encrypted volumes
- PII compliance

---

## Deployment Patterns

### Local Development

```bash
docker compose --profile platform up -d
```

**Profiles:**
- core (750MB)
- platform (2.6GB) ← RECOMMENDED
- observability (complete)
- gateways (all services)

### Kubernetes

```bash
helm install agent-platform ./infrastructure/helm/ \
  --namespace production \
  --values values-production.yaml
```

---

## Design Decisions

### Why PostgreSQL + SQLAlchemy?

✅ Strong consistency for agent metadata  
✅ ACID transactions  
✅ pgvector for embeddings  
✅ Mature Python ORM  

### Why LiteLLM Proxy?

✅ Provider abstraction  
✅ Cost tracking & quotas  
✅ Fallback strategy  
✅ Centralized logging  

### Why Temporal for Workflows?

✅ Durable execution  
✅ Compensation logic  
✅ Time-based scheduling  
✅ Strong consistency  

### Why Kafka with KRaft?

✅ Event durability  
✅ Replay capability  
✅ Topic partitioning  
✅ KRaft removes Zookeeper  

---

## Future Architecture

### Phase 2: Agent Execution & Orchestration

- **Agent Runtime** — Execute LangGraph agents
- **Workflow Engine** — Temporal integration
- **Agent Orchestrator** — Multi-agent coordination

### Phase 3: Control Plane Enhancement

- **Backstage Integration** — Full UI
- **Notification Service** — Alerts
- **Audit Service** — Compliance logging
- **Analytics Service** — Usage analytics

### Phase 4: Advanced Features

- **Prompt Registry** — Versioned prompts
- **Model Registry** — Fine-tuned models
- **Dataset Service** — Training data
- **Evaluation Framework** — Agent testing

### Phase 5: Enterprise Features

- **Multi-tenancy** — Tenant isolation
- **SAML Integration** — Enterprise SSO
- **Advanced RBAC** — Fine-grained permissions
- **Encryption Policies** — Customer-managed keys

---

## Version History

### v0.1.0 (July 5, 2026)

**Completed:**
- Platform SDK (13 modules)
- Platform API Service (9 endpoints)
- Agent Registry Service (12+ endpoints)
- Docker Compose stack (22+ services)
- Full observability (Prometheus, Grafana, Jaeger)

**Status:** Production-ready for core services

### v0.2.0 (July 5, 2026)

**Completed:**
- API Gateway Service (6000) - central routing layer
- Universal request routing
- Rate limiting middleware
- Upstream health checking
- Metrics collection
- OpenTelemetry integration

**Status:** Production-ready with API Gateway

### v0.3.0 (Current - July 5, 2026)

**Completed:**
- LiteLLM Service (8001) - provider-agnostic LLM access
- Provider abstraction (5 implementations)
- Intelligent provider selection
- Automatic retries with exponential backoff
- Smart fallback to alternative providers
- Health monitoring on all providers
- Prometheus metrics & OpenTelemetry tracing
- OpenAI API compatibility
- Integration with API Gateway

**Supported Providers:**
- OpenAI (gpt-4, gpt-3.5-turbo)
- Azure OpenAI
- Anthropic (Claude 3)
- Ollama (local)
- vLLM (local)

**Status:** Production-ready with LLM integration

### v0.4.0 (Planned - Q3 2026)

**Planned:**
- Agent Runtime Service
- Workflow Engine integration
- MCP Registry Service
- Backstage integration

### v1.0.0 (Planned - Q4 2026)

**Planned:**
- Complete feature parity
- Kubernetes production deployment
- Enterprise features

---

## How to Update This Document

### When Adding a New Service

1. Add service details to **Core Services** section
2. Update **Architectural Layers** if introducing new pattern
3. Add data flow to **Data Flow** section
4. Document new infrastructure if needed
5. Update **Version History**
6. Update `Last Updated` timestamp

### When Changing Infrastructure

1. Update **Infrastructure & Data Layer** section
2. Update deployment diagrams
3. Document new scaling patterns
4. Update **Deployment Patterns**
5. Update **Version History**

### When Adding New Features

1. Add feature to relevant section
2. Update **Data Flow** if changed
3. Document new integration points
4. Update **Future Architecture** roadmap
5. Update version timeline

---

**Maintained By:** Engineering Team  
**Last Updated:** July 5, 2026  
**Next Review:** August 5, 2026
