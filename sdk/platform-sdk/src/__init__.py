"""Platform SDK - Shared utilities for Agent Platform services."""

__version__ = "0.1.0"

from platform_sdk.auth.jwt import JWTManager
from platform_sdk.clients.kafka import KafkaClient
from platform_sdk.clients.litellm import LiteLLMClient
from platform_sdk.clients.minio import MinIOClient
from platform_sdk.clients.postgres import PostgreSQLPool
from platform_sdk.clients.redis import RedisClient
from platform_sdk.clients.temporal import TemporalClient
from platform_sdk.config import Settings
from platform_sdk.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ExternalServiceError,
    InvalidRequestError,
    NotFoundError,
    PlatformError,
    ValidationError,
)
from platform_sdk.logging import get_logger, setup_logging
from platform_sdk.middleware.auth import auth_middleware
from platform_sdk.middleware.correlation import correlation_id_middleware
from platform_sdk.middleware.error import error_handler_middleware
from platform_sdk.models import AgentCard, HealthResponse
from platform_sdk.observability import setup_observability, tracer
from platform_sdk.utils.decorators import async_retry, async_trace, rate_limit

__all__ = [
    # Config
    "Settings",
    # Logging
    "setup_logging",
    "get_logger",
    # Observability
    "setup_observability",
    "tracer",
    # Clients
    "LiteLLMClient",
    "PostgreSQLPool",
    "RedisClient",
    "MinIOClient",
    "KafkaClient",
    "TemporalClient",
    # Auth
    "JWTManager",
    # Middleware
    "auth_middleware",
    "correlation_id_middleware",
    "error_handler_middleware",
    # Models
    "AgentCard",
    "HealthResponse",
    # Exceptions
    "PlatformError",
    "ValidationError",
    "NotFoundError",
    "AuthenticationError",
    "AuthorizationError",
    "InvalidRequestError",
    "ExternalServiceError",
    # Utils
    "async_retry",
    "async_trace",
    "rate_limit",
]
