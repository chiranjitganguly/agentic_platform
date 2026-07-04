# Platform API Service

Core API service for the Enterprise Agent Platform providing infrastructure endpoints, health checks, metrics, authentication, and observability.

## Overview

The Platform API Service is a **foundational service** that provides:

- **FastAPI** — High-performance HTTP framework with automatic OpenAPI documentation
- **Health Checks** — Kubernetes-ready liveness and readiness probes
- **Metrics** — Prometheus metrics for monitoring
- **Authentication** — JWT middleware via platform-sdk
- **Observability** — OpenTelemetry tracing and structured logging
- **Dependency Injection** — Clean FastAPI dependencies for testability
- **Error Handling** — Consistent error responses via middleware

This service has **no business logic** — it's a clean foundation for adding features.

## Quick Start

### Local Development

1. **Install dependencies**
   ```bash
   uv sync
   ```

2. **Run service**
   ```bash
   python -m uvicorn src.main:app --reload
   ```

3. **Access service**
   ```bash
   # API docs
   open http://localhost:8000/docs
   
   # Health check
   curl http://localhost:8000/health/live
   
   # Metrics
   curl http://localhost:8000/metrics
   
   # Service info
   curl http://localhost:8000/api/v1/status/info
   ```

### Docker

```bash
# Build image
docker build -t platform-api:latest .

# Run container
docker run -p 8000:8000 \
  -e LOG_LEVEL=INFO \
  -e OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317 \
  platform-api:latest

# Check health
docker exec <container> curl http://localhost:8000/health/live
```

## Architecture

### Endpoints

#### Health Checks
```
GET /health/live     - Liveness probe (service running?)
GET /health/ready    - Readiness probe (ready to accept traffic?)
```

#### Status
```
GET /status/info     - Service metadata
GET /status/ready-detailed - Detailed component status
```

#### Metrics
```
GET /metrics         - Prometheus metrics
```

#### Documentation
```
GET /docs            - Swagger UI
GET /redoc           - ReDoc
GET /openapi.json    - OpenAPI schema
```

#### Root
```
GET /                - Service information
```

### Code Structure

```
src/
├── __init__.py              - Package initialization
├── main.py                  - FastAPI application
├── models/
│   └── __init__.py          - Shared models (from platform-sdk)
├── middleware/
│   └── __init__.py          - Prometheus metrics middleware
├── dependencies/
│   └── __init__.py          - Dependency injection
└── api/
    ├── __init__.py          - Route aggregation
    ├── health.py            - Health check endpoints
    └── status.py            - Status endpoints
```

### Middleware Stack

Middleware executes in order:

```
error_handler_middleware
    ↓
correlation_id_middleware
    ↓
metrics_middleware
    ↓
[Route Handler]
```

**error_handler_middleware** — Catches exceptions, returns consistent error responses
**correlation_id_middleware** — Generates/extracts correlation IDs for tracing
**metrics_middleware** — Tracks request counts and duration

### Dependency Injection

Clean dependency management via FastAPI:

```python
from src.dependencies import RequestID, UserID

@router.get("/example")
async def example(
    request_id: RequestID,
    user_id: UserID,
) -> dict:
    # request_id automatically injected from headers
    # user_id automatically extracted from request state
    return {"request_id": request_id, "user_id": user_id}
```

### Observability

#### Logging

All logs are structured JSON via platform-sdk:

```bash
# Local development output
{"timestamp": "2024-07-04T12:00:00Z", "level": "INFO", "logger": "src.main", "event": "platform_api_startup"}
```

#### Tracing

Every endpoint creates a span:

```python
with tracer.start_as_current_span("operation_name"):
    # Code here is traced
    logger.info("event", detail="value")
```

#### Metrics

Prometheus metrics are auto-collected:

```
platform_api_requests_total{method="GET", endpoint="/health/live", status="200"}
platform_api_request_duration_seconds{method="GET", endpoint="/health/live"}
```

### Configuration

All configuration via environment variables (platform-sdk Settings):

```bash
LOG_LEVEL=INFO
ENVIRONMENT=development
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
JAEGER_AGENT_HOST=localhost
JAEGER_AGENT_PORT=6831
API_HOST=0.0.0.0
API_PORT=8000
API_WORKERS=4
```

See `platform-sdk` documentation for complete settings.

## Development

### Testing

```bash
# Run tests
pytest

# With coverage
pytest --cov=src

# Watch mode
ptw
```

### Type Checking

```bash
mypy src/
```

### Linting & Formatting

```bash
# Check
ruff check src/

# Format
ruff format src/

# Fix issues
ruff check src/ --fix
```

### Running with Hot Reload

```bash
python -m uvicorn src.main:app --reload --log-level debug
```

## Integration with Platform

