"""Models for Google ADK Agent."""

from typing import Any

from pydantic import BaseModel, Field


class AgentCard(BaseModel):
    """Agent Card metadata for discovery and management."""

    name: str = "Google ADK Agent"
    version: str = "0.1.0"
    description: str = (
        "Sample agent demonstrating Google Agent Development Kit (ADK) integration. "
        "Uses Google's AI SDK for conversational interactions."
    )
    author: str = "Agent Platform"
    capabilities: list[str] = Field(
        default=[
            "conversation",
            "question-answering",
            "summarization",
            "text-generation",
        ]
    )
    input_schema: dict[str, Any] = Field(
        default={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "User query or prompt for the agent",
                }
            },
            "required": ["query"],
        }
    )
    output_schema: dict[str, Any] = Field(
        default={
            "type": "object",
            "properties": {
                "response": {
                    "type": "string",
                    "description": "Agent response",
                },
                "metadata": {
                    "type": "object",
                    "description": "Response metadata",
                },
            },
        }
    )
    required_tools: list[str] = Field(default=[])
    supported_models: list[str] = Field(default=["gemini-pro", "gemini-pro-vision"])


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


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = Field(..., description="Health status")
    message: str = Field(default="", description="Status message")
