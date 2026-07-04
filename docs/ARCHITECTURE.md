# Agent Platform Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        DEVELOPER PORTAL                             │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │  Backstage                                                     │ │
│  │  • Agent Discovery & Management                               │ │
│  │  • Workflow Monitoring                                        │ │
│  │  • MCP Tool Browser                                           │ │
│  │  • Observability Dashboards (Grafana, Prometheus, Jaeger)    │ │
│  └────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                      CONTROL PLANE                                   │
│  ┌─────────────────┐  ┌─────────────────┐  ┌──────────────────────┐│
│  │ Agent Registry  │  │  MCP Registry   │  │ Workflow Registry    ││
│  │                 │  │                 │  │                      ││
│  │ • Agent Cards   │  │ • Tool Schemas  │  │ • Workflow Defs      ││
│  │ • Capabilities  │  │ • Tool Status   │  │ • Execution History  ││
│  │ • Health Status │  │ • Auth Metadata │  │ • Activity Logs      ││
│  └─────────────────┘  └─────────────────┘  └──────────────────────┘│
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                       DATA PLANE                                     │
│  ┌─────────────────────────────────────┐  ┌───────────────────────┐│
│  │   Agent Runtime                     │  │  Workflow Engine      ││
│  │  • Host and run agents              │  │  • Temporal Client    ││
│  │  • LangGraph state machines         │  │  • Workflow exec      ││
│  │  • Route requests to agents         │  │  • Activity handling  ││
│  │  • Manage agent lifecycle           │  │  • Compensation      ││
│  └─────────────────────────────────────┘  └───────────────────────┘│
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                     GATEWAYS & BROKERS                              │
│  ┌──────────────────────┐  ┌──────────────────────────────────────┐│
│  │   MCP Gateway        │  │    LiteLLM Proxy                     ││
│  │                      │  │                                      ││
│  │ • Tool routing       │  │ • Model routing                      ││
│  │ • Schema resolution  │  │ • Fallback handling                  ││
│  │ • Invocation         │  │ • Cost tracking                      ││
│  │ • Registry discovery │  │ • Logging & monitoring               ││
│  └──────────────────────┘  └──────────────────────────────────────┘│
│                                                                      │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │             Kafka (Durable Event Streaming)                  │ │
│  │  • Agent lifecycle events                                     │ │
│  │  • Workflow state changes                                     │ │
│  │  • Audit log                                                  │ │
│  └───────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                    PERSISTENCE & INFRASTRUCTURE                      │
│  ┌─────────────┐  ┌──────────┐  ┌────────────────┐  ┌─────────────┐│
│  │ PostgreSQL  │  │  Redis   │  │     MinIO      │  │   Vault    ││
│  │             │  │          │  │                │  │            ││
│  │ Metadata    │  │ Cache    │  │ File Storage   │  │ Secrets    ││
│  │ Audit logs  │  │ Sessions │  │ Documents      │  │ Rotation   ││
│  │ Workflows   │  │ Queues   │  │ Artifacts      │  │ Keys       ││
│  └─────────────┘  └──────────┘  └────────────────┘  └─────────────┘│
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                    OBSERVABILITY STACK                               │
│  ┌─────────────────────────────────────────────────────────────────┐│
│  │  OpenTelemetry (OTel)                                          ││
│  │  • Traces → Jaeger                                              ││
│  │  • Metrics → Prometheus                                         ││
│  │  • Logs (Structured) → Stdout/Loki                              ││
│  │  • LLM Observability → Langfuse                                 ││
│  └─────────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────────┘
```

---

## Architectural Layers

### 1. Control Plane
**Purpose**: Discovery, monitoring, and management of agents, workflows, and tools.

**Components**:
- **Backstage**: Developer portal UI and plugin ecosystem
- **Agent Registry**: Catalog of agents with metadata, health, versioning
- **MCP Registry**: Catalog of MCP servers and tools with schemas
- **Workflow Registry**: Definition and monitoring of Temporal workflows

**Communication**: REST APIs, OpenAPI specs, event subscriptions

**Database**: PostgreSQL (agent metadata, workflow definitions, audit logs)

---

### 2. Data Plane
**Purpose**: Execute agents and orchestrate workflows.

**Components**:
- **Agent Runtime**:
  - Runs LangGraph state machines
  - Manages agent lifecycle (create, run, stop, delete)
  - Routes requests to agents
  - Handles streaming responses (SSE, WebSocket)
  - Invokes tools through MCP Gateway

- **Workflow Engine**:
  - Temporal client and worker pools
  - Executes workflows (durable, fault-tolerant)
  - Manages activities and compensation
  - Handles long-running agent invocations
  - Provides replay and history

**Communication**: HTTP/REST, JSON-RPC, gRPC (Temporal)

**Database**: PostgreSQL (agent state, execution logs)

**Cache**: Redis (session state, temp data)

---

### 3. Gateways & Brokers

**MCP Gateway**:
- Routes tool invocation requests from agents
- Discovers MCP servers dynamically
- Validates tool schemas
- Handles authentication/authorization per tool
- Rate-limits and monitors tool usage

**LiteLLM Proxy**:
- Single entrypoint for all LLM calls
- Routes to configured providers (OpenAI, Claude, Gemini, etc.)
- Implements fallback strategies
- Tracks costs and usage
- Logs all calls for audit and observability

**Kafka**:
- Durable event stream for critical events
- Agent lifecycle events (created, registered, unregistered, deleted)
- Workflow state changes (started, completed, failed)
- Audit log entries
- Not used for request/response (use HTTP for that)

---

### 4. Persistence Layer

**PostgreSQL**:
- Agent metadata and versioning
- Workflow definitions and execution history
- Audit logs
- User and RBAC data
- MCP server registry
- Configuration

**Redis**:
- Session tokens and authentication state
- Cached query results
- Rate-limit counters
- Pub/Sub for real-time updates
- Temporary workflow state

**MinIO**:
- Agent code and artifacts
- Uploaded documents
- Generated reports and exports
- Long-term storage (S3-compatible)

**Vault**:
- Secret rotation
- API keys and credentials
- SPIFFE/SPIRE certificates
- Encryption keys

---

### 5. Observability

**OpenTelemetry**:
- Instrument all services for tracing and metrics
- Propagate trace context across services
- Standard SDK for Python

**Jaeger**:
- Receives traces from OTel exporters
- Distributed tracing visualization
- Dependency graph
- Performance analysis

**Prometheus**:
- Scrapes /metrics endpoints from all services
- Time-series metrics storage
- Alerting via AlertManager

**Grafana**:
- Visualize Prometheus metrics
- Custom dashboards per service
- Alert visualization

**Langfuse**:
- LLM call observability
- Token counting and costs
- Prompt versioning
- User feedback integration

**Structured Logging**:
- JSON logs from all services
- Centralized to stdout (picked up by container logs)
- Optional: Ship to ELK/Loki for long-term storage

---

## Communication Patterns

### Synchronous (Request/Response)

**HTTP REST**:
- Frontend ↔ API
- Service-to-service calls
- Agent invocation
- Tool schema queries
- Health checks

**JSON-RPC**:
- Complex multi-step flows
- Batch operations
- Advanced request handling

**SSE / WebSocket**:
- Agent response streaming
- Real-time updates
- WebSocket for persistent connections

---

### Asynchronous (Fire-and-Forget)

**Kafka**:
- Only for durable events that must survive outages
- Examples:
  - Agent created/registered/deleted
  - Workflow started/completed
  - Audit log entries
  - Error events that require investigation

**Do NOT use Kafka for**:
- Request/response
- Tool invocation
- LLM calls
- Time-sensitive operations

---

## Data Flow Examples

### Agent Invocation Flow

```
Client
  ↓
  [HTTP POST /agents/{id}/invoke]
  ↓
