"""Tests for platform_sdk.a2a_support against a real running A2A agent.

Runs an actual uvicorn server backed by a minimal AgentExecutor and the
real mount_a2a/JWTCallContextBuilder/A2AAgentClient code, rather than
mocking the a2a-sdk -- protocol-level bugs (e.g. response shapes that
differ between send_message and send_message_streaming, or the
CallContextBuilder exception-handling path) only surface against the
real wire protocol, which is exactly what caught the two real bugs
fixed during this module's development:

  1. TaskUpdater.new_agent_message() is synchronous (builds a Message)
     and must be passed to update_status()/complete(), not awaited or
     enqueued directly.
  2. _extract_text_from_response_root() needs to unwrap
     SendMessageSuccessResponse.result before reading .status/.message/
     .artifacts -- reading those directly off the top-level response
     root always returned an empty string for non-streaming calls.
"""

import asyncio
import socket

import httpx
import pytest
import pytest_asyncio
import uvicorn
from a2a.server.agent_execution.agent_executor import AgentExecutor
from a2a.server.agent_execution.context import RequestContext
from a2a.server.events.event_queue import EventQueue
from a2a.server.tasks.task_updater import TaskUpdater
from a2a.types import AgentCapabilities, AgentCard, AgentSkill, HTTPAuthSecurityScheme, Part, TaskState, TextPart
from a2a.utils import new_task
from fastapi import FastAPI

from platform_sdk.a2a_support import (
    A2AAgentClient,
    A2ARemoteAgentTimeoutError,
    A2ARemoteAgentUnavailableError,
    JWTCallContextBuilder,
    build_authenticated_headers,
    mount_a2a,
)
from platform_sdk.auth.jwt import JWTManager
from platform_sdk.config import Settings

TEST_SECRET_KEY = "test-secret-key-for-a2a-support-tests"


class EchoExecutor(AgentExecutor):
    """Minimal agent: streams the input back in parts, then completes with a final artifact."""

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        task = context.current_task
        if task is None:
            task = new_task(context.message)
            await event_queue.enqueue_event(task)

        updater = TaskUpdater(event_queue, task.id, task.context_id)
        await updater.start_work()

        user_text = context.get_user_input()
        for chunk in [f"Echo: {user_text}", " (streamed)"]:
            await updater.update_status(
                TaskState.working,
                message=updater.new_agent_message(parts=[Part(root=TextPart(text=chunk))]),
            )
            await asyncio.sleep(0.01)

        await updater.add_artifact(parts=[Part(root=TextPart(text=f"Echo: {user_text}"))], name="result")
        await updater.complete()

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        pass


class SlowExecutor(AgentExecutor):
    """Agent that deliberately takes longer than any reasonable test timeout, to exercise timeout handling."""

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        task = context.current_task
        if task is None:
            task = new_task(context.message)
            await event_queue.enqueue_event(task)
        updater = TaskUpdater(event_queue, task.id, task.context_id)
        await updater.start_work()
        await asyncio.sleep(5.0)
        await updater.complete()

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        pass


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _build_card(url: str) -> AgentCard:
    return AgentCard(
        name="Test Echo Agent",
        description="Test agent for platform_sdk.a2a_support",
        url=url,
        version="0.1.0",
        capabilities=AgentCapabilities(streaming=True),
        defaultInputModes=["text"],
        defaultOutputModes=["text"],
        skills=[AgentSkill(id="echo", name="echo", description="Echoes input", tags=["test"])],
        securitySchemes={"bearer": HTTPAuthSecurityScheme(scheme="bearer")},
        security=[{"bearer": []}],
    )


@pytest_asyncio.fixture
async def running_agent():
    """Start a real EchoExecutor-backed A2A agent on a free port; yield (base_url, jwt_manager)."""
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"

    settings = Settings(secret_key=TEST_SECRET_KEY)
    jwt_manager = JWTManager(settings)

    app = FastAPI()
    mount_a2a(
        app,
        agent_card=_build_card(f"{base_url}/"),
        agent_executor=EchoExecutor(),
        context_builder=JWTCallContextBuilder(jwt_manager),
    )

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    server_task = asyncio.create_task(server.serve())

    for _ in range(50):
        if server.started:
            break
        await asyncio.sleep(0.05)

    yield base_url, jwt_manager

    server.should_exit = True
    await server_task


