# Agent Platform Documentation

Enterprise Agent Platform — a Kubernetes-ready agent orchestration platform
for hosting, managing, and observing AI agents built with LangGraph,
LangChain, and optionally Google ADK.

- [Architecture](ARCHITECTURE.md) — control plane / data plane / shared
  services layout, key architectural decisions
- [Architecture (visual reference)](ARCHITECTURE.html) — the same content
  as above, as a diagram-based HTML page; open directly in a browser
- [Structure](STRUCTURE.md) — canonical repo layout, per-service ports and
  purpose, MCP Gateway's two implementations

See the root `CLAUDE.md` for development setup, code standards, and
conventions for adding new agents, MCP servers, and Temporal workflows.
