# Agent Platform — System Architecture

Comprehensive documentation of the system design, components, interactions,
and deployment patterns for the Agent Platform.

**Last Updated:** July 9, 2026
**Status:** Core platform, control-plane gateways, and observability stack
implemented and running end-to-end in Docker Compose. Kubernetes/Helm is
partial — see [Deployment Targets](#deployment-targets).

A rendered, diagram-based version of this document lives at
[`ARCHITECTURE.html`](./ARCHITECTURE.html) — open it in a browser for the
visual system map and component cards. This file is the canonical text
reference; keep both in sync when the architecture changes.

---

## Table of Contents

1. [System Overview](#system-overview)
2. [Control Plane](#control-plane)
3. [Data Plane](#data-plane)
4. [Platform Layer](#platform-layer)
5. [Reference Agents & Tools](#reference-agents--tools)
6. [Shared Infrastructure](#shared-infrastructure)
7. [Observability Stack](#observability-stack)
8. [Request Flow](#request-flow)
9. [MCP Tool Model: Registry vs. Gateway](#mcp-tool-model-registry-vs-gateway)
10. [Deployment Targets](#deployment-targets)
11. [Security Model](#security-model)
12. [Best Practices Enforced](#best-practices-enforced)
13. [Architecture Highlights](#architecture-highlights)
14. [Tech Stack Index](#tech-stack-index)

---

## System Overview

Agent Platform runs LangGraph, LangChain, and Google ADK agents behind a
common control plane — discovery, routing, workflow durability, and
observability are shared services, not something each agent reimplements.
Every component runs identically in Docker Compose for local development
and Kubernetes for production.

Services are grouped into four layers by what they do, not by when they
were added:

- **Control plane** — discovery, registration, and edge-facing gateways
- **Data plane** — agent execution and durable workflow orchestration
- **Platform layer** — cross-cutting capabilities (memory, artifacts)
- **Shared infrastructure** — the stateful floor all three layers depend on

All traffic — external callers and internal service-to-service calls alike
— routes through Kong, the platform's sole API Gateway. No service calls
another service's Compose hostname/Kubernetes Service DNS name directly.

```
                          ┌─────────────────────────┐
                          │   Client / Agent Caller   │
                          └────────────┬─────────────┘
                                       │
                          ┌────────────▼─────────────┐
                          │   Kong OSS  (sole gateway) │
                          │         :8000              │
                          └────────────┬─────────────┘
                                       │  every route below,
                                       │  external AND internal traffic
        ┌──────────────────────────────┼──────────────────────────────┐
        │                              │                              │
┌───────▼──────────────────────────────▼──────────────────────────────▼───┐
│ CONTROL PLANE — discovery + ingress                                      │
│                                                                          │
│  Agent Registry   MCP Registry   MCP Gateway   LiteLLM Service           │
│  :8003            :8004          :8002         :8001                    │
│                                                                          │
│  Backstage                                                              │
│  :3000                                                                  │
└──────────────────────────────────────────────────────────────────────────┘
                                       │
┌──────────────────────────────────────────────────────────────────────────┐
│ DATA PLANE — execution                                                   │
│                                                                          │
│  Agent Runtime      Workflow Engine       Sample Agents                  │
│  :8005              :8006 (Temporal)      LangGraph :8011 · ADK :8010    │
└──────────────────────────────────────────────────────────────────────────┘
                                       │
┌──────────────────────────────────────────────────────────────────────────┐
│ PLATFORM — cross-cutting capabilities                                    │
│                                                                          │
│  Platform API       Memory Service        Artifact Service               │
│  :7000              :8007                 :8008                         │
└──────────────────────────────────────────────────────────────────────────┘
                                       │
┌──────────────────────────────────────────────────────────────────────────┐
│ SHARED INFRASTRUCTURE                                                    │
│                                                                          │
│  PostgreSQL   Redis   MinIO   Kafka   Temporal   Vault   Observability   │
│  + pgvector   :6379   :9000   :9092   :7233      :8200   OTel/Jaeger/    │
│  :5432                                                    Prom/Grafana   │
└──────────────────────────────────────────────────────────────────────────┘
```

### Core Design Principles

1. **Async-first** — every I/O path is non-blocking
2. **Type safety** — type hints mandatory, mypy in strict mode
3. **Observability by default** — traces, metrics, and structured logs on
   every service, not opt-in
4. **Modularity** — clear service boundaries, API-based communication only
5. **Provider-agnostic** — LiteLLM is the only sanctioned path to any LLM
6. **Twelve-Factor App** — configuration lives in the environment
7. **Production-ready** — health checks, graceful shutdown, structured
   error handling on every service

---

## Control Plane

Everything that answers *"what exists, is it healthy, and how do I reach
it"* — plus Kong, the sole edge-facing gateway that routes both external
and internal traffic in. Grouped together because they're both about
ingress and discovery, not agent execution. All services live under
`services/control-plane/`.

| Service | Port | Purpose | Stack |
|---|---|---|---|
| **Kong OSS** | `:8000` | The platform's sole API Gateway. Every route, external and internal, goes through it — there is no separate custom gateway. DB-less/declarative, no Kong-managed database. | Kong 3.7, declarative config |
| **Agent Registry** | `:8003` | Registration, versioning, health tracking, and search for every agent in the platform. Owns the catalog; never executes agents. | FastAPI, SQLAlchemy, PostgreSQL |
| **MCP Registry** | `:8004` | Registration and search for MCP servers and their tools. The catalog counterpart to the MCP Gateway's runtime path. | FastAPI, SQLAlchemy, PostgreSQL |
| **MCP Gateway** | `:8002` | Runtime tool-invocation path. Discovers tool schemas live from registered MCP servers, exposes a namespaced catalog, routes calls — agents never talk to MCP servers directly. Local/Docker Compose only; see below. | FastAPI, `mcp` SDK |
| **LiteLLM Service** | `:8001` | The platform's only sanctioned path to LLM providers. Routing, automatic fallback, retries, cost tracking. No service imports a provider SDK directly. | LiteLLM, FastAPI |
| **Backstage** | `:3000` | Developer portal — single pane of glass with custom plugins for the Agent Registry, MCP Registry, Temporal, Langfuse, and LiteLLM, plus TechDocs. | Backstage, TypeScript, Postgres-backed |

### Kong is the sole API Gateway — except Backstage

There is no separate custom FastAPI gateway. Every service that calls
another platform service — external callers included — goes through a
Kong route (e.g. `http://kong:8000/litellm`), not the target's own Compose
hostname or Kubernetes Service DNS name directly. Kong runs DB-less in
both Docker Compose (`infrastructure/docker/kong.yml`) and the production
Helm chart (`infrastructure/helm/kong/`) — no Kong-managed database to
operate in either environment. When adding a new backend service, add its
route to both Kong config files in the same change.

**Backstage is the one exception.** As a developer portal meant to be
reached directly by external users, it keeps its own dedicated host port
(3000) as the primary access path, and its backend's own outbound calls
(to agent-registry, mcp-registry, litellm-service, temporal-ui, langfuse)
go direct by Compose hostname rather than through Kong. Kong still carries
an optional `/portal` route to Backstage, but it isn't the canonical path.

### Two MCP Gateway implementations

There are two separate MCP Gateway implementations, selected by deployment
target rather than a runtime flag:

- **`services/control-plane/mcp-gateway/`** — the lightweight FastAPI
  service above. Runs in Docker Compose, no Kubernetes/Envoy/Istio
  dependency.
- **Kuadrant MCP Gateway** — the production implementation, deployed via
  Helm (`infrastructure/helm/mcp-gateway-kuadrant/`). Envoy-based,
  requires a Kubernetes cluster with Gateway API and Istio; not runnable
  in Docker Compose.

`.env`'s `MCP_GATEWAY_MODE` (`lite` | `kuadrant`) documents which one a
given environment targets — no application code reads it. Docker Compose
always deploys the lite gateway; Helm/production always deploys Kuadrant.

---

## Data Plane

Where agent execution and durable workflow orchestration actually happen.
Deliberately small — everything else is a supporting service this layer
calls into. Services live under `services/data-plane/`.

| Service | Port | Purpose | Stack |
|---|---|---|---|
| **Agent Runtime** | `:8005` | Hosts and executes agent processes. Standalone service — no shared-SDK dependency, so it can evolve its execution model independently. | FastAPI |
| **Workflow Engine** | `:8006` | Temporal client and worker integration. Owns multi-step, durable business processes — retries, timers, compensation logic — distinct from an agent's own reasoning loop. | Temporal SDK, FastAPI |

### The LangGraph / Temporal split

LangGraph owns agent *reasoning* — the in-memory loop of thought, tool
call, observation. Temporal owns *durability* — a process that must
survive a pod restart, retry a failed step, or run compensation logic.
They are never asked to do each other's job.

---

## Platform Layer

Cross-cutting capabilities that agents and services depend on but that
aren't discovery, routing, or execution in themselves. Services live under
`services/platform/`.

| Service | Port | Purpose | Stack |
|---|---|---|---|
| **Platform API** | `:7000` | Generic health/status/metrics skeleton — a starting point for platform-level endpoints that don't yet warrant their own service. | FastAPI |
| **Memory Service** | `:8007` | Long-term memory via pgvector semantic search, short-term memory in Redis, and session memory — three memory horizons, one API. | FastAPI, pgvector, Redis |
| **Artifact Service** | `:8008` | Upload/download with presigned URLs; Postgres catalog for metadata, MinIO for object storage. Any file an agent produces or consumes goes through here. | FastAPI, MinIO, PostgreSQL |

---

## Reference Agents & Tools

Working examples, not stubs — the pattern every new agent or MCP server is
expected to follow. Live under `services/sample-agents/` and
`services/sample-mcp-servers/`.

| Service | Port | Purpose | Stack |
|---|---|---|---|
| **research-agent** | `:8011` | LangGraph reference implementation: typed state machine, LiteLLM-only model calls, Agent Card at `/card`, OpenTelemetry spans per node. | LangGraph, LangChain |
| **google-adk-agent** | `:8010` | Google ADK reference — demonstrates the platform's provider-agnostic agent framework story: LangGraph is the default, ADK is fully supported. | Google ADK |
| **echo-tools** | MCP server | Minimal MCP server exposing three tools. No database, no LLM calls — exists purely so gateway/registry integration has something real to point at. | `mcp` SDK |

---

## Shared Infrastructure

The stateful floor every layer above is built on. Started via Docker
Compose profiles — `core` for the minimum viable set, up through
`gateways` for the full stack.

| Component | Technology | Role |
|---|---|---|
| Operational database | PostgreSQL 16 | Metadata, audit trails, per-service databases provisioned by a single init script |
| Vector store | pgvector | Long-term semantic memory, colocated with operational data rather than a separate vector DB |
| Cache | Redis 7 | Session cache, rate-limit counters, short-term memory |
| Object storage | MinIO | S3-compatible artifact storage, portable across cloud and on-prem |
| Event streaming | Kafka (KRaft) | Durable async events only — agent lifecycle, workflow state, audit — never request/response |
| Workflow durability | Temporal | Retries, timers, compensation logic for multi-step business processes |
| Secrets | HashiCorp Vault | Dev-mode locally; production secret rotation and dynamic credentials |

---

## Observability Stack

Every service emits traces, metrics, and structured logs by default —
instrumentation is not opt-in per service.

| Component | Port | Role |
|---|---|---|
| **Prometheus** | `:9090` | Scrapes `/metrics` from every service on a fixed interval |
| **Grafana** | `:3001` | Dashboards over Prometheus data; provisioned datasources for Jaeger too |
| **Jaeger** | `:16686` | Distributed trace visualization. Every service is instrumented with OpenTelemetry auto-instrumentation for FastAPI and httpx |
| **Langfuse** | `:3002` | LLM-specific observability — prompt traces, token costs, evaluations. Opt-in via `LANGFUSE_ENABLED` |

**One choke point, full coverage:** rather than instrumenting Langfuse
per-agent, it's wired into the single LLM gateway (LiteLLM Service) every
agent already routes through, via `success_callback`/`failure_callback`.
New agents get LLM tracing for free without touching agent code.

---

## Request Flow

The path a request takes from an external caller through to a tool
result, and why each hop exists.

1. **Caller → Kong `:8000`** — request lands at the platform's sole
   entry point, external or internal. Kong routes by path prefix (e.g.
   `/agent-runtime`, `/litellm`) to the matching backend.
2. **Kong → Agent Runtime** — path-prefix routing forwards to the
   agent's hosting process. Kong never knows what the agent does
   internally — just where to send the bytes.
3. **Agent reasons, needs a tool → Kong → MCP Gateway `:8002`** — the
   agent never calls an MCP server directly, and never calls MCP Gateway
   by its own hostname either — the request goes through Kong
   (`http://kong:8000/mcp-gateway`). MCP Gateway's namespaced catalog
   resolves a `{server_id}.{tool_name}` to the owning server.
4. **MCP Gateway → MCP server** — a fresh streamable-HTTP session opens
   to the backing server, authenticates with that server's own
   credentials, invokes the tool, and translates any failure into one of
   the gateway's typed error codes.
5. **Agent needs a model call → Kong → LiteLLM Service `:8001`** — the
   only path to any LLM provider, reached via Kong
   (`http://kong:8000/litellm`), never `litellm-service`'s own hostname.
   LiteLLM applies fallback/retry policy, records cost, and forwards the
   trace to Langfuse — all invisible to the agent's own code.

---

## MCP Tool Model: Registry vs. Gateway

Two services that sound similar and are commonly confused — they operate
on different timescales and own different responsibilities.

- **MCP Registry `:8004`** — the **catalog**. What servers and tools
  exist, who owns them, which versions are published. Answered at design
  time, when a developer is looking for a tool to wire into a new agent.
- **MCP Gateway `:8002`** — the **runtime path**. Live discovery from the
  servers themselves, authentication, invocation, retries. Answered at
  request time, on every single tool call.

```python
# Agent never does this:
import httpx
await httpx.post("http://echo-tools-mcp-server:8000/mcp", ...)

# Agent always does this instead — MCP Gateway resolves the server:
await httpx.post(
    "http://mcp-gateway:8000/tools/invoke",
    json={"tool_id": "echo-tools.echo", "args": {...}},
)
```

---

## Deployment Targets

The same containers run in both environments — configuration changes,
architecture does not.

| Environment | Orchestrator | Notes |
|---|---|---|
| Local development | Docker Compose | Profiles: `core` → `platform` → `observability` → `gateways`, each additive |
| Production | Kubernetes | Helm charts per component; MCP Gateway swaps to Kuadrant, Kong stays the sole API Gateway in both environments |
| Container runtime | OrbStack / Docker Desktop | OrbStack recommended for lower memory footprint on Mac |
| GitOps | Argo CD (planned) | Declarative deployment from the same Helm charts — not yet implemented |

**Two complete Helm charts exist today:**
`infrastructure/helm/mcp-gateway-kuadrant/` wraps the upstream Kuadrant
chart; `infrastructure/helm/kong/` wraps Kong OSS in the same DB-less mode
used locally. The root chart (`infrastructure/helm/Chart.yaml`) currently
only wires up Bitnami subcharts (Postgres/Redis/MinIO) — per-service
templates for the platform's own services are the next milestone.
`infrastructure/kubernetes/` is a README describing an intended
`base/`/`overlays/`/`namespaces/` kustomize layout; none of those
directories exist yet. Don't assume either reflects a working full-stack
Kubernetes deployment beyond what's listed above as complete.

---

## Security Model

**Authentication & authorization** — JWT on every API surface; RBAC
enforced at the service layer, not the gateway alone, so a compromised
gateway can't grant itself broader access. Vault handles secret rotation.

**Secrets management** — nothing committed to git; `.env` for local dev
only (git-ignored). Production uses Vault-issued dynamic credentials;
SPIFFE/SPIRE is planned for mutual TLS between meshed services in
Kubernetes.

**Secret scanning** — GitHub Actions scan every commit for exposed
secrets; pre-commit hooks catch common patterns locally before they're
ever pushed.

---

## Best Practices Enforced

Conventions applied uniformly across every service, not left to
individual discretion.

- **Async-first** — no service performs a synchronous database call or
  HTTP request inside a request handler. `async def` is the default.
- **Type safety** — Pydantic models validate every request/response
  boundary; mypy runs in strict mode. Nothing crosses a service boundary
  as an untyped dict.
- **Dependency injection over globals** — loggers, repositories, and
  clients are passed as FastAPI `Depends()` parameters, keeping every
  function's dependencies visible in its signature.
- **Repository pattern** — business logic depends on an abstract
  repository interface, not SQLAlchemy directly; swapping the storage
  backend never touches service logic.
- **Twelve-Factor config** — every setting is an env var with a typed
  `Settings` class default; no environment-specific branches inside
  application code.
- **Provider-agnostic, enforced** — `openai`, `anthropic`,
  `google.generativeai` imports anywhere outside `litellm-service` are
  treated as a bug, not a style violation.
- **Health contract** — `/health/live` and `/health/ready` on every
  service. Liveness never checks dependencies; readiness does — the
  distinction Kubernetes probes rely on to avoid killing a pod that's
  merely waiting on a slow downstream.
- **Structured logs** — JSON logs via structlog, with the request's
  correlation ID threaded end to end from gateway to backing service.

---

## Architecture Highlights

Decisions that shaped the platform's shape, made deliberately rather than
by default.

- **Modular monorepo, independent deployment** — one repository, one
  shared SDK, consistent tooling, but every service ships its own
  container and can deploy on its own schedule.
- **LangGraph reasoning ≠ Temporal durability** — the platform never
  conflates "the agent is thinking" with "this business process must
  survive a crash." Two different engines, two different jobs.
- **LiteLLM as the only LLM door** — one choke point buys cost tracking,
  fallback, and provider independence for free, and makes "which model
  is this agent actually calling" a one-place-to-look question.
- **MCP Gateway prevents direct coupling** — no agent holds a connection
  to an MCP server. Adding, removing, or moving a tool server is a
  registry change, never an agent code change.
- **Kafka reserved for durability, not chatter** — asynchronous events
  only (lifecycle changes, workflow state, audit); request/response
  traffic stays on synchronous HTTP/JSON-RPC, where latency matters.
- **Backstage as the single pane of glass** — rather than a bespoke admin
  UI, the platform extends an established developer-portal framework
  with custom plugins, so agent/tool discovery and monitoring live where
  developers already look.
- **Kong as the sole API Gateway, including internally** — every
  service-to-service call routes through Kong, not a peer's Compose
  hostname or Kubernetes Service DNS name. One gateway to configure,
  observe, and secure, instead of policy split across a custom gateway
  and an edge proxy.

---

## Tech Stack Index

| Category | Technology | Used for |
|---|---|---|
| Language / runtime | Python 3.11+ | All services; type hints mandatory |
| Package management | uv | Fast, reproducible dependency resolution across the monorepo |
| API framework | FastAPI + Pydantic | Every HTTP service, API-first design |
| Agent framework | LangGraph + LangChain | Primary agent reasoning framework |
| Agent framework (alt) | Google ADK | Alternate, fully-supported agent SDK |
| Workflow durability | Temporal | Multi-step business processes, compensation logic |
| Tool protocol | MCP (Model Context Protocol) | Standardized tool schema and invocation |
| LLM access | LiteLLM | Sole provider-agnostic path to every LLM |
| Relational store | PostgreSQL 16 + pgvector | Operational data and vector search, colocated |
| Cache | Redis 7 | Session state, short-term memory, rate limits |
| Object storage | MinIO | S3-compatible artifact storage |
| Event streaming | Kafka (KRaft) | Durable async events |
| Secrets | HashiCorp Vault | Credential storage and rotation |
| Tracing | OpenTelemetry + Jaeger | Distributed tracing, vendor-neutral instrumentation |
| Metrics | Prometheus + Grafana | Collection and dashboards |
| LLM observability | Langfuse | Prompt traces, cost, evaluation — wired at LiteLLM |
| Logging | structlog | Structured JSON logs, correlation-ID propagation |
| Developer portal | Backstage | Discovery, catalog browsing, monitoring dashboards |
| API gateway | Kong OSS | Sole gateway for all traffic, external and internal, in both environments |
| Local orchestration | Docker Compose | Profile-gated local development |
| Production orchestration | Kubernetes + Helm | Identical containers, environment-specific values |
| Testing | pytest | Unit, integration, and per-service test suites |
| Linting / formatting | Ruff | Fast, unified lint + format across the monorepo |
| Type checking | mypy (strict) | Enforced in CI on every push |
| CI/CD | GitHub Actions | Lint, type-check, test, and image build on every push |

---

## How to Update This Document

When adding, moving, or removing a service:

1. Update the relevant layer table above (service name, port, purpose,
   stack).
2. Update `docs/STRUCTURE.md` and `CLAUDE.md`'s tree in the same change —
   all three describe the same layout and drift silently if only one is
   touched.
3. Update `ARCHITECTURE.html`'s diagram and component cards to match.
4. Update the `Last Updated` date at the top of this file.

Don't add a "Future Architecture" / roadmap section here — track planned
work in issues or a project board instead. A stale roadmap embedded in
committed documentation is worse than no roadmap, since it reads as
current state to anyone who doesn't check the git history.