Agent Runtime
  ↓ (invoke LangGraph)
  ├→ Need LLM? → LiteLLM Proxy → Provider
  │                     ↓ (log all calls)
  │              Langfuse (observability)
  │
  ├→ Need tool? → MCP Gateway
  │                  ↓ (resolve schema)
  │               MCP Server
  │                  ↓
  │               Tool Result
  │                  ↓
  │              Back to agent
  │
  ├→ Each step → Trace span to Jaeger
  │              Metrics to Prometheus
  │
  └→ Agent completes
      ↓
      [HTTP Response]
      ↓
    Client
```

### Workflow Execution Flow

```
Workflow Start Request
  ↓
Workflow Engine (Temporal Client)
  ↓ (submit workflow)
Temporal Server
  ↓ (persist execution)
PostgreSQL
  ↓
Worker (Activity Execution)
  ├→ Call Agent Runtime
  │  ├→ LLM Call
  │  └→ Tool Invocation
  ├→ Persist activity result
  └→ Emit event
      ↓
    Kafka (audit)
    ↓
    Event subscribers
      ↓
    UI updates (WebSocket)
```

### Tool Invocation Flow

```
Agent
  ├─ "I need to use the calendar tool"
  │
Agent Runtime
  ├─ "What's the schema for calendar?"
  │
MCP Gateway
  ├─ Query MCP Registry: calendar tools
  │  ↓
  │  PostgreSQL (cached schemas)
  │
  ├─ Authorization check (JWT)
  │
  ├─ Route to MCP Server (HTTP/SSE)
  │  ↓
  │  MCP Server (external)
  │    └─ Calendar API
  │      ↓
  │      Result
  │
  ├─ Return tool result
  │
Agent Runtime
  ├─ Pass result to agent
```

---

## Deployment Patterns

### Local Development (Docker Compose)

```yaml
# Start with core (8GB Mac compatible)
docker compose --profile core up
# PostgreSQL, Redis, MinIO

# Add platform services
docker compose --profile platform up
# Vault, Auth services

# Add observability
docker compose --profile observability up
# Prometheus, Grafana, Jaeger, Langfuse

# Add gateways
docker compose --profile gateways up
# LiteLLM Proxy, MCP Gateway
```

All services use environment variables from `.env`. No external config servers or complex setup.

### Kubernetes Deployment

```bash
# Same application code, same configuration mechanism
# Uses ConfigMap + Secrets instead of .env
helm install agent-platform ./infrastructure/helm/ \
  --namespace production \
  --values infrastructure/helm/values-production.yaml
