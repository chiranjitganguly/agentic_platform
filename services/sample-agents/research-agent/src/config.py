"""Research Agent configuration.

Extends the base platform Settings with max_iterations, the default
research loop bound src/graph.py reads. Previously undeclared:
ResearchGraph.invoke() both read `self.settings.max_iterations` (never
set anywhere, so it would fail with AttributeError on the base Settings)
and, when a per-call override was given, tried to *write*
`self.settings.max_iterations = max_iterations`, which Pydantic v2
models reject unless the field is declared (raises "Settings object
has no field max_iterations") -- confirmed by reproduction via the A2A
demo path, which calls the exact same ResearchGraph.invoke() as the
plain REST POST /invoke endpoint, so this bug predates and is
independent of A2A support.

This service uses Settings from platform-sdk, which loads all configuration
from environment variables with the following defaults:

- APP_NAME=agent-platform-service
- ENVIRONMENT=development
- LOG_LEVEL=INFO
- LITELLM_SERVICE_URL=http://localhost:8001
- MCP_GATEWAY_URL=http://localhost:8002
- OTEL_ENABLED=true
- JAEGER_AGENT_HOST=localhost
- JAEGER_AGENT_PORT=6831
- MAX_ITERATIONS=5

For full list of available configuration options, see:
  platform_sdk.config.Settings
"""

from platform_sdk import Settings as _BaseSettings


class Settings(_BaseSettings):
    """Platform Settings extended with the research loop's default iteration bound."""

    max_iterations: int = 5


__all__ = ["Settings"]
