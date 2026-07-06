"""Workflow Engine API - FastAPI application for workflow management."""

import os
from contextlib import asynccontextmanager
from typing import Any, Dict

from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel, Field
from prometheus_client import REGISTRY, Counter, Histogram, generate_latest

from platform_sdk import (
    Settings,
    get_logger,
    setup_logging,
    setup_observability,
    error_handler_middleware,
    correlation_id_middleware,
)

from src.client import WorkflowClient, create_client
from src.models import ApprovalResponse

settings = Settings()
setup_logging(settings.log_level, settings.log_format)

logger = get_logger(__name__)

# Prometheus metrics
workflow_starts = Counter(
    "workflow_starts_total",
    "Total workflows started",
    ["workflow_type"],
)
workflow_completions = Counter(
    "workflow_completions_total",
    "Total workflows completed",
    ["workflow_type", "status"],
)
workflow_duration = Histogram(
    "workflow_duration_seconds",
    "Workflow execution duration",
    ["workflow_type"],
)


# Request models
class SimpleWorkflowRequest(BaseModel):
    """Request to start a simple workflow."""

    workflow_id: str = Field(..., description="Unique workflow ID")
    input_data: Dict[str, Any] = Field(..., description="Input data for workflow")


class LongRunningWorkflowRequest(BaseModel):
    """Request to start a long-running workflow."""

    workflow_id: str = Field(..., description="Unique workflow ID")
    task_id: str = Field(..., description="Task ID")
    duration_seconds: int = Field(30, description="Estimated duration in seconds")


class ApprovalWorkflowRequest(BaseModel):
    """Request to start an approval workflow."""

    workflow_id: str = Field(..., description="Unique workflow ID")
    approval_id: str = Field(..., description="Approval request ID")
    title: str = Field(..., description="Approval title")
    description: str = Field(..., description="Approval description")
    approvers: list[str] = Field(..., description="List of approver IDs")
    timeout_seconds: int = Field(3600, description="Approval timeout in seconds")


class ApprovalResponseRequest(BaseModel):
    """Request to submit an approval response."""

    workflow_id: str = Field(..., description="Workflow ID")
    approval_id: str = Field(..., description="Approval request ID")
    approved: bool = Field(..., description="Approval decision")
    approver_id: str = Field(..., description="Approver ID")
    comment: str | None = Field(None, description="Optional approval comment")


class WorkflowResponse(BaseModel):
    """Response from workflow operations."""

    workflow_id: str
    status: str
    result: Any = None
    error: str | None = None


# Global workflow client
workflow_client: WorkflowClient | None = None


