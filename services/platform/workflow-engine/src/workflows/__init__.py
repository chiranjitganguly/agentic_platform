"""Temporal workflows - orchestration of activities."""

from typing import Any, Dict, Optional, List
from datetime import timedelta
from temporalio import workflow
from temporalio.common import RetryPolicy as TemporalRetryPolicy

from src.activities import (
    process_data,
    send_notification,
    validate_input,
    save_result,
    fetch_external_data,
    send_approval_request,
    execute_long_task,
)
from src.models import ApprovalResponse, ApprovalStatus


@workflow.defn
class SimpleDataProcessingWorkflow:
    """Simple workflow that processes data with retry policy."""

    @workflow.run
    async def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute simple data processing workflow."""
        workflow.logger.info(f"Starting SimpleDataProcessingWorkflow with {input_data}")

        # Define retry policy
        retry_policy = TemporalRetryPolicy(
            initial_interval=timedelta(seconds=1),
            backoff_coefficient=2.0,
            maximum_interval=timedelta(seconds=60),
            maximum_attempts=3,
        )

        # Execute activities with retry policy
        try:
            # Validate input
            is_valid = await workflow.execute_activity(
                validate_input,
                input_data,
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=retry_policy,
            )

            if not is_valid:
                workflow.logger.error("Input validation failed")
                return {"status": "failed", "error": "Invalid input"}

            # Process data
            result = await workflow.execute_activity(
                process_data,
                input_data,
                start_to_close_timeout=timedelta(seconds=60),
                retry_policy=retry_policy,
            )

            # Save result
            saved = await workflow.execute_activity(
                save_result,
                "simple-workflow",
                result,
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=retry_policy,
            )

            workflow.logger.info("SimpleDataProcessingWorkflow completed successfully")
            return {"status": "completed", "result": result, "saved": saved}

        except Exception as e:
            workflow.logger.error(f"Workflow failed: {str(e)}")
            return {"status": "failed", "error": str(e)}


@workflow.defn
class LongRunningWorkflow:
    """Long-running workflow with progress tracking and heartbeats."""

    @workflow.run
    async def run(self, task_id: str, duration_seconds: int = 30) -> Dict[str, Any]:
        """Execute long-running workflow."""
        workflow.logger.info(f"Starting LongRunningWorkflow: {task_id}")

        retry_policy = TemporalRetryPolicy(
            initial_interval=timedelta(seconds=2),
            backoff_coefficient=2.0,
            maximum_interval=timedelta(seconds=120),
            maximum_attempts=2,
        )

        try:
            # Execute long task with heartbeats
            result = await workflow.execute_activity(
                execute_long_task,
                task_id,
                duration_seconds,
                start_to_close_timeout=timedelta(seconds=duration_seconds + 10),
                heartbeat_timeout=timedelta(seconds=5),
                retry_policy=retry_policy,
            )

            # Send completion notification
            await workflow.execute_activity(
                send_notification,
                "admin@example.com",
                f"Task {task_id} completed successfully",
                "email",
                start_to_close_timeout=timedelta(seconds=30),
            )

            workflow.logger.info("LongRunningWorkflow completed")
            return {"status": "completed", "result": result}

        except Exception as e:
            workflow.logger.error(f"LongRunningWorkflow failed: {str(e)}")
            return {"status": "failed", "error": str(e)}


@workflow.defn
class HumanApprovalWorkflow:
    """Workflow that requires human approval with timeout."""

    approval_response: Optional[ApprovalResponse] = None

    @workflow.run
    async def run(
        self,
        approval_id: str,
        title: str,
        description: str,
        approvers: List[str],
        timeout_seconds: int = 3600,
    ) -> Dict[str, Any]:
        """Execute workflow with human approval gate."""
        workflow.logger.info(f"Starting HumanApprovalWorkflow: {approval_id}")

        try:
            # Send approval request
            await workflow.execute_activity(
                send_approval_request,
                approval_id,
                title,
                description,
                approvers,
                start_to_close_timeout=timedelta(seconds=30),
            )

            workflow.logger.info(f"Approval request sent for {approval_id}")

            # Wait for approval response with timeout
            approval_timeout = timedelta(seconds=timeout_seconds)
            approval_response = await workflow.wait_condition(
                lambda: self.approval_response is not None,
                timeout=approval_timeout,
            )

            if self.approval_response is None:
                workflow.logger.error("Approval timed out")
                return {
                    "status": "timeout",
                    "approval_id": approval_id,
                    "error": "Approval request timed out",
                }

            if self.approval_response.approved:
                workflow.logger.info(f"Approval {approval_id} approved by {self.approval_response.approver_id}")

                # Execute approval action
                result = await workflow.execute_activity(
                    process_data,
                    {"approved": True, "approval_id": approval_id},
                    start_to_close_timeout=timedelta(seconds=60),
                )

                return {
                    "status": "completed",
                    "approval_id": approval_id,
                    "approved": True,
                    "result": result,
                }
            else:
                workflow.logger.info(f"Approval {approval_id} rejected by {self.approval_response.approver_id}")
                return {
                    "status": "completed",
                    "approval_id": approval_id,
                    "approved": False,
                    "rejection_reason": self.approval_response.comment,
                }

        except Exception as e:
            workflow.logger.error(f"HumanApprovalWorkflow failed: {str(e)}")
            return {"status": "failed", "approval_id": approval_id, "error": str(e)}

    @workflow.signal
    async def set_approval_response(self, response: ApprovalResponse) -> None:
        """Signal handler for approval response."""
        workflow.logger.info(f"Received approval response: {response.approval_id}")
        self.approval_response = response


@workflow.defn
class ComplexOrchestrationWorkflow:
    """Complex workflow with parallel activities and dependencies."""

    @workflow.run
    async def run(self, workflow_id: str, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute complex orchestration workflow."""
        workflow.logger.info(f"Starting ComplexOrchestrationWorkflow: {workflow_id}")

        retry_policy = TemporalRetryPolicy(
            initial_interval=timedelta(seconds=1),
            backoff_coefficient=2.0,
            maximum_interval=timedelta(seconds=60),
            maximum_attempts=3,
        )

        try:
            # Phase 1: Validate input
            is_valid = await workflow.execute_activity(
                validate_input,
                input_data,
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=retry_policy,
            )

            if not is_valid:
                return {"status": "failed", "error": "Invalid input"}

            # Phase 2: Parallel execution of independent activities
            results = await workflow.execute_activities_parallel(
                [
                    (
                        process_data,
                        input_data,
                        {"start_to_close_timeout": timedelta(seconds=60), "retry_policy": retry_policy},
                    ),
                    (
                        fetch_external_data,
                        "source-1",
                        {"start_to_close_timeout": timedelta(seconds=30), "retry_policy": retry_policy},
                    ),
                ]
            )

            process_result = results[0]
            external_data = results[1]

            workflow.logger.info(f"Parallel phase completed: {len(results)} activities")

            # Phase 3: Dependent activity (uses results from phase 2)
            combined_data = {
                "processed": process_result,
                "external": external_data,
                "workflow_id": workflow_id,
            }

            saved = await workflow.execute_activity(
                save_result,
                workflow_id,
                combined_data,
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=retry_policy,
            )

            # Phase 4: Notification
            await workflow.execute_activity(
                send_notification,
                "admin@example.com",
                f"Workflow {workflow_id} completed successfully",
                "email",
                start_to_close_timeout=timedelta(seconds=30),
            )

            workflow.logger.info("ComplexOrchestrationWorkflow completed")
            return {
                "status": "completed",
                "workflow_id": workflow_id,
                "result": combined_data,
            }

        except Exception as e:
            workflow.logger.error(f"ComplexOrchestrationWorkflow failed: {str(e)}")
            return {"status": "failed", "workflow_id": workflow_id, "error": str(e)}


__all__ = [
    "SimpleDataProcessingWorkflow",
    "LongRunningWorkflow",
    "HumanApprovalWorkflow",
    "ComplexOrchestrationWorkflow",
]
