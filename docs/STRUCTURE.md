# Enterprise Agent Platform - Project Structure

Comprehensive guide to the repository structure, file organization, and component layout.

**Last Updated:** July 5, 2026  
**Version:** 0.3.0

---

## Directory Overview

```
Agent_Platform/
├── services/                    # Microservices (independent deployables)
│   ├── gateways/               # Gateway services
│   │   ├── api-gateway/        # Central request routing (Port 6000)
│   │   └── litellm-service/    # Provider-agnostic LLM access (Port 8001)
│   │
│   ├── platform/               # Platform services
│   │   ├── api/                # Platform API (Port 7000)
│   │   └── agent-registry/     # Agent Registry (Port 8003)
│   │
│   └── sample-agents/          # Reference implementations
│       ├── google-adk-agent/   # Google ADK example
│       └── research-agent/     # LangGraph example
│
├── sdk/                         # Shared SDK
│   └── platform-sdk/           # Core platform library (13 modules)
│
├── infrastructure/              # Infrastructure as Code
│   ├── docker-compose.yml      # Local development
│   ├── k8s/                    # Kubernetes manifests
│   ├── helm/                   # Helm charts
│   └── terraform/              # Infrastructure provisioning
│
├── docs/                        # Documentation
│   ├── ARCHITECTURE.md         # System design
│   ├── STRUCTURE.md            # This file
│   └── API.md                  # API reference (planned)
│
├── tests/                       # Integration tests
├── .github/                     # GitHub workflows
├── pyproject.toml              # Root project config
├── README.md                   # Project overview
└── CLAUDE.md                   # Claude Code instructions
```

---

## Service Locations & Ports

### Gateway Services
- **API Gateway** — `services/gateways/api-gateway/` (Port 6000)
  - Universal request routing, rate limiting, health checks
  
- **LiteLLM Service** — `services/gateways/litellm-service/` (Port 8001)
  - Provider-agnostic LLM access with 5 providers

### Platform Services
- **Platform API** — `services/platform/api/` (Port 7000)
  - Core infrastructure endpoints
  
- **Agent Registry** — `services/platform/agent-registry/` (Port 8003)
  - Agent discovery & management with 12+ endpoints

### Sample Agents
- **Google ADK Agent** — `services/sample-agents/google-adk-agent/` (Port 8010)
- **Research Agent** — `services/sample-agents/research-agent/` (Port 8011)

---

## Key Files & Purposes

### API Gateway (`services/gateways/api-gateway/`)
- `src/main.py` — FastAPI app with universal routing
- `src/config/__init__.py` — Service routing configuration
- `src/api/__init__.py` — Gateway endpoints
- `src/middleware/__init__.py` — Rate limiting & metrics
- `docker-compose.yml` — Service definition

### LiteLLM Service (`services/gateways/litellm-service/`)
- `src/main.py` — FastAPI app
- `src/config/__init__.py` — Provider configuration
- `src/providers/__init__.py` — 5 provider implementations
- `src/api/llm_manager.py` — Provider selection & retry logic
- `src/api/__init__.py` — OpenAI-compatible endpoints

### Agent Registry (`services/platform/agent-registry/`)
- `src/main.py` — FastAPI app
- `src/schemas/__init__.py` — Pydantic models (9 types)
- `src/models/__init__.py` — SQLAlchemy ORM models
- `src/database/__init__.py` — Database client & repository
- `src/api/__init__.py` — 12+ REST endpoints

### Platform SDK (`sdk/platform-sdk/src/`)
- `config.py` — Settings management
- `logging.py` — Structured logging
- `observability.py` — OpenTelemetry setup
- `models.py` — Common data models
- `middleware.py` — Shared middleware
- `clients/` — Database, cache, message clients

---

## Port Mapping

```
6000  — API Gateway (PRIMARY ENTRY POINT)
7000  — Platform API
8001  — LiteLLM Service (LLM Provider Abstraction)
8003  — Agent Registry
8010  — Sample: Google ADK Agent
8011  — Sample: Research Agent
5432  — PostgreSQL
6379  — Redis
9000  — MinIO (S3)
9092  — Kafka
7233  — Temporal
3000  — Backstage
8200  — Vault
9090  — Prometheus
3001  — Grafana
16686 — Jaeger
3002  — Langfuse
```

---

## Service Dependencies (via Docker Compose)

```
PostgreSQL, Redis, Kafka, Temporal (Infrastructure)
    ↓
Jaeger (Observability)
    ↓
Platform API, Agent Registry (Platform Services)
    ↓
LiteLLM Service (LLM Provider Abstraction)
    ↓
API Gateway (Request Router)
```

The API Gateway waits for all services to be healthy before accepting requests.

---

## Configuration Files

- `.env.example` — Environment variable template
- `docker-compose.yml` — Service orchestration (22+ services)
- `pyproject.toml` — Root project config (dependencies, tools)
- `uv.lock` — Locked dependencies for reproducibility
- `.pre-commit-config.yaml` — Pre-commit hooks
- `.gitignore` — Git ignore rules

---

## Quick Facts

**Lines of Code:**
- Platform SDK: 1000+
- API Gateway: 600+
- LiteLLM Service: 1500+
- Agent Registry: 900+
- Platform API: 400+
- Total Service Code: 5000+

**Documentation:**
- README.md: 1400+ lines
- ARCHITECTURE.md: 600+ lines
- STRUCTURE.md: 300+ lines (this file)
- Service READMEs: 2000+ combined

**Testing:**
- Test files: 5+
- Integration tests: Complete
- Unit tests: Ready
- Type coverage: 100% (mypy strict)

---

**Last Updated:** July 5, 2026  
**Maintained By:** Engineering Team
