"""FastAPI application for Google ADK Agent."""

from fastapi import FastAPI, HTTPException
from prometheus_client import Counter, Histogram
import time

from src.agent import GoogleADKAgent
from src.config import get_settings
from src.models import AgentCard, HealthResponse, InvokeRequest, InvokeResponse

settings = get_settings()
agent = GoogleADKAgent(settings)

app = FastAPI(
    title="Google ADK Agent",
    description="Sample agent using Google Agent Development Kit",
    version="0.1.0",
)

# Metrics
invocation_count = Counter(
    "agent_invocations_total",
    "Total agent invocations",
    ["agent_id", "status"],
)
invocation_duration = Histogram(
    "agent_invocation_duration_seconds",
    "Agent invocation duration",
    ["agent_id"],
)


@app.on_event("startup")
async def startup_event() -> None:
    """Startup event."""
    pass


@app.on_event("shutdown")
async def shutdown_event() -> None:
    """Shutdown event."""
    pass


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint."""
    return {
        "service": "google-adk-agent",
        "version": "0.1.0",
        "status": "ready",
    }


@app.get("/health/live")
async def liveness() -> HealthResponse:
    """Liveness probe - is the service running?"""
    health = await agent.health_check()
    return HealthResponse(status=health["status"], message=f"Agent is {health['status']}")


@app.get("/health/ready")
async def readiness() -> HealthResponse:
    """Readiness probe - is the service ready to accept traffic?"""
    health = await agent.health_check()
    return HealthResponse(status=health["status"], message="Ready to accept requests")


@app.get("/card")
async def get_agent_card() -> AgentCard:
    """Get agent card metadata."""
    return AgentCard()


@app.post("/invoke")
async def invoke(request: InvokeRequest) -> InvokeResponse:
    """Invoke the agent with a query.

    Args:
        request: Invocation request with query and optional context

    Returns:
        Agent response with session ID and metadata
    """
    start_time = time.time()
    try:
        response, session_id, metadata = await agent.invoke(
            query=request.query,
            context=request.context,
            session_id=request.session_id,
        )

        invocation_count.labels(agent_id="google-adk-agent", status="success").inc()
        invocation_duration.labels(agent_id="google-adk-agent").observe(
            time.time() - start_time
        )

        return InvokeResponse(
            response=response,
            session_id=session_id,
            metadata=metadata,
        )
    except Exception as e:
        invocation_count.labels(agent_id="google-adk-agent", status="error").inc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/sessions/{session_id}/history")
async def get_session_history(session_id: str) -> dict[str, list]:
    """Get conversation history for a session.

    Args:
        session_id: Session ID

    Returns:
        Conversation history
    """
    history = await agent.get_session_history(session_id)
    if history is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"session_id": session_id, "history": history}


@app.delete("/sessions/{session_id}")
async def clear_session(session_id: str) -> dict[str, bool]:
    """Clear a session.

    Args:
        session_id: Session ID to clear

    Returns:
        Success status
    """
    success = await agent.clear_session(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"cleared": success}


@app.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics endpoint."""
    from prometheus_client import REGISTRY, generate_latest

    return generate_latest(REGISTRY).decode("utf-8")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
