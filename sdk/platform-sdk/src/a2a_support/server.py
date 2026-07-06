"""Mount A2A protocol support onto an existing FastAPI application.

Confirmed by testing (see the module docstrings in this package) that
a2a-sdk's A2AFastAPIApplication.add_routes_to_app() mounts cleanly
alongside a service's existing routes -- it adds POST / (JSON-RPC) and
GET /.well-known/agent.json without requiring ownership of the whole
app, so an agent keeps its existing /invoke, /card, /health endpoints
unchanged while also becoming A2A-discoverable and callable.
"""

from typing import Optional

from a2a.server.agent_execution.agent_executor import AgentExecutor
from a2a.server.apps.jsonrpc.fastapi_app import A2AFastAPIApplication
from a2a.server.apps.jsonrpc.jsonrpc_app import CallContextBuilder
from a2a.server.request_handlers.default_request_handler import DefaultRequestHandler
from a2a.server.tasks.inmemory_task_store import InMemoryTaskStore
from a2a.server.tasks.task_store import TaskStore
from a2a.types import AgentCard
from fastapi import FastAPI

from platform_sdk.logging import get_logger

logger = get_logger(__name__)


def mount_a2a(
    app: FastAPI,
    agent_card: AgentCard,
    agent_executor: AgentExecutor,
    context_builder: Optional[CallContextBuilder] = None,
    task_store: Optional[TaskStore] = None,
) -> DefaultRequestHandler:
    """Add A2A protocol routes to an existing FastAPI application.

    Adds:
        GET  /.well-known/agent.json  -- Agent Card discovery (always public)
        POST /                        -- JSON-RPC endpoint (message/send,
                                          message/stream, tasks/get, tasks/cancel, ...)

    Args:
        app: The agent's existing FastAPI application
        agent_card: This agent's A2A AgentCard (name, skills, capabilities, auth requirements)
        agent_executor: Bridges A2A task execution to the agent's own logic
        context_builder: Optional auth/context builder; if omitted, requests are
            unauthenticated (fine for local development, not for production)
        task_store: Optional task persistence; defaults to in-memory, which is
            fine for a single-process demo but loses task history on restart

    Returns:
        The DefaultRequestHandler backing these routes, exposed in case a
        caller needs to inspect task state directly (e.g. in tests)
    """
    handler = DefaultRequestHandler(
        agent_executor=agent_executor,
        task_store=task_store or InMemoryTaskStore(),
    )

    a2a_app = A2AFastAPIApplication(
        agent_card=agent_card,
        http_handler=handler,
        context_builder=context_builder,
    )
    a2a_app.add_routes_to_app(app)

    logger.info(
        "a2a_mounted",
        agent_name=agent_card.name,
        streaming=bool(agent_card.capabilities.streaming),
        authenticated=context_builder is not None,
    )

    return handler


__all__ = ["mount_a2a"]
