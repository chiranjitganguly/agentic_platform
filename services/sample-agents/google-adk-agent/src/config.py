"""Google ADK Agent configuration.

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

For full list of available configuration options, see:
  platform_sdk.config.Settings
"""

from platform_sdk import Settings

# Re-export for convenience, but all config comes from platform-sdk
__all__ = ["Settings"]
