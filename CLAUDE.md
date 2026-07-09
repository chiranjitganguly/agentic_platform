# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

---

## Project Overview

**Enterprise Agent Platform** is a fully open-source, Kubernetes-ready agent orchestration platform for hosting, managing, and observing AI agents built with LangGraph, LangChain, and optionally Google ADK.

### Architecture

The platform follows an opinionated modular monorepo architecture with clear separation:

- **Control Plane**: Backstage-based developer portal with agent/workflow/MCP registries and monitoring dashboards
- **Data Plane**: Stateless agent services, orchestration engines, and observability infrastructure
- **Shared Services**: PostgreSQL, Redis, MinIO, Kafka, Temporal

All components are containerized and designed for both local Docker Compose development and production Kubernetes deployment without architectural changes.

### Core Principles

- Python 3.11+ with `uv` package manager
- Twelve-Factor App compliance
- API-first with FastAPI and Pydantic
- Event-driven architecture (Kafka for durable events only)
- Provider-agnostic LLM access via LiteLLM exclusively (no direct provider calls)
- MCP-compliant tool invocation
- Temporal for workflow durability
- OpenTelemetry observability throughout
- Type hints mandatory
- Async-first design

---

## Development Setup

### Prerequisites

- Python 3.11+
- OrbStack or Docker Desktop
- `uv` package manager
- Pre-commit hooks

### Quick Start

1. Clone and initialize:
   ```bash
   # Bootstrap Python environment
   uv sync
   
   # Install pre-commit hooks
   pre-commit install
   ```

2. Start local environment with Docker Compose:
   ```bash
   # Core services only (fits in 8 GB Mac)
   docker compose --profile core up -d
   
   # Add platform services
   docker compose --profile platform up -d
   
   # Add observability (Prometheus, Grafana, Jaeger, Langfuse)
   docker compose --profile observability up -d
   ```

3. Services are available at:
   - API: `http://localhost:8000`
   - Backstage: `http://localhost:3000`
   - Grafana: `http://localhost:3001`
   - Jaeger: `http://localhost:16686`
   - Prometheus: `http://localhost:9090`
   - Langfuse: `http://localhost:3002`

### Environment Configuration

All configuration must use environment variables (Twelve-Factor). Create a `.env` file for local development:

```
LITELLM_SERVICE_URL=http://litellm-service:8001
POSTGRES_PASSWORD=dev-password
REDIS_PASSWORD=dev-password
MINIO_ROOT_PASSWORD=dev-password
JAEGER_SAMPLER_PARAM=1.0
LOG_LEVEL=DEBUG
```

**Never commit secrets. Use `CLAUDE.secrets` for sensitive defaults.**

---

## Project Structure

This tree reflects the actual current repository layout, not an aspirational
scaffold — every directory listed here exists and is wired into
`docker-compose.yml` (or explicitly marked WIP/reference-only below).

