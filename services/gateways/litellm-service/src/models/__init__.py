"""Models for LiteLLM Service."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class CompletionRequest(BaseModel):
    """LLM completion request."""

    model: str = Field(..., description="Model name")
    messages: List[Dict[str, str]] = Field(..., description="Chat messages")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="Temperature")
    max_tokens: Optional[int] = Field(default=None, description="Max tokens in response")
    top_p: float = Field(default=1.0, ge=0.0, le=1.0, description="Top-p sampling")
    frequency_penalty: float = Field(default=0.0, ge=-2.0, le=2.0, description="Frequency penalty")
    presence_penalty: float = Field(default=0.0, ge=-2.0, le=2.0, description="Presence penalty")
    provider: Optional[str] = Field(default=None, description="Force specific provider")
    enable_fallback: bool = Field(default=True, description="Enable provider fallback")
    custom_params: Dict[str, Any] = Field(default_factory=dict, description="Custom parameters")


class CompletionResponse(BaseModel):
    """LLM completion response."""

    content: str = Field(..., description="Generated content")
    model: str = Field(..., description="Model used")
    provider: str = Field(..., description="Provider used")
    usage: Dict[str, int] = Field(..., description="Token usage")
    finish_reason: str = Field(..., description="Completion finish reason")
    provider_fallback_count: int = Field(default=0, description="Number of fallbacks used")


class EmbeddingRequest(BaseModel):
    """Embedding request."""

    model: str = Field(..., description="Model name")
    text: str = Field(..., description="Text to embed")
    provider: Optional[str] = Field(default=None, description="Force specific provider")


class EmbeddingResponse(BaseModel):
    """Embedding response."""

    embedding: List[float] = Field(..., description="Embedding vector")
    model: str = Field(..., description="Model used")
    provider: str = Field(..., description="Provider used")
    dimensions: int = Field(..., description="Embedding dimensions")


class ProviderStatus(BaseModel):
    """Provider status information."""

    provider: str = Field(..., description="Provider name")
    type: str = Field(..., description="Provider type")
    is_healthy: bool = Field(..., description="Health status")
    priority: int = Field(..., description="Provider priority")
    requests_total: int = Field(..., description="Total requests")
    errors_total: int = Field(..., description="Total errors")
    error_rate: float = Field(..., description="Error rate (0-1)")
    tokens_used: int = Field(..., description="Tokens used")
    models: List[str] = Field(..., description="Available models")


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = Field(..., description="Overall status")
    message: str = Field(..., description="Status message")
    providers: Dict[str, ProviderStatus] = Field(..., description="Provider status")


__all__ = [
    "CompletionRequest",
    "CompletionResponse",
    "EmbeddingRequest",
    "EmbeddingResponse",
    "ProviderStatus",
    "HealthResponse",
]
