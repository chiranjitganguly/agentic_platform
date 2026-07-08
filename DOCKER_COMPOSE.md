# Docker Compose Stack - Production-Quality Local Development

Complete Docker Compose configuration for Agent Platform running on 8GB Apple Silicon Mac with OrbStack.

For the repository's directory layout and which service lives where, see
[docs/STRUCTURE.md](docs/STRUCTURE.md) — this file covers Compose profiles,
resource budgets, and day-to-day operational commands only.

**Note:** the `mcp-gateway` referenced throughout this file is
`services/control-plane/mcp-gateway`, the lightweight local-dev MCP Gateway.
Production deployments use Kuadrant MCP Gateway via Helm instead — see
`docs/STRUCTURE.md`'s "MCP Gateway" section.

## Overview

The stack is organized into 4 profiles for flexible deployment:

- **core** — PostgreSQL (with pgvector), Redis, MinIO
- **platform** — + Kafka (KRaft), Temporal, Vault, Backstage
- **observability** — + Prometheus, Grafana, Jaeger, Langfuse
- **gateways** — + LiteLLM Proxy, MCP Gateway, Sample Agents

## Quick Start

### Prerequisites

- **OrbStack** (optimized for Apple Silicon)
  - Download: https://orbstack.dev
  - Install and launch
  - Configure Docker socket path

- **Docker Compose** (v2+)
  ```bash
  docker compose --version
  ```

- **8GB RAM minimum** (recommended with OrbStack resource limits)

### Setup

1. **Clone repository**
   ```bash
   cd Agent_Platform
   ```

2. **Create environment file**
   ```bash
   cp .env.example .env
   # Edit .env if needed
   ```

3. **Start core infrastructure** (requires ~2GB RAM)
   ```bash
   docker compose --profile core up -d
   
   # Wait for services to be healthy
   docker compose ps
   ```

4. **Verify core services**
   ```bash
   # PostgreSQL
   psql -h localhost -U agent_user -d agent_platform
   
   # Redis
   redis-cli -a dev-password ping
   
   # MinIO
   curl http://localhost:9001
   ```

## Service Architecture

### Core Profile (`~2GB`)

```
postgres:5432     - PostgreSQL 16 (Alpine) with pgvector
redis:6379        - Redis 7 (Alpine) with LRU eviction
minio:9000/9001   - MinIO S3 storage
```

**Memory Usage:**
- PostgreSQL: ~300MB
- Redis: ~256MB (maxmemory=512mb)
- MinIO: ~200MB
- **Total: ~756MB**

### Platform Profile (`+2GB`)

```
kafka:9092           - Kafka 7.5 (KRaft mode, no Zookeeper)
temporal:7233        - Temporal Server (workflow orchestration)
temporal-ui:8080     - Temporal Web UI
vault:8200           - HashiCorp Vault (secrets management)
backstage:3000       - Backstage (developer portal)
platform-api:7000    - Platform API Service
agent-registry:8003  - Agent Registry Service
```

**Memory Usage:**
- Kafka: ~512MB
- Temporal: ~1024MB
- Vault: ~128MB
- Backstage: ~512MB
- Platform API: ~200MB
- Agent Registry: ~200MB
- **Total: ~2.6GB**

### Observability Profile (`+1.5GB`)

```
prometheus:9090   - Prometheus metrics server
grafana:3001      - Grafana dashboards
jaeger:16686      - Jaeger UI (tracing)
langfuse:3002     - Langfuse (LLM monitoring)
```

**Memory Usage:**
- Prometheus: ~256MB
- Grafana: ~256MB
- Jaeger: ~512MB
- Langfuse: ~512MB
- **Total: ~1.5GB**

### Gateways Profile (`+2GB`)

```
litellm-service:8001    - LiteLLM service (provider-agnostic LLM gateway)
mcp-gateway:8002        - MCP Gateway (tool invocation)
agent-registry:8003     - Agent discovery registry (built-in)
agent-runtime:8005      - Agent execution service
workflow-engine:8006    - Temporal workflow execution (host 8006 -> container 8004)
mcp-registry:8004       - MCP server registry
google-adk-agent:8010   - Sample Google ADK agent
research-agent:8011     - Sample LangGraph agent
```

