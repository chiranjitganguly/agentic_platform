"""FastAPI application for Research Agent."""

import time
from fastapi import FastAPI, HTTPException
from prometheus_client import Counter, Histogram

from platform_sdk import (
    Settings,
    get_logger,
    setup_logging,
    setup_observability,
    tracer,
    error_handler_middleware,
    correlation_id_middleware,
    InvalidRequestError,
    HealthResponse as SDKHealthResponse,
)

from src.graph import ResearchGraph
from src.models import AgentCard, InvokeRequest, InvokeResponse, HealthResponse

settings = Settings()
setup_logging(settings.log_level, settings.log_format)
setup_observability(settings)

logger = get_logger(__name__)

graph = ResearchGraph(settings)

app = FastAPI(
    title="Research Agent",
    description="Research agent using LangGraph for multi-step agentic reasoning",
    version="0.1.0",
)

# Register middleware as ASGI-http middleware functions (not classes), so we use
# app.middleware("http") instead of add_middleware(). Execution wraps in reverse
# registration order, so register in the order we want them to execute outermost-in:
# error handling first (outermost), then correlation ID (innermost).
app.middleware("http")(correlation_id_middleware)
app.middleware("http")(error_handler_middleware)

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
    logger.info("Research Agent starting up")


@app.on_event("shutdown")
async def shutdown_event() -> None:
    """Shutdown event."""
    logger.info("Research Agent shutting down")


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint."""
    return {
        "service": "research-agent",
        "version": "0.1.0",
        "status": "ready",
    }


@app.get("/health/live")
async def liveness() -> SDKHealthResponse:
    """Liveness probe - is the service running?"""
    with tracer.start_as_current_span("health_live"):
        return SDKHealthResponse(
            status="healthy",
            message="Service is running",
            checks={"graph": True},
        )


@app.get("/health/ready")
async def readiness() -> SDKHealthResponse:
    """Readiness probe - is the service ready to accept traffic?"""
    with tracer.start_as_current_span("health_ready"):
        return SDKHealthResponse(
            status="healthy",
            message="Service is ready to accept requests",
            checks={"graph": True},
        )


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

    with tracer.start_as_current_span("invoke_research") as span:
        span.set_attribute("agent.id", "research-agent")
        span.set_attribute("query", request.query[:50])

        try:
            if not request.query:
                raise InvalidRequestError("Query cannot be empty")

            logger.info(
                "invoking_research",
                query=request.query[:50],
                max_iterations=request.max_iterations,
            )

            result = await graph.invoke(
                query=request.query,
                max_iterations=request.max_iterations,
            )

            duration = time.time() - start_time
            invocation_count.labels(agent_id="research-agent", status="success").inc()
            invocation_duration.labels(agent_id="research-agent").observe(duration)

            span.set_attribute("status", "success")
            span.set_attribute("iterations", result["iterations"])
            span.set_attribute("duration_ms", int(duration * 1000))

            logger.info(
                "research_completed",
                iterations=result["iterations"],
                duration_ms=int(duration * 1000),
                findings_count=len(result["findings"]),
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
            span.set_attribute("status", "error")
            span.set_attribute("error.message", str(e))

            logger.error("research_failed", error=str(e))
            raise HTTPException(status_code=500, detail=str(e))


@app.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics endpoint."""
    from prometheus_client import REGISTRY, generate_latest

    return generate_latest(REGISTRY).decode("utf-8")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
