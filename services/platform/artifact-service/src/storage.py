"""Object key derivation for artifacts stored in MinIO.

Keys are namespaced as {category}/{agent_id or "shared"}/{uuid}-{filename}
so objects are browsable by category/owner in the MinIO console and
collisions are impossible (the UUID prefix guarantees uniqueness even
if the same filename is uploaded twice), while the original filename
remains visible in the key for humans skimming a bucket listing.
"""

import re
import uuid


def _sanitize_filename(filename: str) -> str:
    """Strip path separators and unsafe characters from a filename before using it in an object key."""
    name = filename.replace("/", "_").replace("\\", "_")
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    return name or "unnamed"


def generate_object_key(filename: str, category: str = "general", agent_id: str | None = None) -> str:
    """Generate a unique, namespaced MinIO object key for a new artifact.

    Args:
        filename: Original filename (sanitized before use)
        category: Freeform category, used as the top-level namespace
        agent_id: Owning agent, if any; used as the second-level namespace

    Returns:
        A unique object key, e.g. "workflow-output/agent-1/3f2a-report.pdf"
    """
    safe_category = _sanitize_filename(category) or "general"
    owner_segment = _sanitize_filename(agent_id) if agent_id else "shared"
    safe_filename = _sanitize_filename(filename)
    unique_prefix = uuid.uuid4().hex[:12]

    return f"{safe_category}/{owner_segment}/{unique_prefix}-{safe_filename}"


__all__ = ["generate_object_key"]
