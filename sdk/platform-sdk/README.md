# Platform SDK

Shared utilities and reusable modules for all Agent Platform services.

## Overview

The Platform SDK provides a comprehensive set of tools that every service in the Agent Platform can use:

- **Configuration**: Centralized Pydantic Settings with environment variable support
- **Logging**: Structured logging with structlog and JSON output
- **Observability**: OpenTelemetry integration with Jaeger and Prometheus
- **Clients**: Pre-configured async clients for all external services
- **Authentication**: JWT token management and middleware
- **Common Models**: Shared Pydantic models for API consistency
- **Middleware**: FastAPI middleware for auth, correlation IDs, and error handling
- **Exceptions**: Typed exception hierarchy with error codes
- **Utils**: Decorators for retry, tracing, and rate limiting

## Installation

```bash
# Add to your service's pyproject.toml
dependencies = [
    "platform-sdk @ file://./../../sdk/platform-sdk",
]

# Or install from package
pip install platform-sdk
```

## Quick Start

### Basic Setup

```python
from fastapi import FastAPI
from platform_sdk import (
    Settings,
    setup_logging,
    setup_observability,
    PostgreSQLPool,
    RedisClient,
    auth_middleware,
    correlation_id_middleware,
    error_handler_middleware,
)

# Load configuration
settings = Settings()

# Setup logging
setup_logging(settings.log_level, settings.log_format)

# Setup observability
setup_observability(settings)

# Create FastAPI app
app = FastAPI()

# Add middleware (in order)
app.add_middleware(error_handler_middleware)
app.add_middleware(correlation_id_middleware)
app.add_middleware(auth_middleware)

# Initialize clients
db = PostgreSQLPool(settings)
cache = RedisClient(settings)

@app.on_event("startup")
async def startup():
    await db.initialize()
    await cache.initialize()

@app.on_event("shutdown")
async def shutdown():
    await db.close()
    await cache.close()
```

### Using Clients

```python
from platform_sdk import (
    PostgreSQLPool,
    RedisClient,
    LiteLLMClient,
    KafkaClient,
    MinIOClient,
    TemporalClient,
)

# Database access
async for session in db.get_session():
    result = await session.execute("SELECT * FROM users")

# Caching
await cache.set("user:123", user_data, ttl=3600)
value = await cache.get("user:123")

# LLM calls
response = await llm.completion(
    model="gpt-4",
    messages=[{"role": "user", "content": "Hello"}],
)

# Event streaming
await kafka.publish("agent.events", {"type": "agent_created", "id": "123"})

# Object storage
await minio.upload_file("my-document", "/path/to/file.pdf")

# Workflow orchestration
result = await temporal.execute_workflow(MyWorkflow, input_data, workflow_id="wf-123")
```

### Authentication

```python
from platform_sdk import JWTManager, require_auth
from fastapi import Depends, Request

jwt_manager = JWTManager(settings)

# Create token
token = jwt_manager.create_access_token(subject="user:123", data={"role": "admin"})

# Use in route with middleware
@app.get("/protected")
async def protected_route(auth = Depends(require_auth)):
    user_id = auth.get("sub")
    return {"user_id": user_id}
```

### Observability

```python
from platform_sdk import tracer, get_logger

logger = get_logger(__name__)

@app.get("/data")
async def get_data():
    with tracer.start_as_current_span("fetch_data") as span:
        span.set_attribute("user.id", user_id)
        
        logger.info("fetching data", user_id=user_id)
        
        data = await fetch_data()
        
        logger.info("data fetched", count=len(data))
        
        return data
```

### Error Handling

```python
from platform_sdk import PlatformError, ValidationError, NotFoundError

@app.post("/users")
async def create_user(data: UserRequest):
    if not data.email:
        raise ValidationError("Email is required")
    
    existing = await find_user_by_email(data.email)
    if existing:
        raise ValidationError("User already exists")
    
    user = await db.create_user(data)
    return user

@app.get("/users/{user_id}")
async def get_user(user_id: str):
    user = await db.get_user(user_id)
    if not user:
        raise NotFoundError(f"User {user_id} not found")
    return user
```

