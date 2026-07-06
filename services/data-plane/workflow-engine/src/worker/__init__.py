"""Temporal worker - executes workflows and activities."""

from temporalio.client import Client
from temporalio.worker import Worker
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor

from platform_sdk import get_logger
from src.workflows import (
    SimpleDataProcessingWorkflow,
    LongRunningWorkflow,
    HumanApprovalWorkflow,
    ComplexOrchestrationWorkflow,
)
from src.activities import (
    process_data,
    send_notification,
    validate_input,
    save_result,
    fetch_external_data,
    send_approval_request,
    execute_long_task,
)

logger = get_logger(__name__)


class TemporalWorker:
    """Manages Temporal worker lifecycle."""

    def __init__(
        self,
        temporal_host: str = "localhost",
        temporal_port: int = 7233,
        namespace: str = "default",
        task_queue: str = "default-task-queue",
    ):
        """Initialize worker configuration."""
        self.temporal_host = temporal_host
        self.temporal_port = temporal_port
        self.namespace = namespace
        self.task_queue = task_queue
        self.client: Client | None = None
        self.worker: Worker | None = None

    async def initialize(self) -> None:
        """Initialize Temporal client and configure observability."""
        try:
            # Setup Jaeger tracing for Temporal
            jaeger_exporter = JaegerExporter(
                agent_host_name="jaeger",
                agent_port=6831,
            )
            trace_provider = TracerProvider()
            trace_provider.add_span_processor(SimpleSpanProcessor(jaeger_exporter))

            # NOTE: trace_provider is not currently wired into the Temporal
            # client/worker -- doing so requires passing a configured
            # temporalio.runtime.Runtime(telemetry=TelemetryConfig(...)) into
            # Client.connect() below, which isn't done here yet. This means
            # Temporal-side spans aren't actually exported to Jaeger despite
            # this setup; tracked as a gap, not fixed as part of this pass.

            # Create Temporal client
            self.client = await Client.connect(
                f"{self.temporal_host}:{self.temporal_port}",
                namespace=self.namespace,
            )

            logger.info(f"Connected to Temporal at {self.temporal_host}:{self.temporal_port}")
            logger.info(f"Using namespace: {self.namespace}, task queue: {self.task_queue}")

        except Exception as e:
            logger.error(f"Failed to initialize Temporal client: {str(e)}")
            raise

    async def start(self) -> None:
        """Start the worker."""
        if not self.client:
            await self.initialize()

        try:
            # Create worker with all workflows and activities
            self.worker = Worker(
                self.client,
                task_queue=self.task_queue,
                workflows=[
                    SimpleDataProcessingWorkflow,
                    LongRunningWorkflow,
                    HumanApprovalWorkflow,
                    ComplexOrchestrationWorkflow,
                ],
                activities=[
                    process_data,
                    send_notification,
                    validate_input,
                    save_result,
                    fetch_external_data,
                    send_approval_request,
                    execute_long_task,
                ],
            )

            logger.info(f"Starting Temporal worker for task queue: {self.task_queue}")
            logger.info("Registered workflows: 4")
            logger.info("Registered activities: 7")

            await self.worker.run()

        except Exception as e:
            logger.error(f"Worker error: {str(e)}")
            raise

    async def shutdown(self) -> None:
        """Shutdown the worker gracefully."""
        if self.worker:
            logger.info("Shutting down Temporal worker...")
            await self.worker.shutdown()

        if self.client:
            self.client.close()
            logger.info("Temporal client closed")


async def run_worker(
    temporal_host: str = "localhost",
    temporal_port: int = 7233,
    namespace: str = "default",
    task_queue: str = "default-task-queue",
) -> None:
    """Run Temporal worker with signal handling."""
    worker = TemporalWorker(
        temporal_host=temporal_host,
        temporal_port=temporal_port,
        namespace=namespace,
        task_queue=task_queue,
    )

    try:
        await worker.initialize()
        logger.info("Worker initialized successfully")

        # Run worker (blocks until interrupted)
        await worker.start()

    except KeyboardInterrupt:
        logger.info("Received interrupt signal")
        await worker.shutdown()

    except Exception as e:
        logger.error(f"Fatal error: {str(e)}")
        await worker.shutdown()
        raise


__all__ = ["TemporalWorker", "run_worker"]