### Docker Compose

Service is integrated in docker-compose.yml:

```yaml
platform-api:
  build:
    context: ./services/platform/api
  ports:
    - "8000:8000"
  environment:
    LOG_LEVEL: INFO
    OTEL_EXPORTER_OTLP_ENDPOINT: http://jaeger:4317
```

Start with:
```bash
docker compose --profile platform up -d
```

### Kubernetes

Helm chart in `infrastructure/helm/platform-api/`:

```bash
helm install platform-api ./infrastructure/helm/platform-api/
```

### Health Checks

Kubernetes probes:

```yaml
livenessProbe:
  httpGet:
    path: /health/live
    port: 8000
  initialDelaySeconds: 20
  periodSeconds: 10

readinessProbe:
  httpGet:
    path: /health/ready
    port: 8000
  initialDelaySeconds: 10
  periodSeconds: 5
```

## Metrics

### Request Metrics

Automatically tracked:

```
platform_api_requests_total - Counter
  labels: method, endpoint, status

platform_api_request_duration_seconds - Histogram
  labels: method, endpoint
```

View in Prometheus:

```
http://localhost:9090/graph?expr=platform_api_requests_total
```

Dashboard in Grafana:

```
http://localhost:3001
```

## Adding Features

### Adding New Endpoints

1. **Create endpoint file** in `src/api/`:

```python
# src/api/example.py
from fastapi import APIRouter
from platform_sdk import tracer, get_logger

logger = get_logger(__name__)
router = APIRouter()

@router.get("/example")
async def example() -> dict:
    with tracer.start_as_current_span("example_operation"):
        logger.info("example_endpoint")
        return {"message": "Hello"}
```

2. **Register in router** in `src/api/__init__.py`:

```python
from .example import router as example_router

router.include_router(example_router, prefix="/example", tags=["example"])
```

### Adding Dependencies

Dependencies are injected via FastAPI:

```python
# src/dependencies/__init__.py
from fastapi import Depends

async def get_database() -> Database:
    db = Database()
    await db.connect()
    try:
        yield db
    finally:
        await db.disconnect()

Database = Annotated[Database, Depends(get_database)]
```

Then use in handlers:

```python
@router.get("/data")
async def get_data(db: Database) -> dict:
    return await db.fetch_data()
```

### Adding Middleware

Custom middleware can be added in `src/main.py`:

```python
@app.middleware("http")
async def custom_middleware(request: Request, call_next):
    # Before request
    response = await call_next(request)
    # After request
    return response
```

## Production Deployment

### Environment Setup

For production, configure:

```bash
# Security
SECRET_KEY=<generate-strong-key>
ENVIRONMENT=production

# Logging
LOG_LEVEL=WARNING
LOG_FORMAT=json

# Observability
OTEL_SAMPLE_RATE=0.1  # Sample 10% of traces in production
JAEGER_AGENT_HOST=<jaeger-host>

# API
API_WORKERS=8  # Increase for production load
API_TIMEOUT=60
```

### Monitoring

Monitor these metrics:

```
platform_api_requests_total{status="500"}  - Error rate
platform_api_request_duration_seconds      - Latency
platform_api_requests_total{endpoint="/health/ready"}  - Health status
```

### Scaling

Service is stateless and can be scaled horizontally:

```bash
docker run -p 8001:8000 platform-api:latest  # Replica 1
docker run -p 8002:8000 platform-api:latest  # Replica 2
```

Use load balancer to distribute traffic.

## Troubleshooting

### Service won't start

Check logs:
```bash
docker logs <container>
# or
python -m uvicorn src.main:app --log-level debug
```

### Health check failing

```bash
curl -v http://localhost:8000/health/live
```

### High latency

Check metrics in Prometheus:
```
platform_api_request_duration_seconds{quantile="0.99"}
```

### Metrics not appearing

Verify Prometheus scraping:
```
http://localhost:9090/targets
```

## References

- [FastAPI Docs](https://fastapi.tiangolo.com/)
- [OpenAPI Specification](https://spec.openapis.org/oas/v3.0.3)
- [Prometheus Metrics](https://prometheus.io/docs/practices/instrumenting/)
- [OpenTelemetry Python](https://opentelemetry.io/docs/instrumentation/python/)
- [Platform SDK](../../../sdk/platform-sdk/README.md)

## Future Extensions

This service is ready to add:

- [ ] Database integration (PostgreSQL via SQLAlchemy)
- [ ] Redis caching
- [ ] Request authentication (JWT validation)
- [ ] Rate limiting
- [ ] API versioning
- [ ] GraphQL support
- [ ] WebSocket support
- [ ] Custom middleware
- [ ] Background tasks
- [ ] Streaming responses

Start by implementing database models and adding endpoints for your domain.
