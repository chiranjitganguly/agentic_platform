"""A2A client: discovery, request routing, streaming, and timeout handling.

Wraps a2a-sdk's A2AClient with:
  - Discovery via the well-known agent card URL
  - A persistent authenticated httpx.AsyncClient (confirmed by testing
    that per-call http_kwargs on send_message()/send_message_streaming()
    do NOT merge with headers set elsewhere -- they replace whatever
    httpx_client.post()/stream() would otherwise use, so auth headers
    must live on the underlying httpx.AsyncClient to persist across calls)
  - A default per-call timeout, with A2AClientTimeoutError mapped to a
    clear TimeoutError-derived exception
"""

from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Optional
from uuid import uuid4

import httpx
from a2a.client import A2AClient
from a2a.client.errors import A2AClientError, A2AClientHTTPError, A2AClientTimeoutError
from a2a.types import (
    Message,
    MessageSendParams,
    Part,
    Role,
    SendMessageRequest,
    SendStreamingMessageRequest,
    TextPart,
)

from platform_sdk.logging import get_logger

logger = get_logger(__name__)

DEFAULT_TIMEOUT_SECONDS = 30.0


class A2ARemoteAgentError(Exception):
    """Base error for A2A remote agent call failures."""


class A2ARemoteAgentTimeoutError(A2ARemoteAgentError):
    """The remote agent did not respond within the configured timeout."""


class A2ARemoteAgentUnavailableError(A2ARemoteAgentError):
    """The remote agent could not be reached (connection failure, non-2xx response)."""


def _text_message(text: str, context_id: Optional[str] = None, task_id: Optional[str] = None) -> Message:
    """Build a single-part text Message from the caller."""
    return Message(
        role=Role.user,
        parts=[Part(root=TextPart(text=text))],
        message_id=str(uuid4()),
        context_id=context_id,
        task_id=task_id,
    )