```
Agent_Platform/
├── docker-compose.yml           # Local development (lives at repo root, not infrastructure/)
├── services/                    # Microservices
│   ├── control-plane/          # Discovery/registration + edge-facing gateways
│   │   ├── backstage/          # Backstage instance config
│   │   ├── agent-registry/     # Agent discovery, registration, health
│   │   ├── mcp-registry/       # MCP server/tool discovery, registration
│   │   ├── mcp-gateway/        # Lightweight MCP routing gateway (Docker Compose / local dev)
│   │   └── litellm-service/    # LiteLLM proxy (provider-agnostic LLM access)
│   ├── data-plane/             # Agent execution & routing
│   │   ├── agent-runtime/      # Agent hosting service
│   │   └── workflow-engine/    # Temporal integration
│   ├── platform/               # Platform-level services (memory, artifacts, generic API)
│   │   ├── api/                 # Generic health/status/metrics API skeleton
│   │   ├── memory-service/      # Long/short-term memory, semantic search, sessions
│   │   └── artifact-service/    # Upload/download, signed URLs, artifact metadata (MinIO-backed)
│   ├── sample-agents/           # Reference implementations
│   │   ├── research-agent/       # LangGraph example
│   │   └── google-adk-agent/     # Google ADK example
│   └── sample-mcp-servers/      # Reference MCP servers
│       └── echo-tools/           # Minimal example MCP server
├── infrastructure/              # Infrastructure as Code
│   ├── kubernetes/               # Kubernetes manifests (WIP — see infrastructure/kubernetes/README.md)
│   ├── helm/                     # Helm charts (WIP root chart; mcp-gateway-kuadrant/ and kong/ are complete)
│   ├── terraform/                # Optional IaC
│   ├── postgres/                 # DB init scripts (pgvector, per-service databases)
│   ├── temporal/                 # Temporal dynamicconfig
│   ├── observability/            # Prometheus/Grafana provisioning
│   └── docker/                   # Kong OSS declarative config (infrastructure/docker/kong.yml)
├── sdk/
│   ├── platform-sdk/            # Shared clients (Postgres, Redis, Kafka, MinIO, LiteLLM), middleware, config, logging
│   └── agent-sdk/                # Helpers, base classes, decorators for agent builders
├── docs/                        # Architecture & structure reference docs
├── tests/                       # Cross-service integration tests
├── .github/workflows/           # CI/CD pipeline definitions
├── pyproject.toml               # Root project config
└── CLAUDE.md                    # This file
```

### Category definitions