```

**Key differences**:
- ConfigMaps for non-secret config
- Secrets for sensitive data
- HorizontalPodAutoscaler for scaling
- ServiceMonitor for Prometheus discovery
- Ingress for external routing
- Pod anti-affinity for distribution
- Resource limits and requests

**No code changes between Docker Compose and Kubernetes.**

---

## Service Dependencies

```
backstage
  ├─ postgres (metadata)
  └─ agent-registry (plugins)

agent-runtime
  ├─ postgres (agent state)
  ├─ redis (caching)
  ├─ litellm-proxy (LLM calls)
  └─ mcp-gateway (tool invocation)

workflow-engine
  ├─ postgres (state)
  ├─ redis (queues)
  └─ temporal (workflow server)

agent-registry
  ├─ postgres (metadata)
  └─ redis (cache)

mcp-registry
  ├─ postgres (metadata)
  └─ redis (cache)

mcp-gateway
  ├─ mcp-registry (schema lookup)
  └─ vault (credentials)

litellm-proxy
  ├─ postgres (logging)
  └─ redis (cache)

postgres: bootstrap all services
redis: all services cache
vault: all services for secrets
minio: object storage (agents, documents)
jaeger: all services send traces
prometheus: all services expose metrics
kafka: event subscribers
```

---

## Security Architecture

```
Public Layer (DMZ)
  ↓ (HTTPS, TLS 1.3)
  
API Gateway / Ingress
  ├─ Rate limiting
  ├─ Request validation
  └─ Initial auth (JWT)
  
  ↓
  
Application Layer
  ├─ JWT validation (every request)
  ├─ RBAC middleware
  ├─ Request/response logging (no PII)
  └─ Service-to-service mTLS (SPIFFE/SPIRE in prod)
  
  ↓
  
Data Layer
  ├─ PostgreSQL (SSL connection)
  ├─ Redis (auth + SSL)
  ├─ MinIO (auth + SSL)
  └─ Secrets via Vault
```

**Authentication**:
- Public API: JWT tokens (exp, sub, permissions)
- Service-to-service: mTLS (Kubernetes), API keys (Docker Compose)
- MCP tool access: OAuth2 or API keys (per-tool in MCP Registry)

**Secrets**:
- Never in source code
- Never in environment variables (use Vault)
- Vault handles rotation automatically
- SPIFFE/SPIRE for certificate management

---

## Scaling Considerations

### Horizontal Scaling

All services are stateless (or store state in shared services):
- Agent Runtime: Stateless, scales horizontally
- Workflow Engine: Stateless, scales with Temporal
- Registries: Stateless, queries shared PostgreSQL
- Gateways: Stateless, routes to shared backends

**Load balancing**: Use Kubernetes Service DNS or external load balancer.

### Vertical Scaling

For development, request specific resources in Helm values:

```yaml
resources:
  requests:
    memory: "256Mi"
    cpu: "250m"
  limits:
    memory: "512Mi"
    cpu: "500m"
```

---

## Monitoring & Alerting

### Key Metrics

```
# Service health
service_up{service="agent-runtime"}
http_requests_total{service="agent-runtime"}
http_request_duration_seconds{service="agent-runtime"}

# Agent metrics
agent_invocations_total{agent_id="..."}
agent_execution_duration_seconds{agent_id="..."}
agent_errors_total{agent_id="..."}

# Tool metrics
tool_invocations_total{tool_id="..."}
tool_execution_duration_seconds{tool_id="..."}
tool_errors_total{tool_id="..."}

# LLM metrics
llm_calls_total{model="gpt-4"}
llm_tokens_total{model="gpt-4", type="input"}
llm_errors_total{model="gpt-4"}

# Database metrics
postgres_connections_active
postgres_query_duration_seconds
redis_commands_total

# Kafka metrics
kafka_messages_total{topic="agent.events"}
kafka_consumer_lag{topic="agent.events", group="..."}
```

### Alerts

Set alerts for:
- Service down (pod not running)
- High error rates (>1% of requests)
- High latency (p99 > threshold)
- Database connection pool exhaustion
- PVC usage >80%
- Kafka consumer lag >5 min

---

## Multi-Tenancy (Future)

Current design is single-tenant. For multi-tenancy:

1. Add `tenant_id` to all database tables
2. Add JWT claim `tenant_id`
3. Add middleware to validate `tenant_id` matches request
4. Isolate PostgreSQL data per tenant (or use row-level security)
5. Isolate Redis data per tenant (prefix keys)
6. Use Kafka topic partitioning by `tenant_id`

---

## Deployment Checklist

- [ ] All services built as Docker images
- [ ] Helm charts tested with `helm lint`
- [ ] Health endpoints responding
- [ ] Metrics endpoints accessible
- [ ] Traces flowing to Jaeger
- [ ] Logs structured and searchable
- [ ] Database migrations applied
- [ ] Secrets configured via Vault
- [ ] Monitoring dashboards created
- [ ] Alert rules deployed
- [ ] Load testing passed
- [ ] Chaos engineering tested
