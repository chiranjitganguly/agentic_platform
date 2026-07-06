"""Models for Google ADK Agent.

Uses shared models from platform-sdk where applicable.
Agent-specific models are defined here.
"""

from typing import Any

from platform_sdk import AgentCard as SDKAgentCard
from platform_sdk import HealthResponse as SDKHealthResponse
from pydantic import BaseModel, Field


class AgentCard(SDKAgentCard):
    """Google ADK Agent card - extends SDK base with agent-specific defaults."""

    name: str = "Google ADK Agent"
    version: str = "0.1.0"
    description: str = (
        "Sample agent demonstrating Google Agent Development Kit (ADK) integration. "
        "Uses Google's AI SDK for conversational interactions with session management."
    )
    author: str = "Agent Platform"
    capabilities: list[str] = Field(
        default_factory=lambda: [
            "conversation",
            "question-answering",
            "summarization",
            "text-generation",
            "session-management",
        ]
    )
    supported_models: list[str] = Field(
        default_factory=lambda: ["gemini-pro", "gemini-pro-vision", "gpt-4", "claude-3"]
    )


class InvokeRequest(BaseModel):
    """Request to invoke the agent."""

    query: str = Field(..., description="User query")
    context: str | None = Field(None, description="Optional context")
    session_id: str | None = Field(None, description="Optional session ID for continuity")


class InvokeResponse(BaseModel):
    """Response from agent invocation."""

    response: str = Field(..., description="Agent response")
    session_id: str = Field(..., description="Session ID for future interactions")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Response metadata")
    tokens_used: int = Field(default=0, description="Tokens consumed")


# Re-export SDK health response for convenience
HealthResponse = SDKHealthResponse

__all__ = ["AgentCard", "HealthResponse", "InvokeRequest", "InvokeResponse"]
