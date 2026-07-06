"""Demo: two agents communicating over the A2A protocol.

Orchestrates a call chain across two independently running agent
services, each with its own A2A endpoint:

    1. Discover the Research Agent (research-agent) via its Agent Card
    2. Ask it to research a topic (A2A streaming)
    3. Discover the Google ADK Agent (google-adk-agent) via its Agent Card
    4. Send it the research findings, asking for a plain-language summary
       (A2A streaming), demonstrating a genuine agent-to-agent handoff:
       the second agent's input is the first agent's A2A output, not a
       hardcoded string.

Run both agent services first (see each agent's README), then:

    RESEARCH_AGENT_URL=http://localhost:8011 \\
    GOOGLE_ADK_AGENT_URL=http://localhost:8010 \\
    SECRET_KEY=<same secret both agents were started with> \\
    python demo_a2a_two_agents.py
"""

import asyncio
import os

from platform_sdk import (
    A2AAgentClient,
    A2ARemoteAgentError,
    A2ARemoteAgentTimeoutError,
    JWTManager,
    Settings,
    build_authenticated_headers,
    get_logger,
)

logger = get_logger(__name__)

RESEARCH_AGENT_URL = os.getenv("RESEARCH_AGENT_URL", "http://localhost:8011")
GOOGLE_ADK_AGENT_URL = os.getenv("GOOGLE_ADK_AGENT_URL", "http://localhost:8010")
DEMO_TOPIC = os.getenv("DEMO_TOPIC", "the impact of renewable energy on electrical grid stability")


async def main() -> None:
    """Run the two-agent A2A demo end to end."""
    settings = Settings()
    jwt_manager = JWTManager(settings)
    # A single caller identity ("demo-orchestrator") authenticates to both
    # agents; each agent independently verifies the token against the
    # SECRET_KEY they were started with, which must match across agents
    # for A2A calls between platform services to succeed.
    headers = build_authenticated_headers(jwt_manager, subject="demo-orchestrator")

    print("=" * 70)
    print("A2A TWO-AGENT DEMO")
    print("=" * 70)

    print(f"\n[1] Discovering Research Agent at {RESEARCH_AGENT_URL} ...")
    try:
        async with A2AAgentClient.discover(RESEARCH_AGENT_URL, headers=headers, timeout_seconds=60.0) as researcher:
            print(f"    Discovered: {researcher.agent_name} (streaming={researcher.supports_streaming})")

            print(f"\n[2] Sending research request: {DEMO_TOPIC!r}")
            print("    Streaming response:")
            findings_chunks: list[str] = []
            async for chunk in researcher.stream_text(DEMO_TOPIC, timeout_seconds=60.0):
                print(f"      > {chunk[:100]}")
                findings_chunks.append(chunk)

            # The final artifact chunk carries the complete research
            # summary (see ResearchAgentExecutor.execute), which is
            # what gets handed to the second agent below.
            findings = findings_chunks[-1] if findings_chunks else ""

    except A2ARemoteAgentTimeoutError as e:
        print(f"    TIMEOUT calling Research Agent: {e}")
        return
    except A2ARemoteAgentError as e:
        print(f"    ERROR calling Research Agent: {e}")
        return

    print(f"\n[3] Discovering Google ADK Agent at {GOOGLE_ADK_AGENT_URL} ...")
    try:
        async with A2AAgentClient.discover(GOOGLE_ADK_AGENT_URL, headers=headers, timeout_seconds=60.0) as summarizer:
            print(f"    Discovered: {summarizer.agent_name} (streaming={summarizer.supports_streaming})")

            summary_prompt = f"Summarize the following research for a general audience:\n\n{findings}"

            print("\n[4] Handing off research findings for summarization")
            print("    Streaming response:")
            summary_chunks: list[str] = []
            async for chunk in summarizer.stream_text(summary_prompt, timeout_seconds=60.0):
                print(f"      > {chunk[:100]}")
                summary_chunks.append(chunk)

            summary = summary_chunks[-1] if summary_chunks else ""

    except A2ARemoteAgentTimeoutError as e:
        print(f"    TIMEOUT calling Google ADK Agent: {e}")
        return
    except A2ARemoteAgentError as e:
        print(f"    ERROR calling Google ADK Agent: {e}")
        return

    print("\n" + "=" * 70)
    print("FINAL RESULT (Research Agent -> Google ADK Agent handoff)")
    print("=" * 70)
    print(summary)
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
