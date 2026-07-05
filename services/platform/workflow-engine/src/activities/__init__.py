"""Temporal activities - discrete, idempotent work units."""

import asyncio
from typing import Any, Dict, Optional
from temporalio import activity
from platform_sdk import get_logger

logger = get_logger(__name__)


@activity.defn
async def process_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Process data in an activity."""
    activity.logger.info(f"Processing data: {data}")

    # Simulate processing
    await asyncio.sleep(1)

    result = {
        "original": data,
        "processed": True,
        "item_count": len(data.get("items", [])),
    }

    activity.logger.info(f"Data processed: {result}")
    return result


@activity.defn
async def send_notification(
    recipient: str,
    message: str,
    notification_type: str = "email",
) -> Dict[str, Any]:
    """Send a notification activity."""
    activity.logger.info(f"Sending {notification_type} to {recipient}: {message}")

    # Simulate sending notification
    await asyncio.sleep(0.5)

    result = {
        "recipient": recipient,
        "type": notification_type,
        "sent": True,
        "message_id": f"msg_{id(message)}",
    }

    activity.logger.info(f"Notification sent: {result}")
    return result


@activity.defn
async def validate_input(input_data: Dict[str, Any]) -> bool:
    """Validate input data activity."""
    activity.logger.info(f"Validating input: {input_data}")

    required_fields = ["name", "email"]
    is_valid = all(field in input_data for field in required_fields)

    activity.logger.info(f"Validation result: {is_valid}")
    return is_valid


@activity.defn
async def save_result(
    workflow_id: str,
    result: Dict[str, Any],
) -> Dict[str, Any]:
    """Save workflow result to database activity."""
    activity.logger.info(f"Saving result for workflow {workflow_id}")

    # Simulate database save
    await asyncio.sleep(0.5)

    saved_result = {
        "workflow_id": workflow_id,
        "saved": True,
        "timestamp": activity.time(),
    }

    activity.logger.info(f"Result saved: {saved_result}")
    return saved_result


@activity.defn
async def fetch_external_data(source_id: str) -> Dict[str, Any]:
    """Fetch data from external source activity."""
    activity.logger.info(f"Fetching data from source: {source_id}")

    # Simulate external API call
    await asyncio.sleep(2)

    external_data = {
        "source_id": source_id,
        "data": {"key": "value"},
        "fetched_at": activity.time(),
    }

    activity.logger.info(f"Data fetched: {external_data}")
    return external_data


@activity.defn
async def send_approval_request(
    approval_id: str,
    title: str,
    description: str,
    approvers: list[str],
) -> Dict[str, Any]:
    """Send approval request to human activity."""
    activity.logger.info(f"Sending approval request {approval_id} to {approvers}")

    approval_request = {
        "approval_id": approval_id,
        "title": title,
        "description": description,
        "approvers": approvers,
        "sent": True,
        "request_time": activity.time(),
    }

    activity.logger.info(f"Approval request sent: {approval_request}")
    return approval_request


@activity.defn
async def execute_long_task(
    task_id: str,
    duration_seconds: int = 30,
) -> Dict[str, Any]:
    """Execute a long-running task activity."""
    activity.logger.info(f"Starting long task {task_id} (duration: {duration_seconds}s)")

    # Heartbeat periodically to indicate progress
    for i in range(duration_seconds):
        activity.heartbeat({"progress": i / duration_seconds})
        await asyncio.sleep(1)

    result = {
        "task_id": task_id,
        "completed": True,
        "progress": 1.0,
        "completion_time": activity.time(),
    }

    activity.logger.info(f"Long task completed: {result}")
    return result


__all__ = [
    "process_data",
    "send_notification",
    "validate_input",
    "save_result",
    "fetch_external_data",
    "send_approval_request",
    "execute_long_task",
]
