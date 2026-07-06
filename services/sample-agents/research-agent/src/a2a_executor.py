"""A2A AgentExecutor bridging the research agent's LangGraph logic to the A2A protocol.

Wraps the same ResearchGraph.invoke() used by the existing POST /invoke
endpoint, so this agent has two independent access paths (plain REST and
A2A) backed by identical business logic, rather than reimplementing the
research flow for A2A specifically.
"""

from a2a.server.agent_execution.agent_executor import AgentExecutor
from a2a.server.agent_execution.context import RequestContext
from a2a.server.events.event_queue import EventQueue
from a2a.server.tasks.task_updater import TaskUpdater
from a2a.types import InternalError, Part, TaskState, TextPart
from a2a.utils import new_task
from a2a.utils.errors import ServerError
from platform_sdk import get_logger

from src.graph import ResearchGraph

logger = get_logger(__name__)


class ResearchAgentExecutor(AgentExecutor):
    """Executes research tasks submitted via A2A."""

    def __init__(self, graph: ResearchGraph) -> None:
        """Initialize the executor.

        Args:
            graph: The research agent's LangGraph instance (shared with the REST /invoke endpoint)
        """
        self.graph = graph

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Run a research query submitted as an A2A task.

        Publishes progress as the task moves through working -> completed/failed,
        and produces a final artifact containing the findings and analysis.
        """
        task = context.current_task
        if task is None:
            task = new_task(context.message)
            await event_queue.enqueue_event(task)

        updater = TaskUpdater(event_queue, task.id, task.context_id)
        await updater.start_work()

        query = context.get_user_input()
        if not query:
            await updater.failed(
                message=updater.new_agent_message(parts=[Part(root=TextPart(text="Query cannot be empty"))])
            )
            return

        logger.info("a2a_research_task_started", task_id=task.id, query=query[:50])

        try:
            await updater.update_status(
                TaskState.working,
                message=updater.new_agent_message(parts=[Part(root=TextPart(text=f"Researching: {query}"))]),
            )

            result = await self.graph.invoke(query=query, max_iterations=5)

            analysis_text = result["analysis"]
            findings_text = "\n".join(f"- {finding}" for finding in result["findings"])
            summary = f"{analysis_text}\n\nFindings:\n{findings_text}"

            await updater.add_artifact(
                parts=[Part(root=TextPart(text=summary))],
                name="research_result",
                metadata={
                    "iterations": result["iterations"],
                    "findings_count": len(result["findings"]),
                },
            )
            await updater.complete()

            logger.info(
                "a2a_research_task_completed",
                task_id=task.id,
                iterations=result["iterations"],
            )

        except Exception as e:
            logger.error("a2a_research_task_failed", task_id=task.id, error=str(e))
            await updater.failed(
                message=updater.new_agent_message(parts=[Part(root=TextPart(text=f"Research failed: {e}"))])
            )

    async def cancel(self, _context: RequestContext, _event_queue: EventQueue) -> None:
        """Cancel a running research task.

        The underlying ResearchGraph.invoke() call has no cancellation
        hook (LangGraph's synchronous-per-step execution completes each
        step before this could interrupt it), so cancellation here only
        marks the task canceled for callers waiting on it; it does not
        stop in-flight LLM/tool calls. Raising ServerError signals to
        a2a-sdk that true cancellation isn't supported, per AgentExecutor's
        cancel() contract.
        """
        raise ServerError(error=InternalError(message="Cancellation is not supported by the research agent"))
