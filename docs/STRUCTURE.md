# Repository Structure

This document explains every directory and its purpose in the Agent Platform monorepo.

## Root Level

```
Agent_Platform/
├── .github/              # GitHub-specific configuration
├── .cursor/              # Cursor IDE configuration  
├── .vscode/              # VS Code configuration
├── services/             # All microservices (main application code)
├── infrastructure/       # Infrastructure as Code, deployment configs
├── sdk/                  # Shared SDKs and libraries
├── docs/                 # Documentation
├── tests/                # Root-level integration tests
├── .env.example          # Example environment variables
├── .gitignore            # Git ignore rules
├── .pre-commit-config.yaml  # Pre-commit hooks config
├── pyproject.toml        # Root Python project config
├── docker-compose.yml    # Local development compose file
├── Makefile              # Development commands
├── CLAUDE.md             # Claude Code guidance
└── README.md             # Project overview
```

---

## .github/ - GitHub Configuration

```
.github/
├── workflows/
│   ├── ci.yml            # CI/CD pipeline (test, lint, build)
│   ├── deploy.yml        # Deployment pipeline (on release)
│   └── security.yml      # Security scanning
└── CODEOWNERS            # Code ownership rules
```

**Purpose**: GitHub Actions workflows and configuration.

---

## .cursor/ & .vscode/ - IDE Configuration

```
.cursor/
└── rules/                # Cursor-specific rules
    └── platform.md       # Architecture rules for Cursor

.vscode/
├── settings.json         # VS Code workspace settings
├── launch.json           # Debug configurations
└── extensions.json       # Recommended extensions
```

**Purpose**: IDE-specific configuration for consistent development experience.

---

## services/ - All Microservices

Main application code organized by architectural layer.

### services/control-plane/ - Developer Portal & Registries

```
control-plane/
├── backstage/            # Backstage.io instance configuration
│   ├── Dockerfile
│   ├── packages/
│   │   └── backend/      # Custom backend plugins
│   └── catalog/          # Entity catalog
├── agent-registry/       # Registry service for agents
│   ├── src/
│   │   ├── main.py       # FastAPI app
│   │   ├── config.py     # Configuration
│   │   ├── models/       # Pydantic models
│   │   ├── routes/       # API endpoints
│   │   └── db/           # Database layer
│   ├── tests/
│   ├── Dockerfile
│   └── pyproject.toml
├── mcp-registry/         # Registry service for MCP tools
│   ├── src/              # Similar structure to agent-registry
│   ├── tests/
│   ├── Dockerfile
│   └── pyproject.toml
├── backend/              # Shared backend utilities
│   └── src/
└── plugins/              # Backstage plugin implementations
    ├── agent-registry-plugin/
    ├── mcp-registry-plugin/
    └── workflow-monitor-plugin/
```

**Purpose**: Control plane services for discovery, monitoring, and management.

