"""Event schemas for Kafka-based event streaming.

All events extend BaseEvent, which carries the metadata required for
tracing, idempotency, and dead-letter/retry handling. Concrete event
types model the platform's durable event categories per CLAUDE.md:
agent lifecycle, workflow state changes, audit events, and long-running
task completion.
"""

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, ClassVar, Optional

from pydantic import BaseModel, Field


def _utcnow_iso() -> str:
    """Current UTC time as an ISO 8601 string."""
    return datetime.now(timezone.utc).isoformat()


def _new_event_id() -> str:
    """Generate a new unique event ID."""
    return str(uuid.uuid4())


class EventEnvelope(BaseModel):
    """Metadata wrapper attached to every published event.

    Kept separate from the event payload so producers/consumers can
    inspect routing and retry metadata without deserializing the full
    domain payload.
    """

    event_id: str = Field(default_factory=_new_event_id, description="Unique event ID (idempotency key)")
    event_type: str = Field(..., description="Event type, e.g. 'agent.created'")
    source: str = Field(..., description="Service that produced the event")
    timestamp: str = Field(default_factory=_utcnow_iso, description="Event creation time (ISO 8601)")
    correlation_id: Optional[str] = Field(None, description="Correlation ID for distributed tracing")
    schema_version: str = Field(default="1.0", description="Event schema version")
    retry_count: int = Field(default=0, description="Number of delivery attempts so far")


class BaseEvent(BaseModel):
    """Base class for all domain events.

    Subclasses declare `event_type` as a ClassVar so producers can
    derive routing/topic information without instantiating the event,
    and set it automatically on the envelope at publish time.
    """

    event_type: ClassVar[str] = "event.base"

    def envelope(self, source: str, correlation_id: Optional[str] = None) -> EventEnvelope:
        """Build the envelope for this event instance.

        Args:
            source: Name of the publishing service
            correlation_id: Optional correlation ID for tracing

        Returns:
            A populated EventEnvelope
        """
        return EventEnvelope(
            event_type=self.event_type,
            source=source,
            correlation_id=correlation_id,
        )


class AgentStatus(str, Enum):
    """Agent lifecycle status values."""

    CREATED = "created"
    UPDATED = "updated"
    DELETED = "deleted"
    ACTIVATED = "activated"
    DEACTIVATED = "deactivated"


class AgentLifecycleEvent(BaseEvent):
    """Agent registration/lifecycle change event.

    Published to the `agent.events` topic whenever an agent is
    registered, updated, deleted, or has its activation state changed.
    """

    event_type: ClassVar[str] = "agent.lifecycle"

    agent_id: str = Field(..., description="Agent ID")
    agent_name: str = Field(..., description="Agent name")
    status: AgentStatus = Field(..., description="Lifecycle status")
    owner_id: str = Field(..., description="Owning user/team ID")
    version: Optional[str] = Field(None, description="Agent version, if applicable")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional agent metadata")


class WorkflowState(str, Enum):
    """Workflow execution state values."""

    STARTED = "started"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"


class WorkflowStateChangedEvent(BaseEvent):
    """Workflow execution state transition event.

    Published to the `workflow.events` topic by the workflow engine
    whenever a Temporal workflow changes state.
    """

    event_type: ClassVar[str] = "workflow.state_changed"

    workflow_id: str = Field(..., description="Workflow execution ID")
    workflow_type: str = Field(..., description="Workflow type name")
    state: WorkflowState = Field(..., description="New workflow state")
    previous_state: Optional[WorkflowState] = Field(None, description="Previous workflow state")
    result: Optional[dict[str, Any]] = Field(None, description="Workflow result, if completed")
    error: Optional[str] = Field(None, description="Error message, if failed")


class TaskCompletionEvent(BaseEvent):
    """Long-running task completion event.

    Published to the `task.events` topic when an asynchronous,
    long-running task (e.g. a Temporal activity) finishes.
    """

    event_type: ClassVar[str] = "task.completed"

    task_id: str = Field(..., description="Task ID")
    workflow_id: Optional[str] = Field(None, description="Parent workflow ID, if any")
    duration_seconds: float = Field(..., description="Task execution duration in seconds")
    success: bool = Field(..., description="Whether the task completed successfully")
    result: Optional[dict[str, Any]] = Field(None, description="Task result payload")
    error: Optional[str] = Field(None, description="Error message, if unsuccessful")


class AuditAction(str, Enum):
    """Audit-loggable action categories."""

    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    LOGIN = "login"
    LOGOUT = "logout"
    PERMISSION_CHANGE = "permission_change"


class AuditEvent(BaseEvent):
    """Audit log event for compliance and traceability.

    Published to the `audit.events` topic for any action that must be
    durably recorded, e.g. resource mutations or authentication events.
    """

    event_type: ClassVar[str] = "audit.action"

    actor_id: str = Field(..., description="ID of the user/service performing the action")
    action: AuditAction = Field(..., description="Action performed")
    resource_type: str = Field(..., description="Type of resource acted upon, e.g. 'agent'")
    resource_id: str = Field(..., description="ID of the resource acted upon")
    details: dict[str, Any] = Field(default_factory=dict, description="Additional audit details")
    ip_address: Optional[str] = Field(None, description="Source IP address, if applicable")


class DeadLetterEvent(BaseModel):
    """Wrapper for events routed to a dead-letter queue.

    Preserves the original envelope, the raw payload bytes (base64 is
    handled by the producer/consumer, not this model), and the failure
    reason so the DLQ topic is self-describing and replayable.
    """

    original_topic: str = Field(..., description="Topic the message originally failed on")
    envelope: EventEnvelope = Field(..., description="Original event envelope")
    payload: dict[str, Any] = Field(..., description="Original event payload")
    failure_reason: str = Field(..., description="Exception message that caused the failure")
    failed_at: str = Field(default_factory=_utcnow_iso, description="Time the message was dead-lettered")
    retry_count: int = Field(..., description="Number of delivery attempts before dead-lettering")


__all__ = [
    "EventEnvelope",
    "BaseEvent",
    "AgentStatus",
    "AgentLifecycleEvent",
    "WorkflowState",
    "WorkflowStateChangedEvent",
    "TaskCompletionEvent",
    "AuditAction",
    "AuditEvent",
    "DeadLetterEvent",
]
