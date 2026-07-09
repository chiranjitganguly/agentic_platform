# Project Structure

This is the canonical reference for the repository layout. It reflects the
actual current state of the repo — every path here exists and, unless marked
WIP, is wired into `docker-compose.yml`. See `CLAUDE.md`'s "Project Structure"
section for the same tree plus conventions for adding new services; this
document goes one level deeper into what each existing service does and its
port footprint.

---

## Top-level layout

```
Agent_Platform/
├── docker-compose.yml           # Local development (root, not infrastructure/)
├── services/
├── infrastructure/
├── sdk/
├── docs/
├── tests/
└── .github/workflows/
```

## services/

### control-plane/ — discovery, registration, metadata

| Service | Host Port | Purpose |
|---|---|---|
| `backstage/` | 3000 | Backstage developer portal instance config |
| `agent-registry/` | 8003 | Agent registration, discovery, versioning, health |
| `mcp-registry/` | 8004 | MCP server/tool registration and search |
| `mcp-gateway/` | 8002 | Lightweight MCP routing gateway — **local/Docker Compose only**; see "MCP Gateway" below |
| `litellm-service/` | 8001 | LiteLLM proxy — the platform's only sanctioned path to LLM providers |

`mcp-gateway/` and `litellm-service/` are grouped here by function (they're
edge-facing gateways/ingress), not because they do discovery/registration
like the rest of `control-plane/` — see "Category definitions" in
`CLAUDE.md`. There is no separate `api-gateway/` service — **Kong is the
platform's sole API Gateway**, for both external and internal
service-to-service traffic. See "Kong: the sole API Gateway" below.

### data-plane/ — agent execution & routing

| Service | Host Port | Purpose |
|---|---|---|
| `agent-runtime/` | 8005 | Agent hosting/execution service |
| `workflow-engine/` | 8006 | Temporal workflow integration (durability, compensation) |

### platform/ — cross-cutting platform capabilities

| Service | Host Port | Purpose |
|---|---|---|
| `api/` | 7000 | Generic health/status/metrics API skeleton |
| `memory-service/` | 8007 | Long-term memory, short-term memory (Redis), semantic search (pgvector), session memory |
| `artifact-service/` | 8008 | Upload/download, presigned URLs, artifact metadata (Postgres catalog + MinIO storage) |

### sample-agents/ and sample-mcp-servers/ — reference implementations

| Service | Host Port | Purpose |
|---|---|---|
| `sample-agents/research-agent/` | 8011 | LangGraph reference agent |
| `sample-agents/google-adk-agent/` | 8010 | Google ADK reference agent |
| `sample-mcp-servers/echo-tools/` | — | Minimal example MCP server |

Port numbers above are the actual `docker-compose.yml` host-side mappings —
confirm against that file if in doubt, since it's the single source of truth
for what's actually exposed and where.

---

## Kong: the sole API Gateway (with one exception: Backstage)

Kong OSS (`kong` in `docker-compose.yml`, `infrastructure/helm/kong/` for
Kubernetes) is the **only** API Gateway in this platform, for both
external/inbound traffic and internal service-to-service calls. There is
no separate custom FastAPI gateway. Every backend service — the
registries, `litellm-service`, `mcp-gateway`, `agent-runtime`,
`workflow-engine`, `memory-service`, and `artifact-service` — has a route
in `infrastructure/docker/kong.yml` (local) and
`infrastructure/helm/kong/values.yaml` (production), keyed by a distinct
path prefix, e.g. `http://kong:8000/litellm`.

Services that call another platform service do so through their Kong
route, not the target's own Compose hostname/Kubernetes Service DNS name
directly — e.g. `memory-service`'s `LITELLM_SERVICE_URL` is
`http://kong:8000/litellm`, not `http://litellm-service:8001`. When adding
a new service that other services need to call, add its route to both
Kong config files in the same change.

