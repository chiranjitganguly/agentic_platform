"""Models for Research Agent."""

from typing import Any, TypedDict

from pydantic import BaseModel, Field


class ResearchState(TypedDict):
    """State schema for the research agent LangGraph."""

    query: str
    research_findings: list[str]
    analysis: str
    messages: list[dict[str, str]]
    iteration: int


class AgentCard(BaseModel):
    """Agent Card metadata for discovery and management."""

    name: str = "Research Agent"
    version: str = "0.1.0"
    description: str = (
        "Research agent using LangGraph for multi-step agentic reasoning. "
        "Performs web research and analysis to answer complex questions."
    )
    author: str = "Agent Platform"
    capabilities: list[str] = Field(
        default=[
            "research",
            "analysis",
            "synthesis",
            "web-search",
            "reasoning",
        ]
    )
    input_schema: dict[str, Any] = Field(
        default={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Research query or topic",
                }
            },
            "required": ["query"],
        }
    )
    output_schema: dict[str, Any] = Field(
        default={
            "type": "object",
            "properties": {
                "findings": {
                    "type": "array",
                    "description": "Research findings",
                },
                "analysis": {
                    "type": "string",
                    "description": "Synthesized analysis",
                },
                "metadata": {
                    "type": "object",
                    "description": "Response metadata",
                },
            },
        }
    )
    required_tools: list[str] = Field(default=["web-search"])
    supported_models: list[str] = Field(default=["gpt-4", "gpt-3.5-turbo"])


class InvokeRequest(BaseModel):
    """Request to invoke the research agent."""

    query: str = Field(..., description="Research query or topic")
    max_iterations: int = Field(default=5, description="Max reasoning iterations")


class InvokeResponse(BaseModel):
    """Response from research agent invocation."""

    findings: list[str] = Field(..., description="Research findings")
    analysis: str = Field(..., description="Synthesized analysis")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Response metadata")
    iterations_used: int = Field(default=0, description="Iterations used")


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = Field(..., description="Health status")
    message: str = Field(default="", description="Status message")