### Decorators

```python
from platform_sdk import async_retry, async_trace, rate_limit

@async_retry(max_attempts=3, delay=1.0, backoff=2.0)
async def call_external_api():
    # Automatically retries with exponential backoff
    return await external_api.call()

@async_trace("process_batch")
async def process_batch(items):
    # Automatically traced and timed
    return [process(item) for item in items]

@rate_limit(calls=10, period=60.0)
async def expensive_operation():
    # Max 10 calls per 60 seconds
    return await do_work()
```

## Configuration

All configuration is loaded from environment variables or `.env` file:

```bash
# Application
APP_NAME=my-service
ENVIRONMENT=production
LOG_LEVEL=INFO

# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/db
DATABASE_POOL_SIZE=20

# Redis
REDIS_URL=redis://localhost:6379

# LLM
LITELLM_SERVICE_URL=http://localhost:8001

# Observability
OTEL_ENABLED=true
JAEGER_ENABLED=true
PROMETHEUS_ENABLED=true
```

See `src/config.py` for all available settings.

## Exception Types

- `PlatformError`: Base exception
- `ValidationError`: Input validation failed
- `NotFoundError`: Resource not found
- `AuthenticationError`: Authentication failed
- `AuthorizationError`: Insufficient permissions
- `InvalidRequestError`: Malformed request
- `ExternalServiceError`: External service failure
- `DatabaseError`: Database operation failed
- `CacheError`: Cache operation failed
- `ConfigurationError`: Invalid configuration

## Clients

### PostgreSQL

Async SQLAlchemy connection pool:

```python
pool = PostgreSQLPool(settings)
await pool.initialize()

async for session in pool.get_session():
    result = await session.execute(query)
```

### Redis

Async Redis client:

```python
cache = RedisClient(settings)
await cache.initialize()

await cache.set("key", "value", ttl=3600)
value = await cache.get("key")
```

### MinIO

S3-compatible object storage:

```python
storage = MinIOClient(settings)
await storage.initialize()

await storage.upload_file("object-name", "/path/to/file")
```

### Kafka

Event streaming:

```python
kafka = KafkaClient(settings)
await kafka.initialize()

await kafka.publish("topic", {"data": "value"})
```

### LiteLLM

Provider-agnostic LLM:

```python
llm = LiteLLMClient(settings)

response = await llm.completion(
    model="gpt-4",
    messages=[...],
)
```

### Temporal

Workflow orchestration:

```python
temporal = TemporalClient(settings)
await temporal.initialize()

result = await temporal.execute_workflow(
    MyWorkflow,
    input_data,
    workflow_id="wf-123",
)
```

## Middleware

Add to your FastAPI app:

```python
app.add_middleware(error_handler_middleware)
app.add_middleware(correlation_id_middleware)
app.add_middleware(auth_middleware)
```

- **error_handler_middleware**: Catches exceptions, returns consistent error responses
- **correlation_id_middleware**: Generates/extracts correlation IDs for tracing
- **auth_middleware**: Validates JWT tokens in Authorization header

## Models

Common Pydantic models:

- `AgentCard`: Agent metadata for discovery
- `HealthResponse`: Standard health check response
- `ErrorResponse`: Standard error response
- `PaginationMeta`: Pagination metadata
- `PaginatedResponse`: Paginated response wrapper
- `RequestContext`: HTTP request context
- `MessagePayload`: Event message payload

## Health Checks

All clients support `health_check()`:

```python
is_healthy = await db.health_check()
if not is_healthy:
    raise SystemError("Database unavailable")
```

## Testing

```bash
pytest tests/
```

## Contributing

The SDK should be updated when:
- Adding a new external service integration
- Standardizing error handling
- Adding observability support
- Creating new shared models

Always maintain backward compatibility. Deprecate before removing.

## Future Enhancements

- [ ] Circuit breaker pattern
- [ ] Request validation middleware
- [ ] RBAC middleware
- [ ] GraphQL client
- [ ] S3 client wrapper
- [ ] DynamoDB client
