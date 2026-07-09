"""Temporal workflow client - for starting and managing workflows."""

from typing import Any, Dict
from datetime import timedelta
from temporalio.client import Client
from temporalio.service import RPCError, RPCStatusCode

from platform_sdk import get_logger
from src.models import ApprovalResponse
from src.workflows import (
    SimpleDataProcessingWorkflow,
    LongRunningWorkflow,
    HumanApprovalWorkflow,
    ComplexOrchestrationWorkflow,
)

logger = get_logger(__name__)


class WorkflowClient:
    """Client for interacting with Temporal workflows."""

    def __init__(
        self,
        client: Client,
        namespace: str = "default",
    ):
        """Initialize workflow client."""
        self.client = client
        self.namespace = namespace

    async def start_simple_workflow(
        self,
        workflow_id: str,
        input_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Start a simple data processing workflow."""
        logger.info(f"Starting SimpleDataProcessingWorkflow: {workflow_id}")

        try:
            handle = await self.client.start_workflow(
                SimpleDataProcessingWorkflow.run,
                input_data,
                id=workflow_id,
                task_queue="default-task-queue",
                workflow_execution_timeout=timedelta(minutes=10),
            )

            return {
                "workflow_id": handle.id,
                "run_id": handle.result_run_id,
                "started": True,
                "workflow_type": "SimpleDataProcessingWorkflow",
            }

        except Exception as e:
            logger.error(f"Failed to start workflow: {str(e)}")
            return {"workflow_id": workflow_id, "started": False, "error": str(e)}

    async def start_long_running_workflow(
        self,
        workflow_id: str,
        task_id: str,
        duration_seconds: int = 30,
    ) -> Dict[str, Any]:
        """Start a long-running workflow with heartbeats."""
        logger.info(f"Starting LongRunningWorkflow: {workflow_id}")

        try:
            handle = await self.client.start_workflow(
                LongRunningWorkflow.run,
                task_id,
                duration_seconds,
                id=workflow_id,
                task_queue="default-task-queue",
                workflow_execution_timeout=timedelta(seconds=duration_seconds + 60),
            )

            return {
                "workflow_id": handle.id,
                "run_id": handle.result_run_id,
                "started": True,
                "workflow_type": "LongRunningWorkflow",
                "estimated_duration": duration_seconds,
            }

        except Exception as e:
            logger.error(f"Failed to start long-running workflow: {str(e)}")
            return {"workflow_id": workflow_id, "started": False, "error": str(e)}

    async def start_approval_workflow(
        self,
        workflow_id: str,
        approval_id: str,
        title: str,
        description: str,
        approvers: list[str],
        timeout_seconds: int = 3600,
    ) -> Dict[str, Any]:
        """Start a workflow requiring human approval."""
        logger.info(f"Starting HumanApprovalWorkflow: {workflow_id}")

        try:
            handle = await self.client.start_workflow(
                HumanApprovalWorkflow.run,
                approval_id,
                title,
                description,
                approvers,
                timeout_seconds,
                id=workflow_id,
                task_queue="default-task-queue",
                workflow_execution_timeout=timedelta(seconds=timeout_seconds + 300),
            )

            return {
                "workflow_id": handle.id,
                "run_id": handle.result_run_id,
                "started": True,
                "workflow_type": "HumanApprovalWorkflow",
                "approval_id": approval_id,
                "timeout_seconds": timeout_seconds,
            }

        except Exception as e:
            logger.error(f"Failed to start approval workflow: {str(e)}")
            return {"workflow_id": workflow_id, "started": False, "error": str(e)}

    async def start_complex_workflow(
        self,
        workflow_id: str,
        input_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Start a complex orchestration workflow."""
        logger.info(f"Starting ComplexOrchestrationWorkflow: {workflow_id}")

        try:
            handle = await self.client.start_workflow(
                ComplexOrchestrationWorkflow.run,
                workflow_id,
                input_data,
                id=workflow_id,
                task_queue="default-task-queue",
                workflow_execution_timeout=timedelta(minutes=30),
            )

            return {
                "workflow_id": handle.id,
                "run_id": handle.result_run_id,
                "started": True,
                "workflow_type": "ComplexOrchestrationWorkflow",
            }

        except Exception as e:
            logger.error(f"Failed to start complex workflow: {str(e)}")
            return {"workflow_id": workflow_id, "started": False, "error": str(e)}

    async def get_workflow_result(
        self,
        workflow_id: str,
    ) -> Dict[str, Any]:
        """Get the result of a workflow execution."""
        logger.info(f"Fetching result for workflow: {workflow_id}")

        try:
            handle = self.client.get_workflow_handle(workflow_id)
            result = await handle.result()

            logger.info(f"Workflow {workflow_id} completed with result: {result}")
            return {"workflow_id": workflow_id, "result": result, "found": True}

        except RPCError as e:
            # temporalio has no distinct WorkflowNotFoundError; a missing
            # workflow surfaces as an RPCError with NOT_FOUND status
            # (confirmed by reproduction against the installed SDK
            # version's temporalio.service module).
            if e.status == RPCStatusCode.NOT_FOUND:
                logger.error(f"Workflow not found: {workflow_id}")
                return {"workflow_id": workflow_id, "found": False, "error": "Workflow not found"}
            logger.error(f"Failed to get workflow result: {str(e)}")
            return {"workflow_id": workflow_id, "found": False, "error": str(e)}

        except Exception as e:
            logger.error(f"Failed to get workflow result: {str(e)}")
            return {"workflow_id": workflow_id, "found": False, "error": str(e)}

    async def get_workflow_status(
        self,
        workflow_id: str,
    ) -> Dict[str, Any]:
        """Get the status of a workflow execution."""
        logger.info(f"Fetching status for workflow: {workflow_id}")

        try:
            handle = self.client.get_workflow_handle(workflow_id)
            description = await handle.describe()

            status = {
                "workflow_id": workflow_id,
                "workflow_type": description.type.name,
                "start_time": description.start_time.isoformat(),
                "status": description.status.name,
                "execution_duration": description.start_time.isoformat() if description.close_time else None,
                "memo": description.memo,
            }

            if description.close_time:
                status["close_time"] = description.close_time.isoformat()

            logger.info(f"Workflow {workflow_id} status: {status['status']}")
            return status

        except RPCError as e:
            if e.status == RPCStatusCode.NOT_FOUND:
                logger.error(f"Workflow not found: {workflow_id}")
                return {"workflow_id": workflow_id, "found": False, "error": "Workflow not found"}
            logger.error(f"Failed to get workflow status: {str(e)}")
            return {"workflow_id": workflow_id, "error": str(e)}

        except Exception as e:
            logger.error(f"Failed to get workflow status: {str(e)}")
            return {"workflow_id": workflow_id, "error": str(e)}

    async def send_approval_response(
        self,
        workflow_id: str,
        approval_response: ApprovalResponse,
    ) -> Dict[str, Any]:
        """Send an approval response to a workflow."""
        logger.info(f"Sending approval response to workflow: {workflow_id}")

        try:
            handle = self.client.get_workflow_handle(workflow_id)
            await handle.signal(
                HumanApprovalWorkflow.set_approval_response,
                approval_response,
            )

            logger.info(f"Approval response sent for workflow {workflow_id}")
            return {
                "workflow_id": workflow_id,
                "sent": True,
                "approval_id": approval_response.approval_id,
            }

        except Exception as e:
            logger.error(f"Failed to send approval response: {str(e)}")
            return {"workflow_id": workflow_id, "sent": False, "error": str(e)}

    async def cancel_workflow(
        self,
        workflow_id: str,
    ) -> Dict[str, Any]:
        """Cancel a running workflow."""
        logger.info(f"Cancelling workflow: {workflow_id}")

        try:
            handle = self.client.get_workflow_handle(workflow_id)
            await handle.cancel()

            logger.info(f"Workflow {workflow_id} cancelled")
            return {"workflow_id": workflow_id, "cancelled": True}

        except Exception as e:
            logger.error(f"Failed to cancel workflow: {str(e)}")
            return {"workflow_id": workflow_id, "cancelled": False, "error": str(e)}


async def create_client(
    temporal_host: str = "localhost",
    temporal_port: int = 7233,
    namespace: str = "default",
) -> WorkflowClient:
    """Create and return a workflow client."""
    client = await Client.connect(
        f"{temporal_host}:{temporal_port}",
        namespace=namespace,
    )
    return WorkflowClient(client, namespace)


__all__ = ["WorkflowClient", "create_client"]
