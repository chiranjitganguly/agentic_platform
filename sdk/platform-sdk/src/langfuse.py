"""Langfuse LLM-observability wiring for LiteLLM.

This is intended to be used at the single point where LLM calls fan out to
providers — litellm-service — rather than in every agent, since LiteLLM
supports Langfuse as a success/failure callback natively.
"""

from platform_sdk.config import Settings


def get_langfuse_litellm_callback(settings: Settings) -> list[str]:
    """Return the LiteLLM callback names to enable for Langfuse tracing.

    Reads Langfuse credentials into the environment variables LiteLLM's
    Langfuse callback expects (LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY,
    LANGFUSE_HOST), then returns the callback name to add to
    `litellm.success_callback` / `litellm.failure_callback`.

    Args:
        settings: Platform settings

    Returns:
        ["langfuse"] if Langfuse is enabled and configured, otherwise [].
    """
    if not settings.langfuse_enabled:
        return []

    if not settings.langfuse_public_key or not settings.langfuse_secret_key:
        return []

    import os

    os.environ["LANGFUSE_PUBLIC_KEY"] = settings.langfuse_public_key
    os.environ["LANGFUSE_SECRET_KEY"] = settings.langfuse_secret_key
    os.environ["LANGFUSE_HOST"] = settings.langfuse_host

    return ["langfuse"]
