# Agent Platform

Enterprise-grade, open-source, Kubernetes-ready AI Agent Platform for hosting, orchestrating, discovering, securing, and observing AI agents.

## Features

- **Multi-agent orchestration** using LangGraph and Temporal
- **Provider-agnostic LLM access** via LiteLLM
- **Tool management** through MCP (Model Context Protocol) Gateway
- **Full observability** with OpenTelemetry, Prometheus, Grafana, and Jaeger
- **Production-ready** security with JWT, RBAC, and Vault integration
- **Kubernetes-native** with Helm charts and manifests
- **Local development** with Docker Compose on 8GB Macs
- **Backstage integration** as control plane

## Quick Start

### Prerequisites

- Python 3.11+
- Docker & OrbStack (or Docker Desktop)
- uv package manager

### Local Development

```bash
# Clone and setup
git clone <repository>
cd Agent_Platform
uv sync

# Start core services (PostgreSQL, Redis, MinIO)
docker compose --profile core up -d

# Start with observability stack
docker compose --profile observability up -d

# Start all services including gateways
docker compose up -d

# Services available at:
# - API: http://localhost:8000
# - Backstage: http://localhost:3000
# - Grafana: http://localhost:3001
# - Jaeger: http://localhost:16686
# - Prometheus: http://localhost:9090
```

### Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=services

# Watch mode
ptw
```

### Code Quality

```bash
# Lint and format
ruff check services/ --fix
ruff format services/

# Type checking
mypy services/

# Pre-commit hooks
pre-commit run --all-files
```

## Project Structure

```
Agent_Platform/
├── services/
│   ├── control-plane/          # Backstage, registries
│   ├── data-plane/             # Agent runtime, workflow engine
│   ├── platform/               # Auth, secrets, observability
│   ├── gateways/               # LiteLLM proxy, MCP gateway
│   └── sample-agents/          # Reference implementations
├── infrastructure/
│   ├── docker-compose.yml      # Local dev setup
│   ├── kubernetes/             # K8s manifests
│   ├── helm/                   # Helm charts
│   └── observability/          # Prometheus, Grafana configs
├── sdk/
│   ├── agent-sdk/              # Base SDK for agents
│   └── shared-libs/            # Shared utilities
├── docs/                       # Architecture docs
└── tests/                      # Integration tests
```

## Architecture

### Control Plane
- **Backstage**: Developer portal and plugin ecosystem
- **Agent Registry**: Discover and manage agents
- **MCP Registry**: Discover and manage MCP tools
- **Workflow Registry**: Monitor Temporal workflows

### Data Plane
- **Agent Runtime**: Host and execute agents
- **Workflow Engine**: Temporal workflow orchestration
- **MCP Gateway**: Route tool invocations
- **LiteLLM Proxy**: Central LLM access point

### Core Services
- **PostgreSQL**: Persistence for metadata and audit
- **Redis**: Caching and session state
- **MinIO**: Object storage
- **Kafka**: Durable event streaming (optional)

### Observability
- **Prometheus**: Metrics collection
- **Grafana**: Metrics visualization
- **Jaeger**: Distributed tracing
- **Langfuse**: LLM observability

## Key Principles

- ✅ Python 3.11+ with type hints
- ✅ AsyncIO-first design
- ✅ Provider-agnostic (LiteLLM only)
- ✅ OpenTelemetry everywhere
- ✅ Twelve-Factor App compliance
- ✅ API-first with FastAPI
- ✅ Modular monorepo architecture
- ✅ Infrastructure as Code

## Development

### Adding a New Agent

See `CLAUDE.md` for detailed guidance on creating agents.

```bash
mkdir -p services/sample-agents/my-agent/src
# ... implement LangGraph agent
# ... add to docker-compose.yml
# ... create Helm chart
```

### Adding a New MCP Server

```bash
mkdir -p services/sample-mcp-servers/my-tool/src
# ... implement MCP server
# ... register in MCP Registry
```

### Deployment

```bash
# Build images
docker compose build

# Deploy to Kubernetes
helm install agent-platform ./infrastructure/helm/ \
  --namespace production \
  --values infrastructure/helm/values-production.yaml
```

## Configuration

All services use environment variables for configuration. See `.env.example`:

```bash
cp .env.example .env
# Edit .env with your settings
docker compose up -d
```

## Testing Strategy

- **Unit Tests**: Fast, isolated, in-memory
- **Integration Tests**: Real services, Docker-based
- **E2E Tests**: Full stack, user workflows

```bash
pytest -m unit          # Unit tests only
pytest -m integration   # Integration tests
pytest -m "not slow"    # Skip slow tests
```

## Documentation

- [CLAUDE.md](CLAUDE.md) - Development guidance for Claude Code
- [Architecture](docs/ARCHITECTURE.md) - System design
- [API Reference](docs/API.md) - OpenAPI specifications
- [Deployment Guide](docs/DEPLOYMENT.md) - Production setup

## Contributing

1. Create a feature branch
2. Make changes and run tests
3. Commit with clear messages
4. Push and create a pull request
5. CI/CD validates everything

## License

Apache License 2.0

## Support

For issues and questions:
- GitHub Issues: Report bugs and request features
- GitHub Discussions: Ask questions and share ideas
- Email: chiranjitaws11@gmail.com
