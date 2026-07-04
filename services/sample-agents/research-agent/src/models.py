"""Models for Research Agent.

Uses shared models from platform-sdk where applicable.
Agent-specific models are defined here.
"""

from typing import Any, TypedDict

from pydantic import BaseModel, Field
from platform_sdk import AgentCard as SDKAgentCard, HealthResponse as SDKHealthResponse


class ResearchState(TypedDict):
    """State schema for the research agent LangGraph."""

    query: str
    research_findings: list[str]
    analysis: str
    messages: list[dict[str, str]]
    iteration: int


class AgentCard(SDKAgentCard):
    """Research Agent card - extends SDK base with agent-specific defaults."""

    name: str = "Research Agent"
    version: str = "0.1.0"
    description: str = (
        "Research agent using LangGraph for multi-step agentic reasoning. "
        "Performs iterative research and analysis to answer complex questions."
    )
    author: str = "Agent Platform"
    capabilities: list[str] = [
        "research",
        "analysis",
        "synthesis",
        "web-search",
        "reasoning",
        "iterative-refinement",
    ]
    required_tools: list[str] = ["web-search"]
    supported_models: list[str] = ["gpt-4", "gpt-3.5-turbo", "claude-3"]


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


# Re-export SDK health response for convenience
HealthResponse = SDKHealthResponse

__all__ = ["ResearchState", "AgentCard", "InvokeRequest", "InvokeResponse", "HealthResponse"]
