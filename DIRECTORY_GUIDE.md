# Complete Directory Guide

This document provides a comprehensive explanation of every directory, file, and architectural decision in the Agent Platform.

---

## Quick Navigation

- **[Root Level](#root-level)** - Top-level configuration and entry points
- **[.github/](#github--cicd-and-workflows)** - CI/CD pipelines
- **[.vscode/](#vscode--ide-configuration)** - IDE configuration
- **[services/](#services--all-microservices)** - Application code
- **[infrastructure/](#infrastructure--deployment-configuration)** - K8s, Helm, Docker, configs
- **[sdk/](#sdk--shared-libraries)** - Reusable SDKs and utilities
- **[docs/](#docs--documentation)** - Architecture and guides
- **[tests/](#tests--integration-tests)** - Cross-service tests

---

## Root Level

### Essential Files

```
pyproject.toml
├─ Purpose: Root Python project configuration
├─ Contains:
│  ├─ Main dependencies (FastAPI, LangGraph, OpenTelemetry, etc.)
│  ├─ Optional extras (dev, test, observability)
│  ├─ Tool configurations (ruff, mypy, pytest, coverage)
│  ├─ Build system (hatchling)
│  └─ Package metadata
├─ Why here: Single source of truth for all dependencies
│           All services share these versions
│           Monorepo consistency
└─ Edit when: Adding library dependencies

docker-compose.yml
├─ Purpose: Local development environment orchestration
├─ Structure:
│  ├─ Core profile (PostgreSQL, Redis, MinIO) - 8GB Mac friendly
│  ├─ Platform profile (Vault, Auth services)
│  ├─ Observability profile (Prometheus, Grafana, Jaeger, Langfuse)
│  └─ Gateways profile (LiteLLM, MCP Gateway)
├─ Start options:
│  └─ docker compose --profile core up          # Minimal
│     docker compose --profile observability up # With monitoring
│     docker compose up -d                       # All services
└─ Volume management: Named volumes (postgres_data, redis_data, etc.)

.pre-commit-config.yaml
├─ Purpose: Enforce code quality before commits
├─ Hooks:
│  ├─ Trailing whitespace
│  ├─ File ending newlines
│  ├─ YAML/JSON syntax
│  ├─ Large file detection
│  ├─ Private key detection
│  ├─ Ruff linter (with auto-fix)
│  ├─ Ruff formatter
│  ├─ mypy type checker
│  └─ pycln unused import removal
├─ Install: pre-commit install
└─ Run: pre-commit run --all-files

.env.example
├─ Purpose: Template for environment variables
├─ Never commit: Real credentials
├─ Usage: cp .env.example .env && edit .env
├─ Variables:
│  ├─ PostgreSQL (user, password, db)
│  ├─ Redis (password)
│  ├─ MinIO (credentials)
│  ├─ Vault (token)
│  ├─ LiteLLM (master key)
│  ├─ Langfuse (secret)
│  ├─ Grafana (admin password)
│  ├─ Application (LOG_LEVEL, ENVIRONMENT)
│  └─ OpenTelemetry (endpoint, Jaeger settings)
└─ Environment: Should match docker-compose.yml services

.gitignore
├─ Purpose: Prevent accidental commits of sensitive/build files
├─ Key patterns:
│  ├─ __pycache__, *.pyc, .pytest_cache
│  ├─ .env, .env.local (never commit secrets)
│  ├─ venv/, .venv/ (virtual environments)
│  ├─ .coverage, htmlcov/ (test coverage)
│  ├─ .mypy_cache, .ruff_cache
│  ├─ .vscode/ (user-specific), .DS_Store (macOS)
│  ├─ docker-compose.override.yml (local overrides)
│  └─ Terraform state files
└─ Review: Ensure important files are NOT ignored

Makefile
├─ Purpose: Convenient development commands
├─ Commands:
│  ├─ make install       # Install dependencies
│  ├─ make test          # Run tests
│  ├─ make quality       # Lint + type-check + test
│  ├─ make docker-up     # Start Docker Compose
│  ├─ make docker-down   # Stop Docker Compose
│  └─ make clean         # Clean build artifacts
├─ Usage: make help (shows all commands)
└─ Philosophy: Minimal, memorable, discoverable

README.md
├─ Purpose: Project overview and quick start
├─ Sections:
│  ├─ Features and problem statement
│  ├─ Quick start (clone, install, docker up)
│  ├─ Testing and code quality
│  ├─ Project structure overview
│  ├─ Architecture summary
│  ├─ Key principles
│  ├─ Contributing guidelines
│  └─ License and support
└─ Audience: New developers, outsiders, GitHub visitors

CLAUDE.md
├─ Purpose: Guidance specifically for Claude Code
├─ Contains:
│  ├─ Project overview and architecture
│  ├─ Development setup and quick start
│  ├─ Project structure with explanations
│  ├─ Code standards (Python, async, DI, etc.)
│  ├─ Communication patterns (HTTP, Kafka, tool routing)
│  ├─ Key configurations
│  ├─ Common commands and workflow
│  └─ Architectural decisions and principles
├─ Audience: Claude Code (AI assistant)
└─ Update: When architecture or practices change
```

---

## .github/ — CI/CD and Workflows

```
.github/
├─ workflows/
│  ├─ ci.yml
│  │  ├─ Trigger: push to main/develop, PR to main/develop
│  │  ├─ Jobs:
│  │  │  ├─ test: Run pytest, mypy, ruff on all changes
│  │  │  ├─ build: Build Docker images (only on main push)
│  │  │  └─ security: Trivy vulnerability scan
│  │  └─ Services: PostgreSQL, Redis (for integration tests)
│  │
│  └─ deploy.yml (stub - not yet implemented)
│     └─ Trigger: git tag (release)
│     └─ Deploy to production via Helm
│
└─ CODEOWNERS (optional)
   └─ Define who reviews what

Purpose: Automated testing, linting, building on every commit
Philosophy: "Shift left" - catch issues early
Status: All checks must pass before merging to main
```

---

## .vscode/ — IDE Configuration

```
.vscode/
├─ settings.json
│  ├─ Python formatter: Ruff (ruff-python-extension)
│  ├─ Type checker: mypy (with ignore-missing-imports)
│  ├─ Linter: Ruff (with auto-fix on save)
│  ├─ Test framework: pytest
│  ├─ Editor rules:
│  │  ├─ 120 character ruler
│  │  ├─ 4-space indentation
│  │  ├─ Trim trailing whitespace
│  │  └─ Add final newline
│  └─ File exclusions: __pycache__, .mypy_cache, etc.
│
└─ extensions.json
   └─ Recommended extensions for Python, Docker, Kubernetes, Terraform
   └─ One-click installation for all contributors

Purpose: Consistent IDE experience across team
Result: No "works on my machine" issues
```

---

## services/ — All Microservices

### services/control-plane/ — Developer Portal & Registries

```
control-plane/
│
├─ backstage/
│  ├─ Purpose: Developer portal, single pane of glass
│  ├─ Dockerfile: Node.js-based Backstage instance
│  ├─ Features:
│  │  ├─ Agent discovery and management UI
│  │  ├─ MCP tool browser
│  │  ├─ Workflow monitoring and history
│  │  ├─ Grafana dashboards (embedded)
│  │  ├─ Jaeger trace viewer (embedded)
│  │  └─ Prometheus metrics (embedded)
│  ├─ Plugins: Custom Backstage plugins in plugins/ directory
│  └─ Config: catalog/ (entity definitions)
│
├─ agent-registry/
│  ├─ Purpose: Catalog and discover agents
│  ├─ Endpoints:
│  │  ├─ GET /agents - List all agents
│  │  ├─ POST /agents - Register new agent
│  │  ├─ GET /agents/{id} - Agent details with Card
│  │  ├─ GET /agents/{id}/health - Agent health status
│  │  ├─ POST /agents/{id}/unregister - Remove agent
│  │  ├─ GET /agents/search?capability=X - Search by capability
│  │  └─ GET /agents/versions/{id} - Version history
│  ├─ Storage: PostgreSQL (agents, versions, metadata)
│  ├─ Cache: Redis (query results, health status)
│  ├─ Events: Kafka (agent.registered, agent.unregistered)
│  └─ Pyproject: Minimal FastAPI + SQLAlchemy + Pydantic
│
├─ mcp-registry/
│  ├─ Purpose: Catalog MCP servers and tools
│  ├─ Endpoints:
│  │  ├─ GET /tools - List all available tools
│  │  ├─ POST /tools - Register MCP server and its tools
│  │  ├─ GET /tools/{id} - Tool details with schema
│  │  ├─ GET /tools/search?capability=X - Search by capability
│  │  ├─ GET /servers - List MCP servers
│  │  └─ GET /servers/{id}/health - Server health
│  ├─ Storage: PostgreSQL (tool schemas, auth metadata)
│  ├─ Cache: Redis (schemas, server status)
│  └─ Integration: Discovers servers from MCP Registry (AWS)
│
├─ backend/
│  ├─ Purpose: Shared control-plane utilities
│  ├─ Contents:
│  │  ├─ Database models (Agent, Tool, Workflow)
│  │  ├─ Common Pydantic schemas
│  │  ├─ Shared middleware
│  │  └─ Utility functions
│  └─ Used by: agent-registry, mcp-registry
│
└─ plugins/
   ├─ Purpose: Custom Backstage plugins
   ├─ Examples:
   │  ├─ agent-registry-plugin/ - Frontend UI for agent discovery
   │  ├─ mcp-registry-plugin/ - Frontend UI for tool browsing
   │  ├─ workflow-monitor-plugin/ - Temporal workflow status
   │  ├─ langfuse-plugin/ - LLM observability integration
   │  ├─ grafana-plugin/ - Metrics visualization
   │  └─ jaeger-plugin/ - Trace visualization
   └─ Developed in TypeScript/React (Backstage ecosystem)
```

### services/data-plane/ — Agent Execution

```
data-plane/
│
├─ agent-runtime/
│  ├─ Purpose: Host and run agents
│  ├─ Responsibilities:
│  │  ├─ Manage agent lifecycle (create, run, stop, delete)
│  │  ├─ Execute LangGraph state machines
│  │  ├─ Route requests to agents
│  │  ├─ Handle streaming responses (SSE, WebSocket)
│  │  ├─ Invoke tools through MCP Gateway
│  │  └─ Emit traces and metrics
│  ├─ Endpoints:
│  │  ├─ POST /agents/{id}/invoke - Run agent (JSON request body)
│  │  ├─ POST /agents/{id}/invoke-stream - Streaming response (SSE)
│  │  ├─ GET /agents/{id}/status - Current execution state
│  │  ├─ POST /agents/{id}/stop - Cancel running execution
│  │  ├─ GET /health/live - Liveness probe (Kubernetes)
│  │  ├─ GET /health/ready - Readiness probe (Kubernetes)
│  │  ├─ GET /metrics - Prometheus metrics
│  │  └─ GET / - Service info
│  ├─ Structure:
│  │  ├─ src/
│  │  │  ├─ main.py - FastAPI app setup
│  │  │  ├─ config.py - Pydantic Settings
│  │  │  ├─ routes/
│  │  │  │  ├─ agents.py - Agent lifecycle APIs
│  │  │  │  ├─ health.py - Health check endpoints
│  │  │  │  └─ metrics.py - Prometheus metrics
│  │  │  ├─ agent/ - Agent execution layer
│  │  │  │  ├─ executor.py - LangGraph executor
│  │  │  │  ├─ state.py - Agent state management
│  │  │  │  └─ tools.py - Tool integration
│  │  │  ├─ repository/ - Data access layer
│  │  │  │  ├─ agent_repo.py - Agent CRUD
│  │  │  │  ├─ execution_repo.py - Execution history
│  │  │  │  └─ base.py - Base repository pattern
│  │  │  └─ services/ - Business logic
│  │  │     ├─ agent_service.py - Agent operations
│  │  │     ├─ tool_service.py - Tool invocation
│  │  │     └─ streaming_service.py - SSE responses
│  │  ├─ tests/ - Unit and integration tests
│  │  ├─ Dockerfile - Python 3.12-slim, uvicorn
│  │  └─ pyproject.toml - Dependencies
│  ├─ Key Dependencies:
│  │  ├─ langgraph - Agent state machines
│  │  ├─ langchain - LLM framework
│  │  ├─ litellm - LLM provider abstraction
│  │  ├─ httpx - HTTP client (for MCP Gateway, LiteLLM)
│  │  ├─ fastapi - API framework
│  │  └─ sqlalchemy - Database ORM
│  └─ Philosophy:
│     ├─ Stateless - All state in PostgreSQL/Redis
│     ├─ Async-first - Non-blocking I/O throughout
│     ├─ Instrumented - Every operation traced and metered
│     └─ Repository pattern - Database abstraction
│
├─ workflow-engine/
│  ├─ Purpose: Temporal-based workflow orchestration
│  ├─ Responsibilities:
│  │  ├─ Define and execute durable workflows
│  │  ├─ Manage activities (agent invocations, tool calls)
│  │  ├─ Handle retries and compensation
│  │  ├─ Persist workflow state and history
│  │  └─ Emit workflow events
│  ├─ Endpoints:
│  │  ├─ POST /workflows - Start new workflow
│  │  ├─ GET /workflows/{id} - Get workflow execution details
│  │  ├─ GET /workflows/{id}/history - Execution history
│  │  ├─ POST /workflows/{id}/cancel - Cancel workflow
│  │  ├─ GET /health/live - Liveness
│  │  ├─ GET /health/ready - Readiness
│  │  ├─ GET /metrics - Prometheus metrics
│  │  └─ GET / - Service info
│  ├─ Structure:
│  │  ├─ src/
│  │  │  ├─ main.py - FastAPI app + Temporal worker
│  │  │  ├─ config.py - Settings with Temporal host/port
│  │  │  ├─ workflows/ - Temporal workflow definitions
│  │  │  │  ├─ agent_workflow.py - Run agents in workflow
│  │  │  │  ├─ pipeline.py - Multi-step pipelines
│  │  │  │  └─ compensation.py - Rollback logic
│  │  │  ├─ activities/ - Temporal activity definitions
│  │  │  │  ├─ agent.py - Invoke agent activity
│  │  │  │  ├─ tools.py - Invoke tool activity
│  │  │  │  └─ notifications.py - Send notifications
│  │  │  ├─ routes/
│  │  │  │  ├─ workflows.py - Workflow APIs
│  │  │  │  ├─ health.py
│  │  │  │  └─ metrics.py
│  │  │  ├─ worker.py - Temporal worker setup
│  │  │  └─ client.py - Temporal client wrapper
│  │  ├─ tests/
│  │  ├─ Dockerfile
│  │  └─ pyproject.toml
│  ├─ Key Dependencies:
│  │  ├─ temporalio - Temporal Python SDK
│  │  ├─ fastapi - API framework (for admin endpoints)
│  │  ├─ httpx - HTTP client (to call Agent Runtime)
│  │  └─ structlog - Structured logging
│  └─ Philosophy:
│     ├─ Durable - Persisted to PostgreSQL/Temporal
│     ├─ Fault-tolerant - Retries and compensation
│     ├─ Auditable - Full execution history
│     └─ Deterministic - Workflow definitions are code
│
└─ tests/
   ├─ Purpose: Shared data-plane integration tests
   ├─ Contains:
   │  ├─ test_agent_lifecycle.py - Create, run, delete agents
   │  ├─ test_workflow_execution.py - Workflow execution
   │  ├─ test_tool_invocation.py - Tool routing and execution
   │  ├─ test_streaming.py - SSE response handling
   │  └─ conftest.py - Shared fixtures
   └─ Requires: Docker services running (agents, workflow-engine, mcp-gateway)
```

### services/platform/ — Shared Platform Services

```
platform/
│
├─ auth/
│  ├─ Purpose: Authentication and Authorization
│  ├─ Components:
│  │  ├─ jwt.py
│  │  │  ├─ TokenPayload model
│  │  │  ├─ create_access_token()
│  │  │  └─ verify_token()
│  │  ├─ rbac.py
│  │  │  ├─ Permission enum
│  │  │  ├─ Role enum
│  │  │  └─ has_permission() middleware
│  │  └─ middleware.py
│  │     ├─ JWTAuthMiddleware - Validates every request
│  │     └─ RBACMiddleware - Enforces permissions
│  ├─ Used by: All services (in their FastAPI setup)
│  └─ Storage: JWT claims (no server-side session store)
│
├─ secrets/
│  ├─ Purpose: Secrets management and Vault integration
│  ├─ Components:
│  │  ├─ vault.py
│  │  │  ├─ VaultClient
│  │  │  ├─ read_secret()
│  │  │  ├─ write_secret()
│  │  │  └─ rotate_secret()
│  │  └─ manager.py
│  │     ├─ SecretsManager
│  │     └─ Caching layer
│  ├─ Used by: Services needing API keys, DB passwords
│  ├─ Storage: Vault (external service in docker-compose)
│  └─ Rotation: Automatic (Vault handles renewal)
│
└─ observability/
   ├─ Purpose: OpenTelemetry setup and instrumentation
   ├─ Components:
   │  ├─ otel.py
   │  │  ├─ setup_tracing() - Initialize Jaeger exporter
   │  │  ├─ setup_metrics() - Initialize Prometheus exporter
   │  │  └─ instrument_app() - Auto-instrument FastAPI
   │  ├─ logging.py
   │  │  ├─ setup_logging() - Structured JSON logging with structlog
   │  │  └─ get_logger() - Get logger instance
   │  └─ metrics.py
   │     ├─ CustomMetrics class
   │     ├─ request_counter
   │     ├─ request_duration
   │     └─ Custom business metrics
   ├─ Used by: All services (in main.py startup)
   ├─ Exporters:
   │  ├─ Jaeger (traces)
   │  ├─ Prometheus (metrics)
   │  └─ Stdout (structured logs)
   └─ Philosophy: "Observability by default" - every service sends traces and metrics
```

### services/gateways/ — API Gateways

```
gateways/
│
├─ mcp-gateway/
│  ├─ Purpose: Central MCP tool routing and schema discovery
│  ├─ Responsibilities:
│  │  ├─ Discover MCP servers (from MCP Registry)
│  │  ├─ Resolve tool schemas
│  │  ├─ Route tool invocations to MCP servers
│  │  ├─ Handle authentication per-tool
│  │  ├─ Rate limiting and monitoring
│  │  └─ Cache schemas for performance
│  ├─ Endpoints:
│  │  ├─ GET /tools - List available tools (cached from MCP Registry)
│  │  ├─ GET /tools/{id} - Tool details with schema
│  │  ├─ POST /tools/{id}/invoke - Invoke a tool
│  │  │  │  Request body: {"args": {...}}
│  │  │  │  Response: Tool result (JSON)
│  │  ├─ POST /tools/{id}/invoke-stream - Streaming result (SSE)
│  │  ├─ GET /servers - List MCP servers
│  │  ├─ GET /health/live
│  │  ├─ GET /health/ready
│  │  ├─ GET /metrics
│  │  └─ GET /
│  ├─ Structure:
│  │  ├─ src/
│  │  │  ├─ main.py - FastAPI app
│  │  │  ├─ config.py - Settings with MCP Registry URL
│  │  │  ├─ routes/
│  │  │  │  ├─ tools.py - Tool invocation endpoints
│  │  │  │  ├─ servers.py - Server discovery endpoints
│  │  │  │  ├─ health.py
│  │  │  │  └─ metrics.py
│  │  │  ├─ mcp/
│  │  │  │  ├─ client.py - MCP protocol client (SSE, HTTP)
│  │  │  │  ├─ schema_resolver.py - Fetch/cache schemas from MCP Registry
│  │  │  │  └─ tool_router.py - Route to appropriate MCP server
│  │  │  ├─ registry/
│  │  │  │  └─ mcp_registry_client.py - Call MCP Registry API
│  │  │  ├─ models/ - Pydantic schemas (Tool, ToolInvocation, etc.)
│  │  │  └─ services/ - Business logic
│  │  ├─ tests/
│  │  ├─ Dockerfile
│  │  └─ pyproject.toml
│  ├─ Key Design Decisions:
│  │  ├─ Does NOT invoke LLMs - that's LiteLLM's job
│  │  ├─ Acts as registry cache for tool schemas
│  │  ├─ Supports both HTTP/SSE and future binary protocols
│  │  ├─ Runs in separate container for independent scaling
│  │  └─ All invocations logged and traced
│  └─ Cache Strategy:
│     ├─ Tool schemas cached in Redis (1 hour TTL)
│     ├─ Server availability checked on every invocation
│     └─ Cache invalidation on schema updates
│
└─ litellm-proxy-config/
   ├─ Purpose: Configuration for LiteLLM Proxy (runs as docker image)
   ├─ Contents:
   │  ├─ config.yaml - Model mappings, fallbacks, costs
   │  │  ├─ model_list: Available models and their providers
   │  │  ├─ fallback chains: Which model to use if primary fails
   │  │  ├─ litellm_settings: Timeout, retries, caching
   │  │  └─ router_settings: Request routing rules
   │  └─ keys.yaml - API key management (encrypted)
   │     ├─ OpenAI API key
   │     ├─ Claude API key
   │     ├─ Gemini API key
   │     └─ Other provider keys
   ├─ Launched by: docker compose --profile gateways up
   ├─ Endpoint: http://litellm-proxy:8000 (or http://localhost:8001 from host)
   └─ No custom code - pure configuration of the LiteLLM container
```

### services/sample-agents/ — Reference Implementations

```
sample-agents/
│
├─ research-agent/
│  ├─ Purpose: Example LangGraph agent for developers to learn from
│  ├─ What it does: Takes a query, researches it, and returns findings
│  ├─ Structure:
│  │  ├─ src/
│  │  │  ├─ agent.py - LangGraph state machine
│  │  │  │  ├─ ResearchState (TypedDict)
│  │  │  │  ├─ search_tool() - Calls external search API
│  │  │  │  ├─ llm_node() - Calls LLM to analyze
│  │  │  │  └─ Research graph (StateGraph + compile())
│  │  │  ├─ tools.py - Tool definitions
│  │  │  │  ├─ SearchTool (calls MCP Gateway)
│  │  │  │  └─ WikipediaLookup
│  │  │  ├─ models.py - Pydantic schemas
│  │  │  │  ├─ ResearchInput
│  │  │  │  └─ ResearchOutput
│  │  │  ├─ card.py - Agent Card metadata
│  │  │  │  ├─ name, description, version
│  │  │  │  ├─ Input/output schemas
│  │  │  │  └─ Required capabilities (tools)
│  │  │  └─ main.py - FastAPI wrapper for agent
│  │  │     ├─ GET /health/live
│  │  │     ├─ POST /invoke - Run agent
│  │  │     ├─ POST /invoke-stream - Streaming
│  │  │     ├─ GET /card - Agent metadata
│  │  │     ├─ GET /metrics - Prometheus metrics
│  │  │     └─ GET / - Service info
│  │  ├─ tests/
│  │  │  └─ test_agent.py - Unit tests for agent logic
│  │  ├─ Dockerfile
│  │  └─ pyproject.toml
│  ├─ docker-compose integration:
│  │  └─ Included in docker compose up -d (with gateways profile)
│  ├─ How to use:
│  │  └─ curl -X POST http://localhost:8010/invoke \
│  │       -H "Content-Type: application/json" \
│  │       -d '{"query": "What is quantum computing?"}'
│  └─ Learning points:
│     ├─ How to define LangGraph state machines
│     ├─ How to invoke LLMs via LiteLLM (not direct imports)
│     ├─ How to call tools via MCP Gateway
│     ├─ How to structure a FastAPI agent service
│     ├─ How to emit metrics and traces
│     └─ How to handle streaming responses
│
├─ code-agent/
│  ├─ Purpose: Example code generation agent
│  ├─ What it does: Takes a spec, generates code, tests, and documentation
│  ├─ [Similar structure to research-agent]
│  └─ Additional learning points:
│     ├─ Multi-step agent workflows
│     ├─ Error handling and retries
│     └─ Streaming large responses
│
└─ README.md
   └─ Instructions on running and modifying sample agents
```

### services/sample-mcp-servers/ — Reference MCP Implementations

```
sample-mcp-servers/
│
├─ calculator-server/
│  ├─ Purpose: Simple MCP server example
│  ├─ Tools provided:
│  │  ├─ add(a, b)
│  │  ├─ subtract(a, b)
│  │  ├─ multiply(a, b)
│  │  └─ divide(a, b)
│  ├─ Implementation: Standard MCP protocol
│  ├─ Structure:
│  │  ├─ src/
│  │  │  ├─ server.py - MCP Server implementation
│  │  │  └─ tools/ - Tool implementations
│  │  ├─ Dockerfile
│  │  └─ pyproject.toml
│  ├─ docker-compose integration:
│  │  └─ Included in docker compose (with gateways profile)
│  └─ Registration:
│     └─ Auto-registered in MCP Registry on startup
│
├─ weather-server/
│  ├─ Purpose: API integration example (calls Weather API)
│  ├─ Tools provided:
│  │  ├─ get_weather(city, days)
│  │  ├─ get_forecast(lat, lon)
│  │  └─ search_cities(query)
│  ├─ [Similar structure to calculator-server]
│  └─ Learning points:
│     ├─ How to wrap external APIs
│     ├─ How to handle authentication
│     └─ How to define tool schemas
│
└─ README.md
   └─ Instructions on running and extending sample servers
```

---

## infrastructure/ — Deployment Configuration

```
infrastructure/
│
├─ docker-compose.yml
│  ├─ Located at: Root level (covered above)
│  └─ Symlinked here for reference
│
├─ docker/
│  ├─ .dockerignore - Exclude venv, __pycache__, etc.
│  └─ Dockerfile.base (optional) - Base image for all Python services
│
├─ postgres/
│  ├─ init.sql - Database initialization script
│  │  ├─ Enable extensions: pgcrypto, vector (for embeddings)
│  │  ├─ Create databases: agent_platform, backstage, langfuse
│  │  ├─ Create schemas
│  │  └─ Grant permissions to agent_user
│  ├─ migrations/ - Alembic database migrations
│  │  ├─ env.py - Alembic environment
│  │  ├─ alembic.ini - Configuration
│  │  └─ versions/ - Migration files (created by alembic)
│  └─ Purpose: PostgreSQL initialization and management
│
├─ kubernetes/
│  ├─ README.md - Kubernetes deployment guide
│  ├─ base/ - Kustomize base configurations
│  │  ├─ agent-runtime/
│  │  │  ├─ kustomization.yaml
│  │  │  ├─ deployment.yaml
│  │  │  ├─ service.yaml
│  │  │  └─ configmap.yaml
│  │  ├─ workflow-engine/
│  │  ├─ agent-registry/
│  │  ├─ mcp-registry/
│  │  └─ mcp-gateway/
│  ├─ overlays/ - Environment-specific variations (Kustomize)
│  │  ├─ development/
│  │  │  ├─ kustomization.yaml - Reference base + overrides
│  │  │  └─ patches/ - Dev-specific modifications
│  │  ├─ staging/
│  │  │  ├─ kustomization.yaml
│  │  │  └─ patches/
│  │  └─ production/
│  │     ├─ kustomization.yaml
│  │     ├─ patches/
│  │     └─ resources/ - Prod-only resources
│  └─ namespaces/ - Namespace definitions
│     └─ agent-platform.yaml - K8s Namespace, RBAC roles
│
├─ helm/
│  ├─ Chart.yaml
│  │  ├─ apiVersion, name, version
│  │  ├─ dependencies (postgres, redis, minio via Bitnami)
│  │  └─ Chart metadata
│  ├─ values.yaml
│  │  ├─ Default values for all services
│  │  ├─ Replica counts, resources, scaling
│  │  ├─ Database, Redis, MinIO configs
│  │  ├─ Ingress setup
│  │  ├─ Monitoring enable/disable
│  │  └─ Autoscaling (HPA) configuration
│  ├─ values-dev.yaml - Override for development (1 replica, low resources)
│  ├─ values-staging.yaml - Override for staging (2 replicas, medium resources)
│  ├─ values-prod.yaml - Override for production (3+ replicas, high resources)
│  ├─ templates/ - Kubernetes manifest templates
│  │  ├─ deployment.yaml - StatelessSet for services
│  │  ├─ service.yaml - ClusterIP service for each service
│  │  ├─ configmap.yaml - Non-secret configuration
│  │  ├─ secret.yaml - Secret template (for sealed secrets or CSI)
│  │  ├─ hpa.yaml - HorizontalPodAutoscaler for scaling
│  │  ├─ pdb.yaml - PodDisruptionBudget for high availability
│  │  ├─ servicemonitor.yaml - Prometheus ServiceMonitor for metric scraping
│  │  └─ ingress.yaml - Ingress for external access
│  └─ charts/ - Dependency charts (auto-downloaded)
│
├─ observability/
│  ├─ prometheus.yml
│  │  ├─ Global settings (scrape interval, evaluation interval)
│  │  ├─ scrape_configs for each service
│  │  │  ├─ agent-runtime
│  │  │  ├─ workflow-engine
│  │  │  ├─ agent-registry
│  │  │  ├─ mcp-registry
│  │  │  └─ mcp-gateway
│  │  └─ alert rules (alerting.yml)
│  ├─ grafana/
│  │  ├─ dashboards/ - Grafana dashboard definitions (JSON)
│  │  │  ├─ agent-platform-overview.json - Service health overview
│  │  │  ├─ agents.json - Agent metrics
│  │  │  ├─ workflows.json - Workflow execution metrics
│  │  │  ├─ tools.json - Tool invocation metrics
│  │  │  ├─ database.json - PostgreSQL metrics
│  │  │  ├─ redis.json - Redis metrics
│  │  │  └─ llm.json - LLM call metrics (from Langfuse)
│  │  └─ datasources/ - Data source definitions
│  │     ├─ prometheus.yaml - Prometheus scrape config
│  │     ├─ jaeger.yaml - Jaeger trace backend
│  │     └─ loki.yaml - Optional log aggregation
│  └─ jaeger.yml - Jaeger configuration (sampling, storage)
│
└─ terraform/ (Optional - for cloud infrastructure)
   ├─ main.tf - VPC, subnets, load balancers
   ├─ eks.tf - EKS cluster definition (if using AWS)
   ├─ rds.tf - RDS database (alternative to self-managed PostgreSQL)
   ├─ variables.tf - Input variables
   ├─ outputs.tf - Output values (Kubernetes endpoint, etc.)
   └─ terraform.tfvars - Variable values (git-ignored)
```

---

## sdk/ — Shared Libraries

```
sdk/
│
├─ agent-sdk/
│  ├─ Purpose: Base SDK for building agents
│  ├─ Contents:
│  │  ├─ src/
│  │  │  ├─ __init__.py - Public exports
│  │  │  ├─ config.py
│  │  │  │  ├─ Settings base class (Pydantic)
│  │  │  │  │  ├─ Database, Redis, LLM URLs
│  │  │  │  │  ├─ Security settings
│  │  │  │  │  └─ Observability settings
│  │  │  │  └─ get_settings() factory
│  │  │  ├─ logging.py
│  │  │  │  ├─ setup_logging(level) - Configure structlog
│  │  │  │  └─ get_logger(name) - Get logger instance
│  │  │  ├─ observability.py
│  │  │  │  ├─ setup_observability() - Initialize OTel
│  │  │  │  ├─ get_tracer() - Get tracer
│  │  │  │  └─ get_meter() - Get meter
│  │  │  ├─ health.py
│  │  │  │  ├─ HealthStatus enum
│  │  │  │  ├─ HealthCheckResponse model
│  │  │  │  └─ health_check() factory
│  │  │  ├─ tracing.py
│  │  │  │  ├─ trace_span() - Context manager for spans
│  │  │  │  ├─ async_trace_span() - Async version
│  │  │  │  └─ @traced decorator - Function-level tracing
│  │  │  ├─ agents/ (future - base agent classes)
│  │  │  ├─ models/ - Common Pydantic models
│  │  │  │  ├─ AgentCard
│  │  │  │  ├─ ToolSchema
│  │  │  │  └─ ExecutionResult
│  │  │  └─ decorators/ (future - useful decorators)
│  │  ├─ tests/ - Unit tests for SDK
│  │  └─ pyproject.toml - Minimal dependencies
│  └─ Usage in services:
│     └─ from agent_sdk import Settings, get_logger, setup_observability
│
└─ shared-libs/
   ├─ Purpose: Shared utilities and helpers
   ├─ Contents:
   │  ├─ src/
   │  │  ├─ database.py
   │  │  │  ├─ SessionLocal factory
   │  │  │  ├─ Base declarative model
   │  │  │  ├─ Database utilities (health check, etc.)
   │  │  │  └─ Async session manager
   │  │  ├─ redis.py
   │  │  │  ├─ Redis client utilities
   │  │  │  ├─ Cache decorator
   │  │  │  └─ Session store helpers
   │  │  ├─ http.py
   │  │  │  ├─ AsyncHTTPClient wrapper
   │  │  │  ├─ Retry logic
   │  │  │  └─ Request/response logging
   │  │  ├─ errors.py
   │  │  │  ├─ PlatformException base
   │  │  │  ├─ Specific exceptions
│  │  │  │  │  ├─ AgentNotFound
│  │  │  │  │  ├─ ToolInvocationFailed
│  │  │  │  │  └─ WorkflowExecutionFailed
│  │  │  │  └─ Exception handlers
│  │  │  └─ models.py
│  │  │     ├─ Pydantic models used across services
│  │  │     ├─ Agent, Tool, Workflow models
│  │  │     └─ Request/response schemas
│  │  ├─ tests/
│  │  └─ pyproject.toml
│  └─ Usage in services:
│     └─ from shared_libs import SessionLocal, RedisClient, PlatformException
```

---

## docs/ — Documentation

```
docs/
│
├─ STRUCTURE.md (this file)
│  └─ Comprehensive explanation of directory structure
│
├─ ARCHITECTURE.md
│  ├─ System overview diagrams
│  ├─ Architectural layers explanation
│  ├─ Communication patterns
│  ├─ Data flow examples
│  ├─ Deployment patterns
│  ├─ Service dependencies
│  ├─ Security architecture
│  ├─ Scaling considerations
│  └─ Monitoring and alerting
│
├─ API.md (auto-generated from OpenAPI)
│  ├─ Agent Runtime endpoints
│  ├─ Workflow Engine endpoints
│  ├─ Agent Registry endpoints
│  ├─ MCP Registry endpoints
│  ├─ MCP Gateway endpoints
│  └─ Request/response examples
│
├─ DEPLOYMENT.md
│  ├─ Local development (Docker Compose)
│  ├─ Kubernetes deployment
│  ├─ Helm installation
│  ├─ ArgoCD GitOps setup
│  ├─ Environment variables
│  ├─ TLS/SSL setup
│  ├─ Backup and restore
│  ├─ Monitoring setup
│  └─ Troubleshooting
│
├─ DEVELOPMENT.md
│  ├─ Setting up local environment
│  ├─ Running services
│  ├─ Debugging strategies
│  ├─ Testing approaches
│  ├─ Adding new services
│  ├─ Code review process
│  └─ Common tasks
│
├─ SECURITY.md
│  ├─ Authentication (JWT)
│  ├─ Authorization (RBAC)
│  ├─ Secrets management (Vault)
│  ├─ Network security
│  ├─ Data encryption
│  ├─ Compliance requirements
│  └─ Security checklist
│
├─ MONITORING.md
│  ├─ Metrics to track
│  ├─ Dashboard setup
│  ├─ Alert configuration
│  ├─ Log aggregation
│  ├─ Trace analysis
│  └─ Performance optimization
│
└─ CONTRIBUTING.md
   ├─ Code of conduct
   ├─ How to contribute
   ├─ Pull request process
   ├─ Commit message guidelines
   ├─ Code review expectations
   └─ Release process
```

---

## tests/ — Integration Tests

```
tests/
│
├─ conftest.py
│  ├─ Pytest configuration
│  ├─ Fixtures:
│  │  ├─ event_loop (async test loop)
│  │  ├─ postgres_fixture (test database)
│  │  ├─ redis_fixture (test cache)
│  │  └─ settings_fixture (test environment)
│  └─ Markers: @pytest.mark.unit, .integration, .slow
│
├─ integration/
│  ├─ test_agent_lifecycle.py
│  │  ├─ Test creating agents
│  │  ├─ Test running agents
│  │  ├─ Test stopping agents
│  │  └─ Test deleting agents
│  ├─ test_workflow_execution.py
│  │  ├─ Test workflow creation
│  │  ├─ Test workflow execution
│  │  ├─ Test workflow cancellation
│  │  └─ Test compensation logic
│  ├─ test_tool_invocation.py
│  │  ├─ Test tool schema resolution
│  │  ├─ Test tool invocation
│  │  ├─ Test error handling
│  │  └─ Test rate limiting
│  ├─ test_streaming.py
│  │  ├─ Test SSE responses
│  │  ├─ Test WebSocket connections
│  │  └─ Test streaming errors
│  └─ conftest.py (integration-specific fixtures)
│
├─ fixtures/
│  ├─ agents.py - Sample agent fixtures
│  │  ├─ sample_research_agent
│  │  └─ sample_code_agent
│  ├─ databases.py - Database fixtures
│  │  ├─ postgres_db (test PostgreSQL instance)
│  │  └─ redis_db (test Redis instance)
│  ├─ services.py - Service fixtures
│  │  ├─ agent_runtime_client
│  │  ├─ workflow_engine_client
│  │  └─ mcp_gateway_client
│  └─ data.py - Shared test data
│
├─ README.md
│  └─ Guide to running integration tests
│
└─ [Note: Unit tests live within each service directory]
   └─ Example: services/data-plane/agent-runtime/tests/
```

---

## Key Organizational Principles

### 1. Monorepo, Not Monolith

- Single git repository
- Multiple independently deployable services
- Shared SDK and libraries
- Single CI/CD pipeline
- Coordinated dependency versions

### 2. Modular Services

Each service:
- Has its own pyproject.toml (optional - can inherit from root)
- Has its own Dockerfile
- Has its own tests directory
- Has its own src/ directory
- Is independently runnable

Example:
```bash
cd services/data-plane/agent-runtime
docker build -t agent-runtime:latest .
docker run -p 8000:8000 agent-runtime:latest
```

### 3. Clear Dependency Flow

```
sample-agents (depends on)
    ↓
agent-runtime (depends on)
    ↓
mcp-gateway, litellm-proxy (depend on)
    ↓
agent-registry, mcp-registry (depend on)
    ↓
postgres, redis, minio, vault (shared)
```

No circular dependencies. No service directly talks to another's database.

### 4. Configuration Hierarchy

1. **Defaults**: In code (dev-friendly)
2. **Environment variables**: Override defaults (production-friendly)
3. **Secrets Manager**: For sensitive data (Vault in prod)

Example in code:
```python
class Settings(BaseSettings):
    database_url: str = "postgresql://localhost/dev"
    
    class Config:
        env_file = ".env"
```

When deployed:
```bash
# .env (local dev)
DATABASE_URL=postgresql://dev:password@localhost:5432/agent_platform

# Kubernetes ConfigMap (prod)
DATABASE_URL: postgresql://prod-user:@postgres.default.svc/agent_platform

# Vault secret (prod, for password)
/secret/database_password
```

### 5. Everything is Observable

Every service has:
- OpenTelemetry traces → Jaeger
- Prometheus metrics → /metrics endpoint
- Structured JSON logs → stdout
- Health endpoints → Kubernetes probes

### 6. Stateless by Design

- Agents: State in PostgreSQL/Redis
- Workflows: State in Temporal
- Services: Read-only (all state in shared backends)
- Caching: Redis (cleared between deployments)

---

## Repository Statistics

At foundation:
- **24 services/components** (control-plane, data-plane, platform, gateways, samples)
- **5 infrastructure layers** (docker, k8s, helm, observability, optional terraform)
- **2 shared SDKs** (agent-sdk, shared-libs)
- **~50 files** at root and infrastructure level
- **0 lines of business logic** (foundation only)
- **100% Python 3.12+ compliant**
- **Ready for: 1 developer on 8GB Mac to 1000+ developers on Kubernetes**

---

## Next Steps After Initialization

1. **Install dependencies**: `uv sync`
2. **Run pre-commit**: `pre-commit install && pre-commit run --all-files`
3. **Start Docker**: `docker compose --profile core up -d`
4. **Verify services**: `curl http://localhost:8000/health/live`
5. **Run tests**: `pytest tests/`
6. **Read CLAUDE.md**: Development guidance for AI assistants
7. **Read ARCHITECTURE.md**: Deep dive into system design

---

This completes the enterprise-grade foundation for the Agent Platform. Every directory serves a purpose, every file is intentional, and the structure scales from a single developer to thousands.
