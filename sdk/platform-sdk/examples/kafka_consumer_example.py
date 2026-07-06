"""Sample event consumer.

Demonstrates subscribing to the platform's event topics with typed
handlers, and shows the retry/dead-letter-queue path by having the
audit event handler fail on every attempt (it will retry per the
configured RetryPolicy, then land on "audit.events.dlq").

Run against a local Kafka broker after publishing sample events:
    KAFKA_BOOTSTRAP_SERVERS=localhost:29092 python examples/kafka_consumer_example.py
"""

import asyncio
from typing import Any

from platform_sdk import (
    AgentLifecycleEvent,
    EventEnvelope,
    KafkaClient,
    RetryPolicy,
    Settings,
    TaskCompletionEvent,
    WorkflowStateChangedEvent,
    get_logger,
    setup_logging,
)

logger = get_logger(__name__)


async def handle_agent_event(payload: dict[str, Any], envelope: EventEnvelope) -> None:
    """Handle an agent lifecycle event."""
    event = AgentLifecycleEvent.model_validate(payload)
    logger.info(
        "Handled agent lifecycle event",
        event_id=envelope.event_id,
        agent_id=event.agent_id,
        status=event.status.value,
    )


async def handle_workflow_event(payload: dict[str, Any], envelope: EventEnvelope) -> None:
    """Handle a workflow state change event."""
    event = WorkflowStateChangedEvent.model_validate(payload)
    logger.info(
        "Handled workflow state change",
        event_id=envelope.event_id,
        workflow_id=event.workflow_id,
        state=event.state.value,
    )


async def handle_task_event(payload: dict[str, Any], envelope: EventEnvelope) -> None:
    """Handle a task completion event."""
    event = TaskCompletionEvent.model_validate(payload)
    logger.info(
        "Handled task completion",
        event_id=envelope.event_id,
        task_id=event.task_id,
        success=event.success,
    )


async def handle_audit_event_always_fails(payload: dict[str, Any], envelope: EventEnvelope) -> None:
    """Handle an audit event.

    Deliberately raises to demonstrate the retry -> dead-letter-queue
    path: this handler will be retried per the RetryPolicy below, then
    the message is published to "audit.events.dlq" once retries are
    exhausted, and consumption of subsequent messages continues.
    """
    logger.info("Attempting to handle audit event (will fail)", event_id=envelope.event_id)
    raise RuntimeError("simulated downstream failure (e.g. audit sink unavailable)")


async def main() -> None:
    """Start consumers for each sample topic and run until interrupted."""
    settings = Settings()
    setup_logging(settings.log_level, settings.log_format)

    kafka = KafkaClient(settings)
    await kafka.initialize()

    agent_consumer = kafka.consume(
        topics=["agent.events"],
        group_id="example-agent-consumer",
        handler=handle_agent_event,
    )
    workflow_consumer = kafka.consume(
        topics=["workflow.events"],
        group_id="example-workflow-consumer",
        handler=handle_workflow_event,
    )
    task_consumer = kafka.consume(
        topics=["task.events"],
        group_id="example-task-consumer",
        handler=handle_task_event,
    )
    # Fast retry policy for the demo so the DLQ path is visible quickly.
    audit_consumer = kafka.consume(
        topics=["audit.events"],
        group_id="example-audit-consumer",
        handler=handle_audit_event_always_fails,
        retry_policy=RetryPolicy(max_retries=2, initial_delay_seconds=0.5),
    )

    await asyncio.gather(
        agent_consumer.start(),
        workflow_consumer.start(),
        task_consumer.start(),
        audit_consumer.start(),
    )

    logger.info("Consumers running. Press Ctrl+C to stop.")

    try:
        # Keep the event loop alive; consumers run their own background tasks.
        await asyncio.Event().wait()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        await kafka.close()


if __name__ == "__main__":
    asyncio.run(main())
