"""Temporal workflow client for durable orchestration."""

from typing import Any, Optional

from temporalio.client import Client, TLSConfig

from platform_sdk.config import Settings
from platform_sdk.logging import get_logger

logger = get_logger(__name__)


class TemporalClient:
    """Temporal async client wrapper for workflow orchestration."""

    def __init__(self, settings: Settings):
        """Initialize Temporal client.

        Args:
            settings: Platform settings
        """
        self.settings = settings
        self.client: Optional[Client] = None

    async def initialize(self) -> None:
        """Initialize Temporal client connection."""
        try:
            target_host = f"{self.settings.temporal_host}:{self.settings.temporal_port}"

            self.client = await Client.connect(
                target_host,
                namespace=self.settings.temporal_namespace,
            )

            logger.info(
                "Temporal client initialized",
                host=self.settings.temporal_host,
                port=self.settings.temporal_port,
                namespace=self.settings.temporal_namespace,
            )
        except Exception as e:
            logger.error("Failed to initialize Temporal client", error=str(e))
            raise

    async def close(self) -> None:
        """Close Temporal client connection."""
        if self.client:
            await self.client.aclose()
            logger.info("Temporal client closed")

    async def execute_workflow(
        self,
        workflow: Any,
        input_data: Any,
        workflow_id: str,
        task_queue: Optional[str] = None,
    ) -> Any:
        """Execute a Temporal workflow.

        Args:
            workflow: Workflow class/function
            input_data: Input data for workflow
            workflow_id: Unique workflow ID
            task_queue: Task queue (optional)

        Returns:
            Workflow execution result
        """
        if not self.client:
            raise RuntimeError("Temporal client not initialized")

        try:
            task_queue = task_queue or self.settings.temporal_queue

            handle = await self.client.start_workflow(
                workflow,
                input_data,
                id=workflow_id,
                task_queue=task_queue,
            )

            result = await handle.result()

            logger.info(
                "Workflow executed",
                workflow_id=workflow_id,
                workflow=workflow.__name__,
            )

            return result

        except Exception as e:
            logger.error("Workflow execution failed", error=str(e), workflow_id=workflow_id)
            raise

    async def get_workflow_handle(self, workflow_id: str) -> Any:
        """Get handle to existing workflow.

        Args:
            workflow_id: Workflow ID

        Returns:
            Workflow handle
        """
        if not self.client:
            raise RuntimeError("Temporal client not initialized")

        return self.client.get_workflow_handle(workflow_id)

    async def cancel_workflow(self, workflow_id: str) -> None:
        """Cancel a running workflow.

        Args:
            workflow_id: Workflow ID to cancel
        """
        if not self.client:
            raise RuntimeError("Temporal client not initialized")

        try:
            handle = await self.get_workflow_handle(workflow_id)
            await handle.cancel()

            logger.info("Workflow cancelled", workflow_id=workflow_id)

        except Exception as e:
            logger.error("Workflow cancellation failed", error=str(e), workflow_id=workflow_id)
            raise

    async def health_check(self) -> bool:
        """Check Temporal server connectivity.

        Returns:
            True if Temporal is accessible, False otherwise
        """
        try:
            if not self.client:
                return False

            # Simple check: list namespaces
            await self.client.list_namespaces()
            return True

        except Exception as e:
            logger.error("Temporal health check failed", error=str(e))
            return False
