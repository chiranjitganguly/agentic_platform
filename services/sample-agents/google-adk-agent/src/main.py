"""FastAPI application for Google ADK Agent."""

import os
import time

from a2a.types import AgentCapabilities, AgentSkill, HTTPAuthSecurityScheme
from a2a.types import AgentCard as A2AAgentCard
from fastapi import FastAPI, HTTPException
from platform_sdk import (
    HealthResponse as SDKHealthResponse,
)
from platform_sdk import (
    JWTCallContextBuilder,
    JWTManager,
    NotFoundError,
    correlation_id_middleware,
    error_handler_middleware,
    get_logger,
    mount_a2a,
    setup_logging,
    setup_observability,
    tracer,
)
from prometheus_client import Counter, Histogram

from src.a2a_executor import GoogleADKAgentExecutor
from src.agent import GoogleADKAgent
from src.config import Settings
from src.models import AgentCard, InvokeRequest, InvokeResponse

settings = Settings()
setup_logging(settings.log_level, settings.log_format)

logger = get_logger(__name__)

agent = GoogleADKAgent(settings)

app = FastAPI(
    title="Google ADK Agent",
    description="Sample agent using Google Agent Development Kit",
    version="0.1.0",
)
setup_observability(settings, app=app)

# A2A (Agent2Agent) protocol support -- see the corresponding comment in
# services/sample-agents/research-agent/src/main.py for why this coexists
# cleanly with the existing GET /card, POST /invoke routes.
_a2a_agent_url = os.getenv("A2A_AGENT_URL", "http://google-adk-agent:8000/")
_a2a_jwt_manager = JWTManager(settings)

mount_a2a(
    app,
    agent_card=A2AAgentCard(
        name="Google ADK Agent",
        description="Conversational agent built with Google's Agent Development Kit",
        url=_a2a_agent_url,
        version="0.1.0",
        capabilities=AgentCapabilities(streaming=True),
        defaultInputModes=["text"],
        defaultOutputModes=["text"],
        skills=[
            AgentSkill(
                id="converse",
                name="Conversational Response",
                description="Engages in multi-turn conversation, maintaining context across turns",
                tags=["conversation", "chat"],
                examples=["Summarize the following research findings for a general audience"],
            )
        ],
        securitySchemes={"bearer": HTTPAuthSecurityScheme(scheme="bearer")},
        security=[{"bearer": []}],
    ),
    agent_executor=GoogleADKAgentExecutor(agent),
    context_builder=JWTCallContextBuilder(_a2a_jwt_manager),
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
    logger.info("Google ADK Agent starting up")


@app.on_event("shutdown")
async def shutdown_event() -> None:
    """Shutdown event."""
    logger.info("Google ADK Agent shutting down")


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint."""
    return {
        "service": "google-adk-agent",
        "version": "0.1.0",
        "status": "ready",
    }


@app.get("/health/live")
async def liveness() -> SDKHealthResponse:
    """Liveness probe - is the service running?"""
    with tracer.start_as_current_span("health_live"):
        health = await agent.health_check()
        return SDKHealthResponse(
            status=health["status"],
            message=f"Agent is {health['status']}",
            checks={"agent": health["status"] == "healthy"},
        )


@app.get("/health/ready")
async def readiness() -> SDKHealthResponse:
    """Readiness probe - is the service ready to accept traffic?"""
    with tracer.start_as_current_span("health_ready"):
        health = await agent.health_check()
        return SDKHealthResponse(
            status=health["status"],
            message="Ready to accept requests",
            checks={"agent": health["status"] == "healthy"},
        )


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

    with tracer.start_as_current_span("invoke_agent") as span:
        span.set_attribute("agent.id", "google-adk-agent")
        span.set_attribute("session.id", request.session_id)

        try:
            logger.info(
                "invoking_agent",
                query=request.query[:50],
                session_id=request.session_id,
            )

            response, session_id, metadata = await agent.invoke(
                query=request.query,
                context=request.context,
                session_id=request.session_id,
            )

            duration = time.time() - start_time
            invocation_count.labels(agent_id="google-adk-agent", status="success").inc()
            invocation_duration.labels(agent_id="google-adk-agent").observe(duration)

            span.set_attribute("status", "success")
            span.set_attribute("duration_ms", int(duration * 1000))

            logger.info(
                "agent_invoked",
                session_id=session_id,
                duration_ms=int(duration * 1000),
            )

            return InvokeResponse(
                response=response,
                session_id=session_id,
                metadata=metadata,
            )

        except Exception as e:
            invocation_count.labels(agent_id="google-adk-agent", status="error").inc()
            span.set_attribute("status", "error")
            span.set_attribute("error.message", str(e))

            logger.error("agent_invocation_failed", error=str(e))
            raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/sessions/{session_id}/history")
async def get_session_history(session_id: str) -> dict[str, list]:
    """Get conversation history for a session.

    Args:
        session_id: Session ID

    Returns:
        Conversation history
    """
    with tracer.start_as_current_span("get_session_history"):
        logger.info("fetching_session_history", session_id=session_id)

        history = await agent.get_session_history(session_id)
        if history is None:
            logger.warning("session_not_found", session_id=session_id)
            raise NotFoundError(f"Session {session_id} not found")

        return {"session_id": session_id, "history": history}


@app.delete("/sessions/{session_id}")
async def clear_session(session_id: str) -> dict[str, bool]:
    """Clear a session.

    Args:
        session_id: Session ID to clear

    Returns:
        Success status
    """
    with tracer.start_as_current_span("clear_session"):
        logger.info("clearing_session", session_id=session_id)

        success = await agent.clear_session(session_id)
        if not success:
            logger.warning("session_not_found", session_id=session_id)
            raise NotFoundError(f"Session {session_id} not found")

        logger.info("session_cleared", session_id=session_id)
        return {"cleared": success}


@app.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics endpoint."""
    from prometheus_client import REGISTRY, generate_latest

    return generate_latest(REGISTRY).decode("utf-8")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
