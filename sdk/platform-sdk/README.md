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

# Event streaming (typed events; see "Kafka" section below for details)
await kafka.publish("agent.events", AgentLifecycleEvent(...), source="my-service")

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

Async event streaming (built on aiokafka), for durable events that must
survive outages per the Twelve-Factor / event-driven architecture principle.
Use only for durability-critical events; request/response calls should use
HTTP or JSON-RPC instead.

Publishing typed events:

```python
from platform_sdk import KafkaClient, AgentLifecycleEvent, AgentStatus

kafka = KafkaClient(settings)
await kafka.initialize()

await kafka.publish(
    "agent.events",
    AgentLifecycleEvent(
        agent_id="agent-123",
        agent_name="research-agent",
        status=AgentStatus.CREATED,
        owner_id="user-1",
    ),
    source="agent-registry",
)

await kafka.close()
```

Consuming events with automatic retries and dead-letter routing:

```python
from platform_sdk import EventEnvelope, RetryPolicy

async def handle_agent_event(payload: dict, envelope: EventEnvelope) -> None:
    event = AgentLifecycleEvent.model_validate(payload)
    # ... process event ...
    # Raising here triggers a retry (exponential backoff); once retries
    # are exhausted the message is published to "agent.events.dlq"
    # instead of blocking the partition.

consumer = kafka.consume(
    topics=["agent.events"],
    group_id="my-service-consumer",
    handler=handle_agent_event,
    retry_policy=RetryPolicy(max_retries=3, initial_delay_seconds=1.0),
)
await consumer.start()
```

Available event types (see `platform_sdk.events`): `AgentLifecycleEvent`,
`WorkflowStateChangedEvent`, `TaskCompletionEvent`, `AuditEvent`. All extend
`BaseEvent` and are published with an `EventEnvelope` (event ID, type,
source, timestamp, correlation ID, retry count) carried in Kafka message
headers. Failed messages that exhaust retries land on `{topic}.dlq` wrapped
in a `DeadLetterEvent` with the original topic, payload, and failure reason
preserved for replay.

Runnable examples: `sdk/platform-sdk/examples/kafka_producer_example.py` and
`kafka_consumer_example.py`.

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

## A2A (Agent2Agent) Protocol Support

Built on the official `a2a-sdk` package (pinned `<1.0.0`; the 1.x line
switched `AgentCard`/`Message`/`Task` etc. from Pydantic models to
protobuf-generated classes with a different API). Lets an agent expose
itself over the standard A2A protocol -- Agent Card discovery, JSON-RPC
request routing, streaming (SSE), authentication, and timeout handling
-- and lets any agent call any other A2A-compliant agent, on this
platform or elsewhere.

**Note:** `a2a.types.AgentCard` (the real A2A protocol type, used
below) is a different type from `platform_sdk.AgentCard` (this
platform's own Agent Registry card format, served at services' `GET
/card`). They serve different purposes and coexist on the same agent
without conflict -- see the comments in
`services/sample-agents/research-agent/src/main.py` for how both are
mounted on one FastAPI app.

### Server: exposing an agent over A2A

```python
from a2a.types import AgentCapabilities, AgentCard, AgentSkill, HTTPAuthSecurityScheme
from a2a.server.agent_execution.agent_executor import AgentExecutor
from platform_sdk import JWTManager, JWTCallContextBuilder, mount_a2a

class MyAgentExecutor(AgentExecutor):
    async def execute(self, context, event_queue):
        task = context.current_task or new_task(context.message)
        updater = TaskUpdater(event_queue, task.id, task.context_id)
        await updater.start_work()
        # TaskUpdater.new_agent_message() only *builds* a Message; pass
        # it to update_status()/complete(), don't await it directly.
        result_text = do_the_work(context.get_user_input())
        await updater.add_artifact(parts=[Part(root=TextPart(text=result_text))], name="result")
        await updater.complete()

    async def cancel(self, context, event_queue):
        raise ServerError(error=InternalError(message="Cancellation not supported"))

mount_a2a(
    app,  # an existing FastAPI app -- this adds routes, it doesn't replace the app
    agent_card=AgentCard(
        name="My Agent",
        description="...",
        url="http://my-agent:8000/",
        version="0.1.0",
        capabilities=AgentCapabilities(streaming=True),
        defaultInputModes=["text"],
        defaultOutputModes=["text"],
        skills=[AgentSkill(id="do-thing", name="Do Thing", description="...", tags=["demo"])],
        securitySchemes={"bearer": HTTPAuthSecurityScheme(scheme="bearer")},
        security=[{"bearer": []}],
    ),
    agent_executor=MyAgentExecutor(),
    context_builder=JWTCallContextBuilder(JWTManager(settings)),  # omit for unauthenticated (dev only)
)
```

This adds `GET /.well-known/agent.json` (always public -- discovery
precedes auth per the A2A spec) and `POST /` (JSON-RPC) to the app
without disturbing its existing routes.

### Client: calling another agent over A2A

```python
from platform_sdk import A2AAgentClient, build_authenticated_headers, JWTManager

headers = build_authenticated_headers(JWTManager(settings), subject="my-agent")

async with A2AAgentClient.discover("http://other-agent:8000", headers=headers) as client:
    print(client.agent_name, client.supports_streaming)

    # Non-streaming
    result = await client.send_text("do the thing", timeout_seconds=30.0)

    # Streaming (SSE)
    async for chunk in client.stream_text("do the thing", timeout_seconds=30.0):
        print(chunk)
```

Auth headers must be passed to `A2AAgentClient.discover()`, not as
per-call `http_kwargs` on individual send calls -- confirmed by testing
that per-call `http_kwargs` replace rather than merge with the
underlying `httpx.AsyncClient`'s configuration, so headers set only at
call time don't persist across a client's calls.

Errors are normalized to `A2ARemoteAgentTimeoutError` (exceeded the
timeout) and `A2ARemoteAgentUnavailableError` (connection failure, auth
rejection, or any other protocol-level error) -- both subclass
`A2ARemoteAgentError`.

### Authentication

Both directions use the platform's existing `JWTManager` (HS256, the
shared `SECRET_KEY`) rather than a separate A2A-specific scheme:
- **Inbound**: `JWTCallContextBuilder` verifies the `Authorization:
  Bearer <jwt>` header on every RPC call and raises `HTTPException(401)`
  for missing/invalid/expired tokens.
- **Outbound**: `build_authenticated_headers()` mints a token and
  returns it as a header dict for `A2AAgentClient.discover()`.

Every agent that calls or is called by another agent must share the
same `SECRET_KEY` (see `.env.example`).

### Two-agent demo

`services/sample-agents/research-agent/demo_a2a_two_agents.py`
demonstrates a real handoff: it discovers the Research Agent, asks it
to research a topic (streaming), then discovers the Google ADK Agent
and hands it the Research Agent's actual output for summarization
(also streaming) -- a genuine agent-to-agent call chain, not two
independent calls with a hardcoded string in between.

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
