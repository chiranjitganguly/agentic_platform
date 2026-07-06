"""A2A AgentExecutor bridging the Google ADK agent to the A2A protocol.

Wraps the same GoogleADKAgent.invoke() used by the existing POST /invoke
endpoint. The agent's own session_id (for multi-turn conversation state)
is mapped from A2A's context_id, since both represent the same concept:
a stable identifier tying a sequence of messages into one conversation.
"""

from a2a.server.agent_execution.agent_executor import AgentExecutor
from a2a.server.agent_execution.context import RequestContext
from a2a.server.events.event_queue import EventQueue
from a2a.server.tasks.task_updater import TaskUpdater
from a2a.types import InternalError, Part, TextPart
from a2a.utils import new_task
from a2a.utils.errors import ServerError
from platform_sdk import get_logger

from src.agent import GoogleADKAgent

logger = get_logger(__name__)


class GoogleADKAgentExecutor(AgentExecutor):
    """Executes conversational turns submitted via A2A."""

    def __init__(self, agent: GoogleADKAgent) -> None:
        """Initialize the executor.

        Args:
            agent: The Google ADK agent instance (shared with the REST /invoke endpoint)
        """
        self.agent = agent

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Run one conversational turn submitted as an A2A task.

        Maps A2A's context_id to the agent's session_id so a sequence of
        A2A messages sharing a context_id continues the same conversation.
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

        logger.info("a2a_agent_task_started", task_id=task.id, query=query[:50])

        try:
            response_text, session_id, metadata = await self.agent.invoke(
                query=query,
                session_id=task.context_id,
            )

            await updater.add_artifact(
                parts=[Part(root=TextPart(text=response_text))],
                name="response",
                metadata=metadata,
            )
            await updater.complete()

            logger.info("a2a_agent_task_completed", task_id=task.id, session_id=session_id)

        except Exception as e:
            logger.error("a2a_agent_task_failed", task_id=task.id, error=str(e))
            await updater.failed(
                message=updater.new_agent_message(parts=[Part(root=TextPart(text=f"Agent invocation failed: {e}"))])
            )

    async def cancel(self, _context: RequestContext, _event_queue: EventQueue) -> None:
        """Cancellation is not supported: invoke() has no interruption hook."""
        raise ServerError(error=InternalError(message="Cancellation is not supported by this agent"))
