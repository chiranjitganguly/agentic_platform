"""FastAPI application for Research Agent."""

from fastapi import FastAPI, HTTPException
from prometheus_client import Counter, Histogram
import time

from src.config import get_settings
from src.graph import ResearchGraph
from src.models import AgentCard, HealthResponse, InvokeRequest, InvokeResponse

settings = get_settings()
graph = ResearchGraph(settings)

app = FastAPI(
    title="Research Agent",
    description="Research agent using LangGraph for multi-step agentic reasoning",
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
        "service": "research-agent",
        "version": "0.1.0",
        "status": "ready",
    }


@app.get("/health/live")
async def liveness() -> HealthResponse:
    """Liveness probe - is the service running?"""
    return HealthResponse(status="alive", message="Service is running")


@app.get("/health/ready")
async def readiness() -> HealthResponse:
    """Readiness probe - is the service ready to accept traffic?"""
    return HealthResponse(status="ready", message="Service is ready to accept requests")


@app.get("/card")
async def get_agent_card() -> AgentCard:
    """Get agent card metadata."""
    return AgentCard()


@app.post("/invoke")
async def invoke(request: InvokeRequest) -> InvokeResponse:
    """Invoke the research agent with a query.

    Args:
        request: Invocation request with research query

    Returns:
        Research findings and analysis
    """
    start_time = time.time()
    try:
        result = await graph.invoke(
            query=request.query,
            max_iterations=request.max_iterations,
        )

        invocation_count.labels(agent_id="research-agent", status="success").inc()
        invocation_duration.labels(agent_id="research-agent").observe(
            time.time() - start_time
        )

        return InvokeResponse(
            findings=result["findings"],
            analysis=result["analysis"],
            metadata={
                "iterations": result["iterations"],
                "message_count": len(result["messages"]),
            },
            iterations_used=result["iterations"],
        )
    except Exception as e:
        invocation_count.labels(agent_id="research-agent", status="error").inc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics endpoint."""
    from prometheus_client import REGISTRY, generate_latest

    return generate_latest(REGISTRY).decode("utf-8")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
