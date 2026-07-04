"""LiteLLM Service configuration."""

import os
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class ProviderType(str, Enum):
    """Supported LLM providers."""

    OPENAI = "openai"
    AZURE_OPENAI = "azure"
    ANTHROPIC = "anthropic"
    OLLAMA = "ollama"
    VLLM = "vllm"


class ProviderConfig(BaseModel):
    """Configuration for a single LLM provider."""

    type: ProviderType = Field(..., description="Provider type")
    enabled: bool = Field(default=True, description="Whether provider is enabled")
    base_url: Optional[str] = Field(default=None, description="Provider base URL")
    api_key: Optional[str] = Field(default=None, description="API key (from env)")
    models: List[str] = Field(default_factory=list, description="Available models")
    timeout: int = Field(default=30, description="Request timeout in seconds")
    max_retries: int = Field(default=3, description="Max retry attempts")
    retry_delay: float = Field(default=1.0, description="Delay between retries (seconds)")
    rate_limit_requests: int = Field(default=100, description="Requests per minute")
    rate_limit_tokens: int = Field(default=90000, description="Tokens per minute")
    priority: int = Field(default=100, description="Provider priority (lower = higher priority)")
    fallback_enabled: bool = Field(default=True, description="Use as fallback provider")
    custom_params: Dict[str, Any] = Field(default_factory=dict, description="Custom provider params")


class LiteLLMConfig(BaseModel):
    """LiteLLM Service configuration."""

    providers: Dict[str, ProviderConfig] = Field(default_factory=dict)
    default_provider: str = Field(default="openai", description="Default provider")
    enable_caching: bool = Field(default=True, description="Enable response caching")
    cache_ttl: int = Field(default=3600, description="Cache TTL in seconds")
    enable_logging: bool = Field(default=True, description="Enable request logging")
    log_tokens: bool = Field(default=True, description="Log token usage")
    request_timeout: int = Field(default=30, description="Global request timeout")
    max_concurrent_requests: int = Field(default=100, description="Max concurrent requests")
    enable_monitoring: bool = Field(default=True, description="Enable monitoring")

    @classmethod
    def from_environment(cls) -> "LiteLLMConfig":
        """Create configuration from environment variables."""
        providers: Dict[str, ProviderConfig] = {}

        # OpenAI Configuration
        if os.getenv("OPENAI_API_KEY"):
            providers["openai"] = ProviderConfig(
                type=ProviderType.OPENAI,
                enabled=True,
                api_key=os.getenv("OPENAI_API_KEY"),
                models=["gpt-4", "gpt-4-turbo", "gpt-3.5-turbo"],
                timeout=int(os.getenv("OPENAI_TIMEOUT", "30")),
                max_retries=int(os.getenv("OPENAI_MAX_RETRIES", "3")),
                priority=int(os.getenv("OPENAI_PRIORITY", "100")),
                fallback_enabled=True,
            )

        # Azure OpenAI Configuration
        if os.getenv("AZURE_API_KEY"):
            providers["azure"] = ProviderConfig(
                type=ProviderType.AZURE_OPENAI,
                enabled=True,
                base_url=os.getenv("AZURE_API_BASE"),
                api_key=os.getenv("AZURE_API_KEY"),
                models=["gpt-4", "gpt-35-turbo"],
                timeout=int(os.getenv("AZURE_TIMEOUT", "30")),
                max_retries=int(os.getenv("AZURE_MAX_RETRIES", "3")),
                priority=int(os.getenv("AZURE_PRIORITY", "200")),
                fallback_enabled=True,
                custom_params={"api_version": os.getenv("AZURE_API_VERSION", "2023-05-15")},
            )

        # Anthropic Configuration
        if os.getenv("ANTHROPIC_API_KEY"):
            providers["anthropic"] = ProviderConfig(
                type=ProviderType.ANTHROPIC,
                enabled=True,
                api_key=os.getenv("ANTHROPIC_API_KEY"),
                models=["claude-3-opus", "claude-3-sonnet", "claude-3-haiku"],
                timeout=int(os.getenv("ANTHROPIC_TIMEOUT", "30")),
                max_retries=int(os.getenv("ANTHROPIC_MAX_RETRIES", "3")),
                priority=int(os.getenv("ANTHROPIC_PRIORITY", "150")),
                fallback_enabled=True,
            )

        # Ollama Configuration (local)
        if os.getenv("OLLAMA_BASE_URL"):
            providers["ollama"] = ProviderConfig(
                type=ProviderType.OLLAMA,
                enabled=True,
                base_url=os.getenv("OLLAMA_BASE_URL", "http://ollama:11434"),
                models=["llama2", "mistral", "neural-chat"],
                timeout=int(os.getenv("OLLAMA_TIMEOUT", "60")),
                max_retries=int(os.getenv("OLLAMA_MAX_RETRIES", "2")),
                priority=int(os.getenv("OLLAMA_PRIORITY", "300")),
                fallback_enabled=True,
            )

        # vLLM Configuration (local)
        if os.getenv("VLLM_BASE_URL"):
            providers["vllm"] = ProviderConfig(
                type=ProviderType.VLLM,
                enabled=True,
                base_url=os.getenv("VLLM_BASE_URL", "http://vllm:8000"),
                models=["meta-llama/Llama-2-7b", "mistralai/Mistral-7B"],
                timeout=int(os.getenv("VLLM_TIMEOUT", "60")),
                max_retries=int(os.getenv("VLLM_MAX_RETRIES", "2")),
                priority=int(os.getenv("VLLM_PRIORITY", "400")),
                fallback_enabled=True,
            )

        return cls(
            providers=providers or {"openai": ProviderConfig(type=ProviderType.OPENAI)},
            default_provider=os.getenv("DEFAULT_LLM_PROVIDER", "openai"),
            enable_caching=os.getenv("LITELLM_CACHE_ENABLED", "true").lower() == "true",
            cache_ttl=int(os.getenv("LITELLM_CACHE_TTL", "3600")),
            enable_logging=os.getenv("LITELLM_LOG_ENABLED", "true").lower() == "true",
            log_tokens=os.getenv("LITELLM_LOG_TOKENS", "true").lower() == "true",
            request_timeout=int(os.getenv("LITELLM_TIMEOUT", "30")),
        )


def get_litellm_config() -> LiteLLMConfig:
    """Get LiteLLM configuration."""
    return LiteLLMConfig.from_environment()


__all__ = ["ProviderType", "ProviderConfig", "LiteLLMConfig", "get_litellm_config"]