@pytest_asyncio.fixture
async def slow_agent():
    """Start a real SlowExecutor-backed A2A agent for timeout tests."""
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"

    settings = Settings(secret_key=TEST_SECRET_KEY)
    jwt_manager = JWTManager(settings)

    app = FastAPI()
    mount_a2a(
        app,
        agent_card=_build_card(f"{base_url}/"),
        agent_executor=SlowExecutor(),
        context_builder=JWTCallContextBuilder(jwt_manager),
    )

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    server_task = asyncio.create_task(server.serve())

    for _ in range(50):
        if server.started:
            break
        await asyncio.sleep(0.05)

    yield base_url, jwt_manager

    server.should_exit = True
    await server_task


@pytest.mark.asyncio
async def test_agent_card_is_publicly_discoverable_without_auth(running_agent):
    base_url, _ = running_agent
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{base_url}/.well-known/agent.json")
        assert response.status_code == 200
        card = response.json()
        assert card["name"] == "Test Echo Agent"
        assert card["capabilities"]["streaming"] is True
        assert card["securitySchemes"]["bearer"]["scheme"] == "bearer"


@pytest.mark.asyncio
async def test_rpc_call_without_auth_header_is_rejected(running_agent):
    base_url, _ = running_agent
    async with httpx.AsyncClient() as client:
        response = await client.post(
            base_url,
            json={
                "jsonrpc": "2.0",
                "id": "1",
                "method": "message/send",
                "params": {"message": {"role": "user", "parts": [{"kind": "text", "text": "hi"}], "messageId": "m1"}},
            },
        )
        assert response.status_code == 401


@pytest.mark.asyncio
async def test_send_text_returns_final_artifact(running_agent):
    base_url, jwt_manager = running_agent
    headers = build_authenticated_headers(jwt_manager, subject="test-caller")

    async with A2AAgentClient.discover(base_url, headers=headers) as client:
        assert client.agent_name == "Test Echo Agent"
        assert client.supports_streaming is True

        result = await client.send_text("hello")
        assert result == "Echo: hello"


@pytest.mark.asyncio
async def test_stream_text_yields_incremental_chunks(running_agent):
    base_url, jwt_manager = running_agent
    headers = build_authenticated_headers(jwt_manager, subject="test-caller")

    async with A2AAgentClient.discover(base_url, headers=headers) as client:
        chunks = [chunk async for chunk in client.stream_text("hello")]

        assert chunks == ["Echo: hello", " (streamed)", "Echo: hello"]


@pytest.mark.asyncio
async def test_invalid_token_is_rejected_as_unavailable_error(running_agent):
    base_url, jwt_manager = running_agent
    wrong_manager = JWTManager(Settings(secret_key="a-completely-different-secret"))
    bad_headers = build_authenticated_headers(wrong_manager, subject="attacker")

    async with A2AAgentClient.discover(base_url, headers=bad_headers) as client:
        with pytest.raises(A2ARemoteAgentUnavailableError):
            await client.send_text("hello")


@pytest.mark.asyncio
async def test_missing_auth_header_is_rejected_as_unavailable_error(running_agent):
    base_url, _ = running_agent

    async with A2AAgentClient.discover(base_url, headers={}) as client:
        with pytest.raises(A2ARemoteAgentUnavailableError):
            await client.send_text("hello")


@pytest.mark.asyncio
async def test_timeout_is_enforced_and_raises_specific_error(slow_agent):
    base_url, jwt_manager = slow_agent
    headers = build_authenticated_headers(jwt_manager, subject="test-caller")

    async with A2AAgentClient.discover(base_url, headers=headers, timeout_seconds=30.0) as client:
        with pytest.raises(A2ARemoteAgentTimeoutError):
            await client.send_text("hello", timeout_seconds=0.2)


@pytest.mark.asyncio
async def test_discovering_nonexistent_agent_raises_unavailable_error():
    port = _free_port()  # Guaranteed nothing is listening here
    with pytest.raises(A2ARemoteAgentUnavailableError):
        async with A2AAgentClient.discover(f"http://127.0.0.1:{port}", headers={}):
            pass