- **control-plane/**: Discovery, registration, metadata, and edge-facing gateways — things that answer "what agents/tools exist and are they healthy" plus the ingress points (Kong, LiteLLM proxy, MCP Gateway) that route traffic to them. Not things that execute agent logic.
- **data-plane/**: Where agent execution actually happens (agent-runtime, workflow durability).
- **platform/**: Cross-cutting platform capabilities agents/services depend on (memory, artifacts) that aren't discovery or routing.

### Kong: the platform's sole API Gateway

Kong OSS is the **only** API Gateway, for both external/inbound traffic and
internal service-to-service calls — there is no separate custom FastAPI
gateway. Every platform service that calls another platform service does so
through a Kong route (e.g. `http://kong:8000/litellm`), not by hitting the
target service's own Docker Compose hostname directly. This applies equally
in local development and production:

- **Docker Compose** — `kong` service, DB-less/declarative mode, config in
  `infrastructure/docker/kong.yml`. Present from the `platform` profile
  upward (not `core`), since services that route through it run under
  `platform`/`observability` too.
- **Kubernetes** — `infrastructure/helm/kong/`, wrapping the upstream Kong
  OSS chart in the same DB-less mode. No Kong-managed database in either
  environment.

When adding a new backend service, add its route to **both**
`infrastructure/docker/kong.yml` and `infrastructure/helm/kong/values.yaml`
in the same change — they must stay in sync.

### MCP Gateway: two implementations, chosen by deployment target

There are two separate MCP Gateway implementations, not a single service with a runtime flag:

- **`services/control-plane/mcp-gateway/`** — a lightweight FastAPI service used for local development via Docker Compose. No Kubernetes/Envoy/Istio dependency. Reached through Kong, same as every other backend.
- **[Kuadrant MCP Gateway](https://github.com/Kuadrant/mcp-gateway)** — the production implementation, deployed via Helm (`infrastructure/helm/mcp-gateway-kuadrant/`). Envoy-based, requires a Kubernetes cluster with Gateway API and Istio; not runnable in Docker Compose.

`MCP_GATEWAY_MODE` in `.env` (`lite` or `kuadrant`) documents which one a given
environment uses — it is **not** read by any application at runtime. Docker
Compose always uses the lite gateway; Helm/production deployments always use
Kuadrant. You choose the gateway by choosing your deployment path (`docker
compose up` vs `helm install`), not by branching in code.

### Key Architectural Decisions

1. **Modular Monorepo**: All services in one repo with shared SDK, consistent tooling, but independent deployment
2. **LangGraph + Temporal Split**: LangGraph handles agent reasoning/loops; Temporal handles workflow durability and compensation
3. **LiteLLM Gateway**: Single point of LLM access ensures cost tracking, fallback, routing, and provider independence
4. **MCP Gateway**: Centralizes tool schema discovery and invocation; prevents agents from directly calling MCP servers. Two implementations depending on deployment target — see above.
5. **Kafka for Durability Only**: Asynchronous events that must survive outages; JSON-RPC for request/response
6. **Backstage as Control Plane**: Single pane of glass for agent discovery, workflow monitoring, MCP tool browsing, and observability dashboards
7. **Repository Pattern**: Data access abstraction; enables swapping persistence layers without service changes
8. **Kong as the sole API Gateway**: All traffic, external and internal, routes through Kong — no direct service-to-service Compose hostname calls, no separate custom gateway to keep in sync with it

---

## Development Workflow

### Adding a New Agent

1. Create service in `services/sample-agents/{agent-name}/`
2. Implement LangGraph state machine with type hints
3. Add required endpoints:
   ```python
   @router.post("/invoke")  # Invoke agent
   @router.get("/health")   # Health check
   @router.get("/metrics")  # Prometheus metrics
   @router.get("/card")     # Agent Card metadata
   ```
4. Configure OpenTelemetry tracing and structured logging
5. Expose via MCP Gateway; register in Agent Registry
6. Add Dockerfile and docker-compose entry
7. Create Helm chart in `infrastructure/helm/agents/{agent-name}/`

### Adding a New MCP Server

1. Create in `services/sample-mcp-servers/{server-name}/`
2. Implement MCP server using mcp library
3. Document tool schemas in OpenAPI format
4. Register in MCP Registry with authentication metadata
5. MCP Gateway auto-discovers and routes invocations

### Adding a New Temporal Workflow

1. Create in `services/data-plane/workflow-engine/workflows/`
2. Define workflow activities and compensation logic
3. Wire into agent orchestration service
4. Add workflow monitoring dashboard in Backstage
5. Document in Workflow Registry

### Testing

```bash
# Run all tests
pytest

# Run specific service tests
pytest services/data-plane/agent-runtime/tests/

# Run with coverage
pytest --cov=services

# Watch mode (requires pytest-watch)
ptw

# Type checking
mypy services/

# Linting
ruff check services/
ruff format services/

# Pre-commit (runs automatically on commit)
pre-commit run --all-files
```

---

## Code Standards

### Python

- **Language**: Python 3.11+
- **Package Manager**: `uv` (declarative in pyproject.toml)
- **Type Hints**: Mandatory on all functions and class attributes
- **Linting**: Ruff (format + check)
- **Type Checking**: mypy with strict mode
- **Testing**: pytest
- **Formatting**: Ruff format (replaces Black)
- **Pre-commit**: All of above enforced before commit

### Async-First Design

All I/O operations must be async:

```python
# ✓ Good
async def get_agent(agent_id: str) -> Agent:
    return await db.agents.get(agent_id)

# ✗ Avoid
def get_agent(agent_id: str) -> Agent:
    return db.agents.get(agent_id)  # Blocks event loop
```

### Dependency Injection

Use function parameters, not globals:

```python
# ✓ Good
async def create_agent(
    repo: AgentRepository = Depends(),
    logger: Logger = Depends(),
) -> Agent:
    pass

# ✗ Avoid
logger = get_logger()  # Global state
def create_agent() -> Agent:
    pass
```

### Repository Pattern

Decouple data access from business logic:

```python
class AgentRepository(ABC):
    @abstractmethod
    async def get_by_id(self, id: str) -> Agent: ...
    @abstractmethod
    async def save(self, agent: Agent) -> None: ...

class AgentService:
    def __init__(self, repo: AgentRepository):
        self.repo = repo
    
    async def register(self, agent: Agent) -> None:
        # Business logic here
        await self.repo.save(agent)
```

### API Design

- Use Pydantic models for request/response validation
- Expose OpenAPI documentation at `/openapi.json`
- Return problem details (RFC 7807) on error
- Include request ID in responses for tracing

```python
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel

app = FastAPI()

class AgentRequest(BaseModel):
    name: str
    model: str

@app.post("/agents", response_model=AgentResponse)
async def create_agent(
    body: AgentRequest,
    x_request_id: str = Header(...),
) -> AgentResponse:
    try:
        # Implementation
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
```

### LangGraph Agents

All agents must:

1. Define a typed State class
2. Export a StateGraph or CompiledGraph
3. Expose agent card via `/card` endpoint
4. Include health checks
5. Emit OpenTelemetry spans for each step
6. Use LiteLLM for all LLM calls (never direct provider imports)

```python
from langgraph.graph import StateGraph
from litellm import acompletion
from opentelemetry import trace

class AgentState(TypedDict):
    messages: list[dict]
    context: str

async def process(state: AgentState) -> AgentState:
    tracer = trace.get_tracer(__name__)
    with tracer.start_as_current_span("llm_call"):
        response = await acompletion(
            model="gpt-4",
            messages=state["messages"],
        )
    state["messages"].append({"role": "assistant", "content": response})
    return state

graph = StateGraph(AgentState)
graph.add_node("process", process)
graph.set_entry_point("process")
graph = graph.compile()
```

### Logging and Tracing

Use structlog with OpenTelemetry integration:

```python
import structlog
from opentelemetry import trace

logger = structlog.get_logger()
tracer = trace.get_tracer(__name__)

async def invoke_agent(agent_id: str) -> Result:
    with tracer.start_as_current_span("invoke_agent") as span:
        span.set_attribute("agent.id", agent_id)
        logger.info("invoking_agent", agent_id=agent_id)
        # Implementation
        logger.info("agent_invoked", duration_ms=elapsed)
```

---

## Communication Patterns

### Synchronous (HTTP/JSON-RPC)

- Agent-to-agent calls
- Frontend-to-backend
- External integrations
- Request-response with strict timeouts

```python
# HTTP/REST
@router.post("/agents/{agent_id}/invoke")
async def invoke(agent_id: str, body: InvokeRequest) -> InvokeResponse:
    pass

# JSON-RPC (for complex multi-call flows)
@router.post("/rpc")
async def handle_rpc(request: RPCRequest) -> RPCResponse:
    pass
```

### Asynchronous (Kafka)

Use only for durable events that must survive outages:

- Agent lifecycle events (created, deleted, updated)
- Workflow state changes
- Audit events
- Long-running task completion

```python
# Publish event (platform_sdk.KafkaClient, backed by aiokafka)
from platform_sdk import KafkaClient, AgentLifecycleEvent, AgentStatus

await kafka.publish(
    "agent.events",
    AgentLifecycleEvent(
        agent_id=agent.id,
        agent_name=agent.name,
        status=AgentStatus.CREATED,
        owner_id=agent.owner_id,
    ),
    source="agent-registry",
)

# Consume events with automatic retries and dead-letter routing
async def handle_agent_created(payload: dict, envelope) -> None:
    event = AgentLifecycleEvent.model_validate(payload)
    # ... handle event; raising here triggers a retry, then DLQ on exhaustion

consumer = kafka.consume(
    topics=["agent.events"],
    group_id="my-service-consumer",
    handler=handle_agent_created,
)
await consumer.start()
```

### Tool Invocation (via MCP Gateway)

Agents never invoke MCP servers directly. Instead:

```python
# Agent makes HTTP request to MCP Gateway
async def use_tool(tool_id: str, args: dict) -> Any:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://mcp-gateway:8080/tools/invoke",
            json={"tool_id": tool_id, "args": args},
        )
    return response.json()
```

---

## LiteLLM Integration

**Critical**: No service may import LLM provider SDKs (openai, anthropic, google.generativeai, etc.). All LLM calls go through LiteLLM.

```python
# ✓ Correct
from litellm import acompletion
response = await acompletion(model="gpt-4", messages=[...])

# ✗ Wrong - Never do this
from openai import AsyncOpenAI
client = AsyncOpenAI()
response = await client.chat.completions.create(...)
```

LiteLLM configuration via environment (see litellm-service for the full set of
provider-specific variables — OPENAI_API_KEY, AZURE_API_KEY, ANTHROPIC_API_KEY,
OLLAMA_BASE_URL, VLLM_BASE_URL, etc.):

```
LITELLM_SERVICE_URL=http://litellm-service:8001
DEFAULT_LLM_PROVIDER=openai
LITELLM_CACHE_ENABLED=true
```

---

## Observability

### Metrics

Every service must expose Prometheus metrics on `/metrics`:

```python
from prometheus_client import Counter, Histogram
import time

request_count = Counter("requests_total", "Total requests", ["method", "endpoint"])
request_duration = Histogram("request_duration_seconds", "Request duration")

@app.post("/agents")
async def create_agent(body: AgentRequest):
    with request_duration.time():
        request_count.labels(method="POST", endpoint="/agents").inc()
        # Implementation
```

### Traces

Emit OpenTelemetry spans from every service:

```python
from opentelemetry import trace
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor

jaeger_exporter = JaegerExporter(agent_host_name="jaeger", agent_port=6831)
trace.set_tracer_provider(TracerProvider())
trace.get_tracer_provider().add_span_processor(SimpleSpanProcessor(jaeger_exporter))

tracer = trace.get_tracer(__name__)

@app.post("/agents/{agent_id}/invoke")
async def invoke(agent_id: str):
    with tracer.start_as_current_span("invoke_agent"):
        # Implementation
```

### Structured Logging

Use structlog for machine-readable logs:

```python
import structlog

structlog.configure(
    processors=[
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
)

logger = structlog.get_logger()
logger.info("agent_created", agent_id=agent.id, owner=agent.owner)
```

### Health Checks

Every service must implement liveness and readiness probes:

```python
@router.get("/health/live")
async def liveness() -> dict:
    return {"status": "ok"}

@router.get("/health/ready")
async def readiness() -> dict:
    try:
        await db.execute("SELECT 1")
        return {"status": "ready"}
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))
```

---

## Docker and Kubernetes

### Docker Build

All services follow this pattern:

```dockerfile
FROM python:3.12-slim

WORKDIR /app

# Install dependencies with uv
COPY uv.lock pyproject.toml ./
RUN pip install uv && uv sync --frozen

# Copy application
COPY src/ ./src/

EXPOSE 8000
CMD ["python", "-m", "uvicorn", "src.main:app", "--host", "0.0.0.0"]
```

Use `.dockerignore` to exclude venv, __pycache__, .git, etc.

### Docker Compose

Local development uses Docker Compose with profiles:

```bash
# Core: API, PostgreSQL, Redis
docker compose --profile core up

# Platform: Add Auth, Secrets, Observability collectors
docker compose --profile platform up

# Observability: Add Prometheus, Grafana, Jaeger, Langfuse
docker compose --profile observability up

# Gateways: Add MCP Gateway, LiteLLM Proxy
docker compose --profile gateways up
```

The default (no profile) runs only core and fits in 8 GB.

### Kubernetes Deployment

All services have Helm charts in `infrastructure/helm/`. Deploy with:

```bash
helm repo add agent-platform https://charts.example.com
helm install agent-platform agent-platform/agent-platform \
  --namespace production \
  --values values-production.yaml
```

Kubernetes manifests use:
- Deployments for stateless services
- StatefulSets for Temporal, PostgreSQL
- ConfigMaps for non-secret config
- Secrets for sensitive data (via external operator like Sealed Secrets)
- ServiceMonitor for Prometheus scraping
- PodMonitor for direct pod metrics

### Environment Parity

The application architecture is identical across Docker Compose, lightweight Kubernetes (kind), and production Kubernetes. Only configuration changes (resource limits, replicas, ingress).

---

## Security

### Authentication & Authorization

- JWT tokens for all API access
- RBAC enforced at service layer
- Vault integration for secret rotation

```python
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer

security = HTTPBearer()

async def get_current_user(token: str = Depends(security)) -> User:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        return User(**payload)
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401)

async def check_permission(
    user: User = Depends(get_current_user),
    required: str = "agent:write",
) -> User:
    if required not in user.permissions:
        raise HTTPException(status_code=403)
    return user
```

### Secrets Management

- Never commit secrets to git
- Use `.env` for local development (git-ignored)
- Use Vault for production secrets
- SPIFFE/SPIRE for mutual TLS in Kubernetes

### Secret Scanning

GitHub Actions automatically scan commits for exposed secrets. Pre-commit hooks catch common patterns locally.

---

## CI/CD Pipeline

GitHub Actions workflows in `.github/workflows/`:

1. **test.yml**: Run pytest, mypy, ruff on every push
2. **build.yml**: Build Docker images for services on main
3. **deploy.yml**: Deploy to Kubernetes on release tags
4. **security.yml**: SAST scanning, dependency checks, secret scanning

All workflows must pass before merging to main.

---

## Adding Dependencies

Use `uv` to add dependencies:

```bash
# Add to runtime dependencies
uv add fastapi pydantic

# Add dev dependency
uv add --dev pytest pytest-asyncio

# Sync lock file
uv sync

# Create requirements.txt if needed
uv pip compile pyproject.toml -o requirements.txt
```

All dependencies must be specified in `pyproject.toml`. The monorepo uses a single lock file (`uv.lock`) to ensure consistency across services.

---

## Common Commands

```bash
# Setup
uv sync
pre-commit install

# Development
docker compose --profile core up -d
docker compose logs -f api

# Testing
pytest                                    # All tests
pytest services/data-plane/               # Service tests
pytest -k test_agent_invoke               # Specific test
pytest --cov=services                     # With coverage

# Code quality
ruff check services/ --fix                # Lint + fix
mypy services/                            # Type check
pre-commit run --all-files                # Run all hooks

# Building images
docker build -t agent-platform-api:latest services/data-plane/agent-runtime/
docker compose build                      # Build all services

# Deployment
helm install agent-platform ./infrastructure/helm/agent-platform \
  --namespace production \
  --values infrastructure/helm/values-production.yaml

# Debugging
docker compose logs api                   # View service logs
docker compose exec api python -m pdb     # Debug shell in container
```

---

## Key Files to Understand

- **pyproject.toml**: Root project config; dependency management; tool config (ruff, mypy, pytest)
- **docker-compose.yml**: Local development environment; service definitions; volumes; environment variables
- **infrastructure/helm/**: Kubernetes deployment charts; custom values per environment
- **.github/workflows/**: CI/CD pipeline definitions
- **services/*/src/main.py**: Service entry points; FastAPI app setup
- **services/*/tests/**: Service integration tests; fixtures; test utilities

---

## Monorepo Organization

This is a modular monorepo, not a monolith. Guidelines:

1. **Each service is independently deployable**: Has own Dockerfile, Helm chart, tests, and dependencies list (in service pyproject.toml)
2. **Shared code goes in sdk/**: Common utilities, base classes, decorators; versioned as separate package
3. **Shared infrastructure config**: docker-compose.yml, kubernetes/, terraform/ at repo root
4. **Services are loosely coupled**: Communicate via HTTP, JSON-RPC, or Kafka; no direct imports between services
5. **Single CI/CD pipeline**: Orchestrates tests, builds, and deploys for all services

---

## Notes for Future Development

- **Agent Card**: Standardized metadata format for agent capabilities, inputs, outputs, required tools
- **Health Endpoints**: Services use /health/live (liveness) and /health/ready (readiness) for Kubernetes probes
- **Provider Independence**: Any code importing `openai`, `anthropic`, `google.generativeai`, etc. is a bug—use LiteLLM only
- **Temporal Workflows**: For multi-step, durable business processes; LangGraph for agent reasoning within a workflow activity
- **MCP Gateway**: Central routing layer; prevents agents from discovering/invoking MCP servers directly
- **Backstage Registry**: Single source of truth for agent/workflow/MCP metadata; enables discovery and monitoring