**Memory Usage:**
- LiteLLM Service: ~512MB
- MCP Gateway: ~256MB
- Agent Registry: ~200MB
- Agent Runtime: ~256MB
- Workflow Engine: ~256MB
- MCP Registry: ~256MB
- Sample Agents: ~512MB
- **Total: ~2.2GB**

### Total Resource Usage

| Profile | Services | Memory | Time to Start |
|---------|----------|--------|---|
| core | 3 | ~750MB | 30s |
| core + platform | 10 | ~3.4GB | 60s |
| all | 22+ | ~6-7GB | 120s |

**Fits comfortably on 8GB with OrbStack.**

## Usage Examples

### Development - Core Only

For lightweight development without observability:

```bash
docker compose --profile core up -d

# Services available
psql -h localhost -U agent_user -d agent_platform
redis-cli -a dev-password
curl http://localhost:9000
```

### Development - With Observability

For full monitoring and tracing:

```bash
docker compose --profile core --profile observability up -d

# Access UIs
open http://localhost:3001        # Grafana
open http://localhost:16686       # Jaeger
open http://localhost:9090        # Prometheus
```

### Full Stack - With Sample Agents

For complete testing environment:

```bash
docker compose --profile gateways up -d

# Test agents
curl -X POST http://localhost:8010/invoke \
  -H "Content-Type: application/json" \
  -d '{"query": "Hello", "session_id": "test"}'

# Access control plane
open http://localhost:3000        # Backstage
open http://localhost:8003        # Agent Registry
open http://localhost:8004        # MCP Registry
```

### Selective Services

Start only specific services:

```bash
# Just PostgreSQL and Redis
docker compose up postgres redis -d

# PostgreSQL and Jaeger for tracing
docker compose up postgres jaeger -d

# Custom combination
docker compose up postgres kafka temporal -d
```

## Service Details

### Agent Registry

- **Image:** `services/control-plane/agent-registry:latest` (built from Dockerfile)
- **Port:** 8003
- **Language:** Python 3.11 with FastAPI
- **Database:** PostgreSQL (agent_platform database)
- **Dependencies:** Jaeger for tracing

**Features:**
- Agent registration and discovery
- Full-text search with multi-filtering
- Version management
- Health status tracking
- Ownership tracking with team support
- Tag-based organization

**Health Check:**
```bash
curl http://localhost:8003/health/live
curl http://localhost:8003/api/v1/status/info
```

**Endpoints:**
- `POST /api/v1/agents` — Register agent
- `GET /api/v1/discover/{id}` — Discover by ID
- `GET /api/v1/discover/by-name/{name}` — Discover by name
- `POST /api/v1/search` — Advanced search
- `GET /api/v1/search/by-tag/{tag}` — Search by tag
- `GET /api/v1/search/by-capability/{capability}` — Search by capability
- `POST /api/v1/agents/{id}/versions` — Publish version
- `PATCH /api/v1/agents/{id}/health` — Update health status
- `PATCH /api/v1/agents/{id}` — Update metadata
- `GET /metrics` — Prometheus metrics

**Documentation:**
```bash
open http://localhost:8003/docs
```

### PostgreSQL (pgvector)

- **Image:** `pgvector/pgvector:pg16-alpine`
- **Port:** 5432
- **User:** agent_user (password: dev-password)
- **Databases:** agent_platform, backstage, temporal, litellm, langfuse
- **Extensions:** pgvector (for embeddings)
- **Volume:** `postgres_data` (persistent)

**Connection:**
```bash
# Connect to default database
psql -h localhost -U agent_user -d agent_platform

# List databases
\l

# List tables
\dt
```

### Redis

- **Image:** `redis:7-alpine`
- **Port:** 6379
- **Password:** dev-password
- **Max Memory:** 512MB with LRU eviction
- **Volume:** `redis_data` (persistent with AOF)

**Commands:**
```bash
redis-cli -a dev-password INFO
redis-cli -a dev-password MEMORY STATS
redis-cli -a dev-password DBSIZE
```