- **backstage/**: Developer portal and single pane of glass
- **agent-registry/**: Catalog, discover, and manage agents
- **mcp-registry/**: Catalog tools and MCP servers
- **backend/**: Shared control plane utilities
- **plugins/**: Backstage plugin implementations

---

### services/data-plane/ - Agent Execution

```
data-plane/
├── agent-runtime/        # Service to run and manage agents
│   ├── src/
│   │   ├── main.py       # FastAPI app
│   │   ├── config.py
│   │   ├── routes/
│   │   │   ├── agents.py     # Agent lifecycle APIs
│   │   │   ├── health.py
│   │   │   └── metrics.py
│   │   ├── agent/        # Agent execution layer
│   │   ├── repository/   # Data access layer
│   │   └── services/     # Business logic
│   ├── tests/
│   ├── Dockerfile
│   └── pyproject.toml
├── workflow-engine/      # Temporal workflow orchestration
│   ├── src/
│   │   ├── main.py
│   │   ├── workflows/    # Temporal workflow definitions
│   │   ├── activities/   # Temporal activities
│   │   ├── routes/
│   │   └── services/
│   ├── tests/
│   ├── Dockerfile
│   └── pyproject.toml
└── tests/                # Shared data-plane tests
```

**Purpose**: Services that execute and orchestrate agents.

- **agent-runtime/**: Hosts and runs agents, manages lifecycle
- **workflow-engine/**: Temporal-based workflow orchestration
- **tests/**: Integration tests for data plane

---

### services/platform/ - Shared Platform Services

```
platform/
├── auth/                 # Authentication & Authorization
│   ├── src/
│   │   ├── jwt.py        # JWT token management
│   │   ├── rbac.py       # Role-based access control
│   │   └── middleware.py # FastAPI auth middleware
│   └── tests/
├── secrets/              # Secrets management
│   ├── src/
│   │   ├── vault.py      # Vault integration
│   │   └── manager.py    # Secret management
│   └── tests/
└── observability/        # Observability setup
    ├── src/
    │   ├── otel.py       # OpenTelemetry setup
    │   ├── logging.py    # Structured logging
    │   └── metrics.py    # Custom metrics
    └── tests/
```

**Purpose**: Cross-cutting platform concerns.

- **auth/**: JWT tokens, RBAC middleware
- **secrets/**: Vault integration for secret rotation
- **observability/**: OTel, logging, metrics setup

---

### services/gateways/ - API Gateways

```
gateways/
├── mcp-gateway/          # MCP tool routing & discovery
│   ├── src/
│   │   ├── main.py
│   │   ├── mcp/          # MCP client logic
│   │   ├── registry/     # Tool registry
│   │   ├── routes/       # MCP invocation APIs
│   │   └── services/
│   ├── tests/
│   ├── Dockerfile
│   └── pyproject.toml
└── litellm-proxy-config/ # LiteLLM proxy configuration
    ├── config.yaml       # Proxy model mappings
    └── keys.yaml         # API key management
```

**Purpose**: Central gateways for tool and LLM access.

- **mcp-gateway/**: Routes tool invocations to MCP servers
- **litellm-proxy-config/**: Configuration for LiteLLM proxy

---

### services/sample-agents/ - Reference Implementations

```
sample-agents/
├── research-agent/       # Example LangGraph agent
│   ├── src/
│   │   ├── agent.py      # LangGraph state machine
│   │   ├── tools.py      # Tool definitions
│   │   ├── models.py     # Pydantic models
│   │   ├── main.py       # FastAPI wrapper
│   │   └── card.py       # Agent Card metadata
│   ├── tests/
│   ├── Dockerfile
│   └── pyproject.toml
├── code-agent/           # Code generation agent example
│   └── [similar structure]
└── README.md             # Guide to running samples
```

**Purpose**: Example agents for developers to learn from.

---

### services/sample-mcp-servers/ - Reference MCP Implementations

```
sample-mcp-servers/
├── calculator-server/    # Simple MCP server example
│   ├── src/
│   │   ├── server.py
│   │   └── tools/
│   ├── Dockerfile
│   └── pyproject.toml
├── weather-server/       # API integration example
│   └── [similar structure]
└── README.md
```

**Purpose**: Example MCP servers for developers to learn from.

---

## infrastructure/ - Infrastructure as Code

```
infrastructure/
├── docker-compose.yml    # Local development environment
├── docker/
│   ├── .dockerignore
│   └── Dockerfile.base   # Base image for all services
├── postgres/
│   ├── init.sql          # Database initialization
│   └── migrations/       # Alembic migrations
├── kubernetes/           # Kubernetes manifests
│   ├── README.md
│   ├── base/             # Kustomize base configs
│   │   ├── agent-runtime/
│   │   ├── agent-registry/
│   │   └── ...
│   ├── overlays/         # Kustomize environment overlays
│   │   ├── development/
│   │   ├── staging/
│   │   └── production/
│   └── namespaces/       # Namespace definitions
├── helm/                 # Helm charts for deployment
│   ├── Chart.yaml
│   ├── values.yaml       # Default values
│   ├── values-dev.yaml
│   ├── values-prod.yaml
│   ├── templates/        # K8s manifest templates
│   │   ├── deployment.yaml
│   │   ├── service.yaml
│   │   ├── configmap.yaml
│   │   ├── secret.yaml
│   │   ├── hpa.yaml      # Horizontal Pod Autoscaler
│   │   ├── pdb.yaml      # Pod Disruption Budget
│   │   └── servicemonitor.yaml
│   └── charts/           # Dependency charts
├── observability/        # Observability configs
│   ├── prometheus.yml    # Prometheus scrape config
│   ├── grafana/
│   │   ├── dashboards/   # Grafana dashboard definitions
│   │   └── datasources/  # Data source configurations
│   └── jaeger.yml        # Jaeger configuration
└── terraform/            # Optional: IaC for cloud resources
    ├── main.tf
    ├── variables.tf
    └── outputs.tf
```

**Purpose**: All deployment and infrastructure configuration.

- **docker-compose.yml**: Local dev with profiles (core, platform, observability, gateways)
- **kubernetes/**: Multi-environment Kubernetes configs with Kustomize
- **helm/**: Production-ready Helm charts
- **observability/**: Prometheus, Grafana, Jaeger configs
- **terraform/**: Optional cloud infrastructure

---

## sdk/ - Shared SDKs and Libraries

```
sdk/
├── agent-sdk/            # SDK for building agents
│   ├── src/
│   │   ├── __init__.py
│   │   ├── config.py     # Pydantic Settings base
│   │   ├── logging.py    # Structured logging setup
│   │   ├── observability.py  # OTel setup
│   │   ├── health.py     # Health check utilities
│   │   ├── tracing.py    # Tracing decorators
│   │   ├── agents/       # Base agent classes
│   │   ├── models/       # Common Pydantic models
│   │   └── decorators/   # Useful decorators
│   ├── tests/
│   └── pyproject.toml
└── shared-libs/          # Shared utilities
    ├── src/
    │   ├── database.py   # SQLAlchemy utilities
    │   ├── redis.py      # Redis client utilities
    │   ├── http.py       # HTTP client utilities
    │   └── errors.py     # Common exceptions
    └── tests/
```

**Purpose**: Reusable code across services.

- **agent-sdk/**: Base classes, decorators for agents
- **shared-libs/**: Database, cache, HTTP utilities

---

## docs/ - Documentation

```
docs/
├── STRUCTURE.md          # This file
├── ARCHITECTURE.md       # System design and patterns
├── API.md                # API reference (auto-generated from OpenAPI)
├── DEPLOYMENT.md         # Production deployment guide
├── DEVELOPMENT.md        # Development workflow
├── SECURITY.md           # Security guidelines
├── MONITORING.md         # Observability guide
└── CONTRIBUTING.md       # Contribution guidelines
```

**Purpose**: User-facing documentation.

---

## tests/ - Root-Level Integration Tests

```
tests/
├── integration/          # End-to-end integration tests
│   ├── test_agent_lifecycle.py
│   ├── test_workflow_execution.py
│   └── conftest.py       # Pytest fixtures
├── fixtures/             # Shared test fixtures
│   ├── agents.py         # Agent test fixtures
│   ├── databases.py      # Database fixtures
│   └── services.py       # Service fixtures
├── conftest.py           # Root pytest config
└── README.md             # Testing guide
```

**Purpose**: Cross-service integration tests.

---

## Configuration Files

### .env.example
Template for environment variables. Copy to `.env` for local development.

### .gitignore
Excludes: venv/, __pycache__/, .env, .DS_Store, etc.

### .pre-commit-config.yaml
Hooks for: ruff, mypy, trailing-whitespace, detect-private-key, etc.

### pyproject.toml
Root Python project config:
- Dependencies (main, dev, test, observability extras)
- Tool configurations (ruff, mypy, pytest, coverage)
- Build system (hatchling)

### docker-compose.yml
Services organized by profile:
- **core**: PostgreSQL, Redis, MinIO (fits in 8GB)
- **platform**: Vault, auth services
- **observability**: Prometheus, Grafana, Jaeger, Langfuse
- **gateways**: LiteLLM proxy, MCP gateway

### Makefile
Development shortcuts for common tasks.

---

## Key Principles

1. **Modular Monorepo**: Each service is independent but shares SDK
2. **Docker Compose Profiles**: Start only what you need for 8GB Macs
3. **Kubernetes-Ready**: Identical config across environments
4. **Observability Everywhere**: OTel, metrics, structured logs in every service
5. **Type-Safe**: Type hints mandatory, mypy strict mode
6. **API-First**: FastAPI everywhere, OpenAPI docs auto-generated
7. **Async-First**: Async/await throughout
8. **Provider Agnostic**: LiteLLM gateway for all LLM calls

---

## Typical Development Flow

```
Agent_Platform/
├── Do work in services/data-plane/agent-runtime/
├── Test: pytest tests/
├── Lint: ruff check services/ --fix
├── Type: mypy services/
├── Run: docker compose up -d
├── Verify: curl http://localhost:8000/health
└── Commit: git add . && git commit
```

Everything is self-contained. No reaching outside the repo for config, no hidden state.
