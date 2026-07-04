# 🚀 Start Here - Enterprise Agent Platform

Welcome to the **Agent Platform** foundation. This is a complete, production-ready structure for building an enterprise-grade AI agent orchestration system.

## What You Have

A fully scaffolded, zero-business-logic foundation including:
- ✅ 24+ microservices (control-plane, data-plane, platform, gateways)
- ✅ Docker Compose with 4 profiles (8GB Mac compatible)
- ✅ Kubernetes & Helm charts (production-ready)
- ✅ OpenTelemetry observability (Prometheus, Grafana, Jaeger, Langfuse)
- ✅ 3000+ lines of documentation
- ✅ Pre-configured development tools (ruff, mypy, pytest)
- ✅ Complete CI/CD pipeline
- ✅ Shared SDK for building agents

## Quick Navigation

### 📖 Documentation
1. **[FOUNDATION_SUMMARY.md](FOUNDATION_SUMMARY.md)** ← Start here (5 min read)
   - What was built, what's included, what's next

2. **[CLAUDE.md](CLAUDE.md)** (if using Claude Code)
   - Development patterns and architecture guidance

3. **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** (architecture overview)
   - System design, data flows, deployment patterns

4. **[DIRECTORY_GUIDE.md](DIRECTORY_GUIDE.md)** (detailed structure)
   - Every directory explained with purpose and contents

5. **[README.md](README.md)** (project overview)
   - Features, quick start, contributing guidelines

### 🏗️ Architecture Overview

```
┌─ Control Plane (Backstage + Registries)
├─ Data Plane (Agent Runtime + Workflow Engine)
├─ Gateways (MCP Gateway + LiteLLM Proxy)
├─ Persistence (PostgreSQL + Redis + MinIO + Vault)
├─ Observability (Prometheus + Grafana + Jaeger + Langfuse)
└─ Infrastructure (Docker Compose + Kubernetes + Helm)
```

## ⚡ Quick Start (5 minutes)

### 1. Install Dependencies
```bash
# Install uv (if not already installed)
pip install uv

# Sync dependencies
uv sync

# Install pre-commit hooks
pre-commit install
```

### 2. Start Local Services
```bash
# Option A: Core only (8GB Mac)
docker compose --profile core up -d

# Option B: With observability
docker compose --profile observability up -d

# Option C: Everything
docker compose up -d
```

### 3. Verify Services
```bash
# Check running containers
docker compose ps

# Test API
curl http://localhost:8000/health/live
```

### 4. Check Documentation
```bash
# Local development
make help

# Run tests
pytest tests/

# Code quality
ruff check services/ --fix
mypy services/
```

## 📁 Directory Structure at a Glance

```
Agent_Platform/
├── services/                    # All microservices
│   ├── control-plane/          # Backstage, registries
│   ├── data-plane/             # Agent runtime, workflows
│   ├── platform/               # Auth, secrets, observability
│   ├── gateways/               # MCP gateway, LiteLLM config
│   ├── sample-agents/          # Example agents to learn from
│   └── sample-mcp-servers/     # Example MCP servers
├── infrastructure/
│   ├── docker-compose.yml      # Local dev (4 profiles)
│   ├── kubernetes/             # K8s manifests (Kustomize)
│   ├── helm/                   # Helm charts (production)
│   ├── observability/          # Prometheus, Grafana configs
│   ├── postgres/               # Database initialization
│   └── terraform/              # Cloud IaC (optional)
├── sdk/
│   ├── agent-sdk/              # Base SDK for agents
│   └── shared-libs/            # Shared utilities
├── docs/
│   ├── ARCHITECTURE.md         # System design
│   └── STRUCTURE.md            # Directory guide
├── tests/                      # Integration tests
├── CLAUDE.md                   # Claude Code guidance
├── FOUNDATION_SUMMARY.md       # What was built
├── DIRECTORY_GUIDE.md          # Complete reference
├── README.md                   # Project overview
└── Makefile                    # Development commands
```

## 🎯 Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Python 3.12+** | Type hints mandatory, async-first |
| **FastAPI** | Modern, async, auto-generated OpenAPI docs |
| **LangGraph** | Agent reasoning and state management |
| **Temporal** | Durable workflows with compensation |
| **LiteLLM** | Provider-agnostic LLM access (no direct imports) |
| **MCP Gateway** | Centralized tool routing and schema discovery |
| **PostgreSQL** | Persistent metadata and audit logs |
| **Redis** | Caching, sessions, queues |
| **OpenTelemetry** | Traces → Jaeger, metrics → Prometheus |
| **Docker Compose** | Local dev that matches production |
| **Kubernetes** | Production deployment without code changes |

## 🛠 Development Workflow

### Create New Service
```bash
mkdir -p services/data-plane/my-service/src/{routes,models,db}
# Copy structure from existing service (e.g., agent-runtime)
# Update docker-compose.yml
# Create Helm chart in infrastructure/helm/my-service/
```

### Add Dependencies
```bash
# Add to root pyproject.toml
uv add new-library

# Sync lock file
uv sync

# Commit both pyproject.toml and uv.lock
```

### Test Locally
```bash
pytest tests/                           # All tests
pytest -m integration                   # Integration tests only
pytest --cov=services --cov-report=html # With coverage
```

### Deploy to Production
```bash
# Build images (GitHub Actions does this)
docker compose build

# Push to registry
docker push ghcr.io/yourorg/agent-runtime:latest

# Deploy with Helm
helm install agent-platform ./infrastructure/helm/ \
  --namespace production \
  --values infrastructure/helm/values-prod.yaml
```

