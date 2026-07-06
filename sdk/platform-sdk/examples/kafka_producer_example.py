"""Sample event producer.

Demonstrates publishing the platform's durable event types (agent
lifecycle, workflow state, task completion, audit) via KafkaClient.

Run against a local Kafka broker, e.g. the one started by:
    docker compose --profile platform up -d kafka

    KAFKA_BOOTSTRAP_SERVERS=localhost:29092 python examples/kafka_producer_example.py
"""

import asyncio

from platform_sdk import (
    AgentLifecycleEvent,
    AgentStatus,
    AuditAction,
    AuditEvent,
    KafkaClient,
    Settings,
    TaskCompletionEvent,
    WorkflowState,
    WorkflowStateChangedEvent,
    get_logger,
    setup_logging,
)

SERVICE_NAME = "agent-registry"

logger = get_logger(__name__)


async def main() -> None:
    """Publish one sample event of each type."""
    settings = Settings()
    setup_logging(settings.log_level, settings.log_format)

    kafka = KafkaClient(settings)
    await kafka.initialize()

    try:
        # Agent lifecycle event -> "agent.events" topic
        await kafka.publish(
            "agent.events",
            AgentLifecycleEvent(
                agent_id="agent-123",
                agent_name="research-agent",
                status=AgentStatus.CREATED,
                owner_id="user-1",
                version="1.0.0",
                metadata={"capabilities": ["research", "summarization"]},
            ),
            source=SERVICE_NAME,
        )

        # Workflow state change -> "workflow.events" topic
        await kafka.publish(
            "workflow.events",
            WorkflowStateChangedEvent(
                workflow_id="wf-abc-001",
                workflow_type="SimpleDataProcessingWorkflow",
                state=WorkflowState.COMPLETED,
                previous_state=WorkflowState.RUNNING,
                result={"processed_records": 42},
            ),
            source="workflow-engine",
        )

        # Long-running task completion -> "task.events" topic
        await kafka.publish(
            "task.events",
            TaskCompletionEvent(
                task_id="task-789",
                workflow_id="wf-abc-001",
                duration_seconds=12.4,
                success=True,
                result={"rows_written": 1000},
            ),
            source="workflow-engine",
        )

        # Audit event -> "audit.events" topic
        await kafka.publish(
            "audit.events",
            AuditEvent(
                actor_id="user-1",
                action=AuditAction.CREATE,
                resource_type="agent",
                resource_id="agent-123",
                details={"name": "research-agent"},
                ip_address="10.0.0.5",
            ),
            source=SERVICE_NAME,
        )

        logger.info("Published 4 sample events")

    finally:
        await kafka.close()


if __name__ == "__main__":
    asyncio.run(main())