### Kafka (KRaft Mode)

- **Image:** `confluentinc/cp-kafka:7.5-alpine`
- **Ports:** 9092 (external), 29092 (internal)
- **Mode:** KRaft (no Zookeeper needed)
- **Partitions:** 3 default
- **Replication:** 1 (single broker)
- **Volume:** `kafka_data` (persistent)

**Usage:**
```bash
# Create topic
docker exec agent-platform-kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --create --topic events --partitions 3

# List topics
docker exec agent-platform-kafka kafka-topics \
  --bootstrap-server localhost:9092 --list

# Produce message
docker exec -it agent-platform-kafka kafka-console-producer \
  --broker-list localhost:9092 --topic events

# Consume messages
docker exec agent-platform-kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 --topic events --from-beginning
```

### Temporal

- **Image:** `temporalio/auto-setup:latest`
- **Ports:** 7233 (service), 9081 (metrics), 8080 (UI)
- **Database:** PostgreSQL (temporal database)
- **Namespace:** default
- **Volume:** Config mounted from `infrastructure/temporal/`

**Usage:**
```bash
# Check if Temporal is running
tctl workflow list

# Submit workflow
tctl workflow run --type MyWorkflow --input '{"key": "value"}'

# View workflow
open http://localhost:8080

# Check service health
curl http://localhost:9081/metrics
```

### Prometheus

- **Image:** `prom/prometheus:alpine`
- **Port:** 9090
- **Config:** `infrastructure/observability/prometheus.yml`
- **Storage:** 7 days retention
- **Scrape Interval:** 15s

**Access:**
```bash
open http://localhost:9090

# Query examples
http://localhost:9090/api/v1/query?query=up
http://localhost:9090/api/v1/query?query=agent_invocations_total
```

### Grafana

- **Image:** `grafana/grafana:alpine`
- **Port:** 3001
- **Admin Password:** admin (change in .env)
- **Datasource:** Prometheus (auto-configured)

**Access:**
```bash
open http://localhost:3001
# Username: admin
# Password: admin
```

### Jaeger

- **Image:** `jaegertracing/all-in-one:latest`
- **Ports:** 
  - 16686 (UI)
  - 4317 (OTLP)
  - 6831 (UDP agent)
- **Memory:** Limited to 10,000 traces
- **Sampling:** All traces (100%)

**Access:**
```bash
open http://localhost:16686

# Send trace
curl -X POST http://localhost:14268/api/traces \
  -H "Content-Type: application/json" \
  -d '{...}'
```

### LiteLLM Proxy

- **Image:** `ghcr.io/berriai/litellm:main`
- **Ports:** 8001 (API), 4000 (admin)
- **Database:** PostgreSQL (litellm database)
- **Cache:** Redis
- **Master Key:** sk-dev-key (change in .env)

**Usage:**
```bash
# Health check
curl http://localhost:8001/health

# OpenAI-compatible endpoint
curl -X POST http://localhost:8001/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer sk-dev-key" \
  -d '{
    "model": "gpt-3.5-turbo",
    "messages": [{"role": "user", "content": "Hello"}]
  }'

# Check models
curl http://localhost:8001/models \
  -H "Authorization: Bearer sk-dev-key"
```

### Sample Agents

**Google ADK Agent:**
- Port: 8010
- Pattern: Session-based conversations
- Features: Multi-turn context, history tracking

```bash
curl -X POST http://localhost:8010/invoke \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is AI?",
    "session_id": "session-1"
  }'
```

**Research Agent:**
- Port: 8011
- Pattern: LangGraph multi-step reasoning
- Features: Iterative research, web search, analysis

```bash
curl -X POST http://localhost:8011/invoke \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Research quantum computing",
    "max_iterations": 3
  }'
```

## Management Commands

### View Service Status

```bash
# All services
docker compose ps

# Just core
docker compose --profile core ps

# Specific service
docker compose ps postgres
```

### View Logs

```bash
# All services
docker compose logs -f

# Specific service
docker compose logs -f postgres
docker compose logs -f kafka
docker compose logs -f temporal

# Recent logs (last 50 lines)
docker compose logs --tail=50 jaeger
```

