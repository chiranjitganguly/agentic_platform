"""Google ADK Agent configuration.

Extends the base platform Settings with the google_model and
google_project_id fields src/agent.py actually reads. These were
previously missing entirely -- this module's docstring claimed the
service used the base Settings "as-is", but GoogleADKAgent.__init__
reads settings.google_model and settings.google_project_id, neither
of which exist on platform_sdk.Settings, so the service crashed with
AttributeError on startup, before this fix (confirmed by reproduction).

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
- GOOGLE_MODEL=gemini-pro
- GOOGLE_PROJECT_ID=(empty; required for a real Google ADK client, unused by this demo's simulated responses)

For full list of available configuration options, see:
  platform_sdk.config.Settings
"""

from platform_sdk import Settings as _BaseSettings


class Settings(_BaseSettings):
    """Platform Settings extended with Google ADK-specific fields."""

    google_model: str = "gemini-pro"
    google_project_id: str = ""


__all__ = ["Settings"]