**Backstage is the one exception.** It's a developer portal meant to be
reached directly by external users, not proxied through the gateway meant
for service-to-service traffic — its own host port (3000) is the primary
and intended access path. Its backend's own outbound calls (to
agent-registry, mcp-registry, litellm-service, temporal-ui, langfuse) also
go direct by Compose hostname, not through Kong, so its proxy config
doesn't depend on Kong being up. Kong does still carry an *optional*
`/portal` route to Backstage (see `infrastructure/docker/kong.yml`) as an
alternate path, but it's not the canonical way to reach it.

Kong runs DB-less/declarative in both environments — no Kong-managed
Postgres database to operate.

---

## MCP Gateway: two implementations

The platform has **two separate MCP Gateway implementations**, selected by
deployment target rather than a runtime flag:

- **`services/control-plane/mcp-gateway/`** — FastAPI-based, runs in Docker
  Compose, no Kubernetes dependency. This is what `docker compose --profile
  gateways up` runs locally.
- **[Kuadrant MCP Gateway](https://github.com/Kuadrant/mcp-gateway)** —
  Envoy-based, deployed via `infrastructure/helm/mcp-gateway-kuadrant/`.
  Requires a Kubernetes cluster with Gateway API and Istio already installed;
  this is the production path.

`.env`'s `MCP_GATEWAY_MODE` (`lite` | `kuadrant`) documents which one a given
environment targets. No application code reads this variable — it exists so
humans and CI know which deployment path (`docker compose up` vs `helm
install`) is in play. Docker Compose never deploys Kuadrant; the Helm chart
never deploys the lite gateway.

---

## infrastructure/

| Path | Status | Contents |
|---|---|---|
| `postgres/` | Complete | `init.sql` — pgvector extension, per-service database creation |
| `temporal/` | Complete | `dynamicconfig/` for the Temporal server |
| `observability/` | Complete | Prometheus scrape config, Grafana datasources/dashboards |
| `helm/` | **WIP** | Root `Chart.yaml`/`values.yaml` declare Bitnami subchart dependencies (postgres/redis/minio) only — no per-service templates exist yet. `mcp-gateway-kuadrant/` and `kong/` are the two complete charts (wrapping the upstream Kuadrant and Kong OSS OCI/Helm charts respectively). |
| `kubernetes/` | **WIP** | Only a README describing an intended `base/`/`overlays/`/`namespaces/` kustomize layout — none of those directories exist yet. |
| `terraform/` | Optional | Not required for local or the current deployment path |
| `docker/` | Complete | `kong.yml` — Kong OSS declarative config for the Docker Compose `kong` service (DB-less mode) |

Don't assume `helm/` or `kubernetes/` reflect a working deployment path beyond
what's explicitly listed as complete above — they're partially-scaffolded,
not silently broken versions of a finished setup.

## sdk/

| Path | Purpose |
|---|---|
| `platform-sdk/` | Shared async clients (Postgres, Redis, Kafka, MinIO, LiteLLM), middleware (correlation ID, error handling), config (`Settings`), structured logging, OpenTelemetry setup. Every service depends on this via a `file://` path dependency in its `pyproject.toml`. |
| `agent-sdk/` | Helpers, base classes, and decorators specifically for building LangGraph/ADK agents (distinct from platform-sdk's service-level concerns). |

## docs/

| File | Purpose |
|---|---|
| `STRUCTURE.md` | This file — canonical repo layout reference |
| `ARCHITECTURE.md` | System design, component interactions, deployment patterns |

## tests/

Cross-service integration tests that exercise multiple services together
(as opposed to each service's own `tests/` directory, which covers that
service in isolation).

---

## Known naming/placement notes

- `services/platform/api` is a generic health/status/metrics skeleton, not
  a routing gateway — don't confuse it with Kong, the platform's actual
  API Gateway.
- Categories are assigned by function, not by "where it was easiest to add
  at the time": control-plane = discovery/metadata + edge-facing gateways,
  data-plane = agent execution, platform = cross-cutting capabilities.
  When adding a new service, place it by what it *does*, and update this
  file and `CLAUDE.md`'s tree in the same change.