### Restart Services

```bash
# Restart one service
docker compose restart postgres

# Restart multiple services
docker compose restart postgres redis kafka

# Restart all running services
docker compose restart
```

### Stop Services

```bash
# Stop (containers still exist, can restart)
docker compose stop

# Stop specific services
docker compose stop postgres redis

# Remove containers (but keep volumes)
docker compose down

# Remove everything including volumes
docker compose down -v
```

### Clean Up

```bash
# Remove all containers and networks (keep volumes)
docker compose down

# Remove everything including volumes
docker compose down -v

# Prune unused Docker resources
docker system prune -a

# Remove specific volume
docker volume rm agent-platform_postgres_data
```

## Performance Tuning for 8GB Mac

### Monitor Resource Usage

```bash
# Docker resource usage
docker stats

# OrbStack resource monitor
# Open OrbStack app → Settings → Resources
```

### Optimize Memory

1. **Disable unused profiles**
   ```bash
   # Only run core and observability
   docker compose --profile core --profile observability up -d
   ```

2. **Reduce service count**
   ```bash
   # Start only essential services
   docker compose up postgres redis kafka -d
   ```

3. **Adjust Kafka heap**
   Edit `docker-compose.yml`:
   ```yaml
   KAFKA_HEAP_OPTS: "-Xms128M -Xmx256M"
   ```

4. **Adjust Temporal heap**
   Add to Temporal environment:
   ```yaml
   JAVA_OPTS: "-Xms256M -Xmx512M"
   ```

5. **Enable OrbStack resource limits**
   - Open OrbStack app
   - Settings → Resources
   - Set memory limit to 6GB (leave 2GB for Mac)

### Network Optimization

If using OrbStack on limited bandwidth:

```yaml
services:
  postgres:
    networks:
      - agent-network
    # Use bridge network (faster than other modes)
```

## Troubleshooting

### Services won't start

```bash
# Check Docker daemon
docker ps

# Check logs
docker compose logs --tail=100

# Check disk space
docker system df
```

### OrbStack performance issues

- Check OrbStack resource allocation
- Stop unused services: `docker compose down`
- Restart OrbStack app
- Check CPU usage: `docker stats`

### PostgreSQL slow queries

```bash
# Check active queries
SELECT * FROM pg_stat_activity;

# Check slow query log (enable in init.sql)
# SELECT * FROM pg_stat_statements;
```

### Kafka not available

```bash
# Check Kafka health
docker exec agent-platform-kafka \
  kafka-broker-api-versions.sh \
  --bootstrap-server=localhost:9092

# Check logs
docker logs agent-platform-kafka | tail -50
```

### Temporal not responding

```bash
# Check Temporal health
curl http://localhost:9081/health

# Check temporal database
docker compose exec postgres psql \
  -U agent_user -d temporal \
  -c "SELECT COUNT(*) FROM namespaces;"
```

## Production Notes

This Docker Compose is optimized for **local development**, not production.

For production:

1. Use managed services (RDS, ElastiCache, etc.)
2. Deploy with Kubernetes (Helm charts in `infrastructure/helm/`)
3. Enable TLS/HTTPS
4. Set strong passwords
5. Configure proper resource limits
6. Set up monitoring and alerting
7. Configure backups and disaster recovery
8. Use external secret management (Vault, AWS Secrets Manager)

## References

- [OrbStack Documentation](https://orbstack.dev/docs)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [PostgreSQL + pgvector](https://github.com/pgvector/pgvector)
- [Kafka KRaft Mode](https://kafka.apache.org/documentation/#kraft)
- [Temporal Docs](https://docs.temporal.io/)
- [Prometheus Docs](https://prometheus.io/docs/)
- [Grafana Docs](https://grafana.com/docs/)
- [Jaeger Docs](https://www.jaegertracing.io/docs/)

## Support

For issues or questions:

1. Check service logs: `docker compose logs`
2. Review README and documentation
3. Verify `.env` configuration
4. Check resource usage: `docker stats`
5. Search GitHub issues

---

**Happy developing! 🚀**