class A2AAgentClient:
    """Discovers and calls a single remote A2A agent.

    One instance per remote agent, holding a persistent authenticated
    httpx.AsyncClient for the lifetime of the connection.
    """

    def __init__(
        self,
        httpx_client: httpx.AsyncClient,
        a2a_client: A2AClient,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        """Do not construct directly; use A2AAgentClient.discover()."""
        self._httpx_client = httpx_client
        self._client = a2a_client
        self.timeout_seconds = timeout_seconds

    @property
    def agent_name(self) -> str:
        """The remote agent's name, from its discovered AgentCard."""
        return self._client.agent_card.name

    @property
    def supports_streaming(self) -> bool:
        """Whether the remote agent's AgentCard declares streaming support."""
        return bool(self._client.agent_card.capabilities.streaming)

    @classmethod
    @asynccontextmanager
    async def discover(
        cls,
        base_url: str,
        headers: Optional[dict[str, str]] = None,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> AsyncIterator["A2AAgentClient"]:
        """Discover a remote agent and yield a client for calling it.

        Fetches the agent card from {base_url}/.well-known/agent.json,
        matching the A2A spec's discovery convention.

        Args:
            base_url: The remote agent's base URL (no trailing path)
            headers: Headers attached to every request through this client,
                typically an Authorization bearer token (see a2a_support.auth)
            timeout_seconds: Default per-request timeout

        Yields:
            A connected, discovered A2AAgentClient

        Raises:
            A2ARemoteAgentUnavailableError: The agent card could not be fetched
        """
        async with httpx.AsyncClient(headers=headers, timeout=timeout_seconds) as httpx_client:
            try:
                a2a_client = await A2AClient.get_client_from_agent_card_url(httpx_client, base_url)
            except (httpx.HTTPError, A2AClientError) as e:
                raise A2ARemoteAgentUnavailableError(f"Could not discover agent at {base_url}: {e}") from e

            logger.info(
                "a2a_agent_discovered",
                agent_name=a2a_client.agent_card.name,
                base_url=base_url,
                streaming=bool(a2a_client.agent_card.capabilities.streaming),
            )

            yield cls(httpx_client, a2a_client, timeout_seconds=timeout_seconds)

    async def send_text(self, text: str, timeout_seconds: Optional[float] = None) -> str:
        """Send a text message and wait for the complete (non-streaming) response.

        Args:
            text: Message text to send
            timeout_seconds: Override the client's default timeout for this call

        Returns:
            Concatenated text from the response's artifacts/messages

        Raises:
            A2ARemoteAgentTimeoutError: No response within the timeout
            A2ARemoteAgentUnavailableError: Connection or protocol-level failure
        """
        request = SendMessageRequest(id=str(uuid4()), params=MessageSendParams(message=_text_message(text)))

        try:
            response = await self._client.send_message(
                request,
                http_kwargs={"timeout": timeout_seconds or self.timeout_seconds},
            )
        except A2AClientTimeoutError as e:
            raise A2ARemoteAgentTimeoutError(
                f"{self.agent_name} did not respond within {timeout_seconds or self.timeout_seconds}s"
            ) from e
        except A2AClientHTTPError as e:
            raise A2ARemoteAgentUnavailableError(f"{self.agent_name} returned an error: {e}") from e
        except A2AClientError as e:
            raise A2ARemoteAgentUnavailableError(f"{self.agent_name} call failed: {e}") from e

        return _extract_text_from_response_root(response.root)

    async def stream_text(
        self,
        text: str,
        timeout_seconds: Optional[float] = None,
    ) -> AsyncGenerator[str, None]:
        """Send a text message and yield incremental text chunks as they stream in.

        Falls back gracefully if the remote agent doesn't support
        streaming: callers should check `supports_streaming` first, but
        this method still works correctly against a non-streaming agent
        that simply returns one Task event with the full result.

        Args:
            text: Message text to send
            timeout_seconds: Override the client's default timeout for the whole stream

        Yields:
            Text chunks as they arrive from the remote agent

        Raises:
            A2ARemoteAgentTimeoutError: The stream did not complete within the timeout
            A2ARemoteAgentUnavailableError: Connection or protocol-level failure
        """
        request = SendStreamingMessageRequest(id=str(uuid4()), params=MessageSendParams(message=_text_message(text)))

        try:
            async for event in self._client.send_message_streaming(
                request,
                http_kwargs={"timeout": timeout_seconds or self.timeout_seconds},
            ):
                text_chunk = _extract_text_from_response_root(event.root)
                if text_chunk:
                    yield text_chunk
        except A2AClientTimeoutError as e:
            raise A2ARemoteAgentTimeoutError(
                f"{self.agent_name} stream did not complete within {timeout_seconds or self.timeout_seconds}s"
            ) from e
        except A2AClientHTTPError as e:
            raise A2ARemoteAgentUnavailableError(f"{self.agent_name} returned an error: {e}") from e
        except A2AClientError as e:
            raise A2ARemoteAgentUnavailableError(f"{self.agent_name} stream failed: {e}") from e


def _extract_text_from_response_root(root: Any) -> str:
    """Extract concatenated text from a send_message/send_message_streaming response.

    A2A response shapes differ by call and by streaming state (confirmed
    by testing, not assumption):

      - send_message's SendMessageResponse.root is a
        SendMessageSuccessResponse wrapping the real payload one level
        deeper, under `.result` (a Task or Message) -- NOT directly on
        `root` itself. An earlier version of this function read
        `root.status`/`root.message` directly and always returned "",
        since SendMessageSuccessResponse has no such attributes.
      - send_message_streaming's SendStreamingMessageResponse.root is
        the same SendMessageSuccessResponse-style wrapper, whose
        `.result` is the individual event: Task, Message,
        TaskStatusUpdateEvent, or TaskArtifactUpdateEvent.
      - A completed Task carries its artifacts as `artifacts` (a list);
        a TaskArtifactUpdateEvent carries a single `artifact` (not a
        list) since it represents one incremental update.

    Callers needing structured data or non-text parts should inspect
    `root` directly instead of using this helper.
    """
    result = getattr(root, "result", root)
    texts: list[str] = []

    status = getattr(result, "status", None)
    message = status.message if status is not None else None
    if message is None:
        message = getattr(result, "message", None)

    if message is not None:
        for part in message.parts:
            content = part.root
            if isinstance(content, TextPart):
                texts.append(content.text)

    for artifact in _iter_artifacts(result):
        for part in artifact.parts:
            content = part.root
            if isinstance(content, TextPart):
                texts.append(content.text)

    return "".join(texts)


def _iter_artifacts(result: Any) -> list[Any]:
    """Normalize the plural `artifacts` (Task) and singular `artifact` (streaming event) shapes."""
    artifacts = getattr(result, "artifacts", None)
    if artifacts:
        return list(artifacts)

    single = getattr(result, "artifact", None)
    return [single] if single is not None else []


__all__ = [
    "A2AAgentClient",
    "A2ARemoteAgentError",
    "A2ARemoteAgentTimeoutError",
    "A2ARemoteAgentUnavailableError",
]