async def get_workflow_client() -> WorkflowClient:
    """Dependency for getting workflow client."""
    if not workflow_client:
        raise HTTPException(status_code=503, detail="Workflow client not initialized")
    return workflow_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage FastAPI application lifecycle."""
    global workflow_client

    # Startup
    try:
        temporal_host = os.getenv("TEMPORAL_HOST", "localhost")
        temporal_port = int(os.getenv("TEMPORAL_PORT", "7233"))
        temporal_namespace = os.getenv("TEMPORAL_NAMESPACE", "default")

        logger.info(f"Connecting to Temporal at {temporal_host}:{temporal_port}")

        workflow_client = await create_client(
            temporal_host=temporal_host,
            temporal_port=temporal_port,
            namespace=temporal_namespace,
        )

        logger.info("Workflow client initialized successfully")

    except Exception as e:
        logger.error(f"Failed to initialize workflow client: {str(e)}")
        raise

    yield

    # Shutdown
    if workflow_client and workflow_client.client:
        workflow_client.client.close()
        logger.info("Workflow client closed")


# Create FastAPI application
app = FastAPI(
    title="Workflow Engine API",
    description="Temporal workflow orchestration",
    version="0.1.0",
)
setup_observability(settings, app=app)

# Register middleware as ASGI-http middleware functions (not classes), so we use
# app.middleware("http") instead of add_middleware(). Execution wraps in reverse
# registration order, so register in the order we want them to execute outermost-in:
# error handling first (outermost), then correlation ID (innermost).
app.middleware("http")(correlation_id_middleware)
app.middleware("http")(error_handler_middleware)


@app.get("/health/live")
async def liveness() -> Dict[str, str]:
    """Liveness probe."""
    return {"status": "alive"}


@app.get("/health/ready")
async def readiness(client: WorkflowClient = Depends(get_workflow_client)) -> Dict[str, str]:
    """Readiness probe - checks Temporal connectivity."""
    try:
        await client.client.list_workflows(limit=1)
        return {"status": "ready"}
    except Exception as e:
        logger.error(f"Readiness check failed: {str(e)}")
        raise HTTPException(status_code=503, detail="Temporal unavailable")


@app.post("/workflows/simple")
async def start_simple_workflow(
    request: SimpleWorkflowRequest,
    client: WorkflowClient = Depends(get_workflow_client),
) -> Dict[str, Any]:
    """Start a simple data processing workflow."""
    workflow_starts.labels(workflow_type="simple").inc()

    result = await client.start_simple_workflow(
        request.workflow_id,
        request.input_data,
    )

    if not result.get("started"):
        raise HTTPException(status_code=400, detail=result.get("error"))

    return result


@app.post("/workflows/long-running")
async def start_long_running_workflow(
    request: LongRunningWorkflowRequest,
    client: WorkflowClient = Depends(get_workflow_client),
) -> Dict[str, Any]:
    """Start a long-running workflow with progress tracking."""
    workflow_starts.labels(workflow_type="long-running").inc()

    result = await client.start_long_running_workflow(
        request.workflow_id,
        request.task_id,
        request.duration_seconds,
    )

    if not result.get("started"):
        raise HTTPException(status_code=400, detail=result.get("error"))

    return result


@app.post("/workflows/approval")
async def start_approval_workflow(
    request: ApprovalWorkflowRequest,
    client: WorkflowClient = Depends(get_workflow_client),
) -> Dict[str, Any]:
    """Start a workflow requiring human approval."""
    workflow_starts.labels(workflow_type="approval").inc()

    result = await client.start_approval_workflow(
        request.workflow_id,
        request.approval_id,
        request.title,
        request.description,
        request.approvers,
        request.timeout_seconds,
    )

    if not result.get("started"):
        raise HTTPException(status_code=400, detail=result.get("error"))

    return result


@app.post("/workflows/complex")
async def start_complex_workflow(
    request: SimpleWorkflowRequest,
    client: WorkflowClient = Depends(get_workflow_client),
) -> Dict[str, Any]:
    """Start a complex orchestration workflow."""
    workflow_starts.labels(workflow_type="complex").inc()

    result = await client.start_complex_workflow(
        request.workflow_id,
        request.input_data,
    )

    if not result.get("started"):
        raise HTTPException(status_code=400, detail=result.get("error"))

    return result


@app.get("/workflows/{workflow_id}")
async def get_workflow_status(
    workflow_id: str,
    client: WorkflowClient = Depends(get_workflow_client),
) -> Dict[str, Any]:
    """Get workflow status."""
    return await client.get_workflow_status(workflow_id)


@app.get("/workflows/{workflow_id}/result")
async def get_workflow_result(
    workflow_id: str,
    client: WorkflowClient = Depends(get_workflow_client),
) -> Dict[str, Any]:
    """Get workflow result."""
    return await client.get_workflow_result(workflow_id)


@app.post("/workflows/{workflow_id}/approve")
async def submit_approval(
    workflow_id: str,
    request: ApprovalResponseRequest,
    client: WorkflowClient = Depends(get_workflow_client),
) -> Dict[str, Any]:
    """Submit an approval response to a workflow."""
    approval_response = ApprovalResponse(
        approval_id=request.approval_id,
        approved=request.approved,
        approver_id=request.approver_id,
        comment=request.comment,
        timestamp=str(request),
    )

    return await client.send_approval_response(workflow_id, approval_response)


@app.delete("/workflows/{workflow_id}")
async def cancel_workflow(
    workflow_id: str,
    client: WorkflowClient = Depends(get_workflow_client),
) -> Dict[str, Any]:
    """Cancel a running workflow."""
    return await client.cancel_workflow(workflow_id)


@app.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics endpoint."""
    return generate_latest(REGISTRY).decode("utf-8")


@app.get("/config")
async def config() -> Dict[str, str]:
    """Get service configuration."""
    return {
        "service": "workflow-engine",
        "version": "0.1.0",
        "temporal_host": os.getenv("TEMPORAL_HOST", "localhost"),
        "temporal_port": os.getenv("TEMPORAL_PORT", "7233"),
        "namespace": os.getenv("TEMPORAL_NAMESPACE", "default"),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8004")),
        lifespan="asgi",
    )
