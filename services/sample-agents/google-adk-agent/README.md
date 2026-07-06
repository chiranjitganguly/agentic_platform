# Google ADK Agent

Sample agent demonstrating integration with Google's Agent Development Kit (ADK).

## Overview

This agent showcases how to integrate Google ADK with the Agent Platform. It provides:
- Conversational interface using Google ADK
- Session management for multi-turn conversations
- Integration with LiteLLM for provider-agnostic LLM access
- Full observability with OpenTelemetry

## References

- [Google ADK Python](https://github.com/google/adk-python)
- [Google AI SDK](https://ai.google.dev/tutorials)

## Running Locally

### Prerequisites

```bash
python --version  # 3.11+
uv --version
```

### Setup

```bash
# Install dependencies
uv sync

# Set environment variables
export GOOGLE_API_KEY=your-api-key
export GOOGLE_PROJECT_ID=your-project-id

# Or copy from example
cp .env.example .env
# Edit .env with your credentials
```

### Start Service

```bash
# Development with reload
python -m uvicorn src.main:app --reload

# Or with Docker
docker build -t google-adk-agent:latest .
docker run -p 8000:8000 -e GOOGLE_API_KEY=your-key google-adk-agent:latest
```

## API Endpoints

### Health Checks

```bash
# Liveness
curl http://localhost:8000/health/live

# Readiness
curl http://localhost:8000/health/ready
```

### Agent Card

```bash
curl http://localhost:8000/card
```

### Invoke Agent

```bash
curl -X POST http://localhost:8000/invoke \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is quantum computing?",
    "context": "Explain in simple terms"
  }'
```

### Session Management

```bash
# Get session history
curl http://localhost:8000/sessions/{session_id}/history

# Clear session
curl -X DELETE http://localhost:8000/sessions/{session_id}
```

### Metrics

```bash
curl http://localhost:8000/metrics
```

### A2A (Agent2Agent) Protocol Endpoints

This agent is also discoverable and callable via the standard
[A2A protocol](../../../sdk/platform-sdk/README.md#a2a-agent2agent-protocol-support).
A2A's `context_id` maps to this agent's own `session_id`, so a sequence
of A2A calls sharing a `context_id` continues the same conversation
(see `src/a2a_executor.py`).

```bash
# Discovery (always public, no auth required)
curl http://localhost:8000/.well-known/agent.json

# Invocation requires a bearer token signed with the same SECRET_KEY
# this agent was started with
curl -X POST http://localhost:8000/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <jwt>" \
  -d '{
    "jsonrpc": "2.0",
    "id": "1",
    "method": "message/stream",
    "params": {
      "message": {"role": "user", "parts": [{"kind": "text", "text": "hello"}], "messageId": "m1"}
    }
  }'
```

See `../research-agent/demo_a2a_two_agents.py` for a full working
example of the Research Agent handing its output to this agent via A2A.

## Architecture

### Components

- **Agent**: `GoogleADKAgent` - Manages conversations and sessions
- **Models**: Pydantic models for requests/responses
- **API**: FastAPI application with standard endpoints

### Session Management

Sessions are stored in memory (suitable for demo). For production:
- Use Redis for distributed session storage
- Implement session persistence
- Add session TTL and cleanup

### Integration Points

1. **LiteLLM Proxy** - All LLM calls route through LiteLLM
2. **MCP Gateway** - Tool invocations via MCP protocol
3. **Observability** - OpenTelemetry tracing and metrics

## Development

### Code Structure

```
src/
├── main.py          # FastAPI application
├── agent.py         # GoogleADKAgent implementation
├── config.py        # Configuration
├── models/          # Pydantic models
└── tools/           # Tool integrations
```

### Testing

```bash
pytest tests/
```

### Type Checking

```bash
mypy src/
```

### Linting

```bash
ruff check src/
ruff format src/
```

## Production Deployment

### Docker Build

```bash
docker build -t agent-platform/google-adk-agent:latest .
docker push ghcr.io/your-org/google-adk-agent:latest
```

### Kubernetes

```bash
kubectl apply -f k8s/
# Or use Helm
helm install google-adk-agent ../../../infrastructure/helm/agents/google-adk-agent/
```

### Environment Variables

```
GOOGLE_API_KEY          - Google API key
GOOGLE_PROJECT_ID       - Google Cloud project ID
GOOGLE_MODEL            - Model to use (default: gemini-pro)
LITELLM_SERVICE_URL     - LiteLLM service URL
MCP_GATEWAY_URL         - MCP gateway URL
LOG_LEVEL               - Logging level (default: INFO)
OTEL_EXPORTER_OTLP_ENDPOINT - OpenTelemetry endpoint
```

## Key Features

- ✅ Session management for multi-turn conversations
- ✅ Context awareness within sessions
- ✅ Full type hints with mypy strict mode
- ✅ Prometheus metrics
- ✅ OpenTelemetry tracing
- ✅ Structured logging
- ✅ Health checks (liveness/readiness)
- ✅ Standard agent card metadata

## Extending

### Adding Tools

1. Create tool implementation in `src/tools/`
2. Register in agent
3. Document in agent card
4. Update capabilities list

### Custom Processing

Extend `GoogleADKAgent` class:

```python
class CustomADKAgent(GoogleADKAgent):
    async def _generate_response(self, query: str, context: str) -> str:
        # Your custom logic here
        pass
```

## Troubleshooting

### Session Not Found

Sessions expire after inactivity. Create new session or check session ID.

### LiteLLM Connection Failed

Verify LiteLLM proxy is running at configured URL:
```bash
curl http://localhost:8001/health
```

### Google API Errors

Check credentials and API enablement in Google Cloud Console.

## Further Reading

- [Google AI Studio](https://aistudio.google.com/)
- [Google Cloud documentation](https://cloud.google.com/docs)
- [Agent Platform Documentation](../../../CLAUDE.md)