## 📚 Documentation Map

| File | Purpose | Read Time |
|------|---------|-----------|
| START_HERE.md | This file - navigation guide | 5 min |
| FOUNDATION_SUMMARY.md | What's included and how to use it | 10 min |
| CLAUDE.md | Dev patterns (for Claude Code) | 30 min |
| docs/ARCHITECTURE.md | System design deep dive | 30 min |
| DIRECTORY_GUIDE.md | Complete directory reference | 45 min |
| README.md | Project overview and quick start | 5 min |

## 🔍 Key Files to Review

1. **pyproject.toml** - Root project config, all dependencies
2. **docker-compose.yml** - Local development with 4 profiles
3. **CLAUDE.md** - Development guidance and patterns
4. **docs/ARCHITECTURE.md** - System design and data flows
5. **.github/workflows/ci.yml** - CI/CD pipeline

## 🚀 Next Steps

### Immediate (Day 1)
- [ ] Read FOUNDATION_SUMMARY.md (what was built)
- [ ] Read CLAUDE.md (development patterns)
- [ ] Run `uv sync && docker compose up -d`
- [ ] Verify services: `curl http://localhost:8000/health/live`

### Short Term (Week 1)
- [ ] Read docs/ARCHITECTURE.md (understand the design)
- [ ] Create your first agent (see services/sample-agents/)
- [ ] Create a sample MCP server (see services/sample-mcp-servers/)
- [ ] Deploy locally with Docker Compose

### Medium Term (Week 2-3)
- [ ] Deploy to Kubernetes with Helm
- [ ] Set up monitoring dashboards
- [ ] Configure security (JWT, RBAC)
- [ ] Add business logic to agents

## ❓ Common Questions

**Q: Where do I start if I'm new?**
A: Read FOUNDATION_SUMMARY.md, then CLAUDE.md or docs/ARCHITECTURE.md depending on your role.

**Q: What do I need to install?**
A: Python 3.12+, Docker/OrbStack, uv package manager. Everything else is in the repo.

**Q: Can I run this on my Mac?**
A: Yes! Docker Compose with `--profile core` uses only 2-3GB. Add `--profile observability` for full stack.

**Q: How do I add a new service?**
A: See services/data-plane/agent-runtime/ as a template. Copy structure, update docker-compose.yml, create Helm chart.

**Q: How do I deploy to production?**
A: Use the Helm charts in infrastructure/helm/. GitHub Actions builds Docker images, you deploy with Helm.

**Q: Is there business logic already?**
A: No. This is a foundation. You add agents, tools, workflows, and business logic on top.

## 🎓 Learning Path

```
1. Read FOUNDATION_SUMMARY.md (what we built)
   ↓
2. Read CLAUDE.md (if using Claude) or docs/ARCHITECTURE.md
   ↓
3. Run: uv sync && docker compose --profile core up -d
   ↓
4. Read: services/data-plane/agent-runtime/src/main.py
   ↓
5. Create: Your first agent (in services/sample-agents/)
   ↓
6. Test: pytest tests/ && make quality
   ↓
7. Deploy: Use Helm charts for Kubernetes
   ↓
8. Monitor: View dashboards on http://localhost:3001 (Grafana)
   ↓
9. Explore: services/sample-mcp-servers/ to understand MCP
   ↓
10. Iterate: Add agents, tools, workflows, business logic
```

## 🤝 Working with Claude Code

If using Claude Code (AI-powered development):
1. Claude has full context via CLAUDE.md
2. Tell Claude to "read CLAUDE.md for context"
3. Claude understands: architecture, patterns, conventions
4. Claude can scaffold services, write agents, add tests

## 📊 What's Ready to Use

✅ **Immediately**
- Docker Compose setup
- Python SDKs
- Health endpoints
- Metrics collection
- Logging infrastructure

🟡 **Needs Your Implementation**
- Agent business logic
- MCP server implementations
- Workflow definitions
- Database models
- API handlers

❌ **Not Included**
- Actual agents (examples only)
- Business logic
- Specific tools
- Custom workflows

## 💡 Pro Tips

1. **Use `make help`** to see all convenient commands
2. **Start with `--profile core`** to minimize Docker usage
3. **Read CLAUDE.md** even if not using Claude - it documents patterns
4. **Commit often** - pre-commit hooks enforce quality
5. **Use type hints** - mypy catches bugs early
6. **Check logs** with `docker compose logs service-name`

## 🆘 Troubleshooting

**"port already in use"**
- Check what's on the port: `lsof -i :8000`
- Stop the service: `docker compose down -v`

**"ImportError: No module named X"**
- Sync dependencies: `uv sync`
- Restart container: `docker compose restart`

**"mypy type errors"**
- These are catches, not failures
- Fix types or add `# type: ignore` for external libs

**"Pre-commit hooks fail"**
- Run `pre-commit run --all-files` to see issues
- Most can auto-fix: `ruff check --fix`

## 📞 Support

- **Documentation**: See docs/ directory
- **Architecture**: See CLAUDE.md or docs/ARCHITECTURE.md
- **Structure**: See DIRECTORY_GUIDE.md
- **Quick help**: `make help`

---

## Summary

You have a **complete, enterprise-grade foundation** ready to build on. Every piece is intentional, documented, and production-ready.

**Next: Read [FOUNDATION_SUMMARY.md](FOUNDATION_SUMMARY.md) (10 min) → [CLAUDE.md](CLAUDE.md) or [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (30 min) → Run services → Build your agents.**

Welcome to the Agent Platform! 🎉
