"""Workflow models and data classes."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from datetime import timedelta


@dataclass
class WorkflowInput:
    """Input for workflow execution."""

    workflow_id: str
    workflow_type: str
    input_data: Dict[str, Any]
    priority: int = 0
    timeout_seconds: int = 3600


@dataclass
class WorkflowOutput:
    """Output from workflow execution."""

    workflow_id: str
    status: str  # completed, failed, timeout
    result: Optional[Dict[str, Any]]
    error: Optional[str]
    duration_seconds: float


@dataclass
class ApprovalRequest:
    """Human approval request."""

    approval_id: str
    workflow_id: str
    task_id: str
    title: str
    description: str
    required_approvers: int = 1
    timeout_seconds: int = 3600


@dataclass
class ApprovalResponse:
    """Human approval response."""

    approval_id: str
    approved: bool
    approver_id: str
    comment: Optional[str]
    timestamp: str


@dataclass
class RetryPolicy:
    """Retry policy for activities."""

    initial_interval_seconds: int = 1
    backoff_coefficient: float = 2.0
    maximum_interval_seconds: int = 600
    maximum_attempts: int = 3


class WorkflowStatus:
    """Workflow status constants."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"
    PAUSED = "paused"
    CANCELLED = "cancelled"


class ApprovalStatus:
    """Approval status constants."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    TIMEOUT = "timeout"


__all__ = [
    "WorkflowInput",
    "WorkflowOutput",
    "ApprovalRequest",
    "ApprovalResponse",
    "RetryPolicy",
    "WorkflowStatus",
    "ApprovalStatus",
]
