# Helm Charts

**Status: partially implemented.**

- `Chart.yaml` / `values.yaml` — a root chart shell declaring Bitnami
  subchart dependencies (PostgreSQL, Redis, MinIO) and a `values.yaml`
  describing intended per-service settings. **There is no `templates/`
  directory**, so `helm install` against this chart today deploys only the
  Bitnami infrastructure subcharts — none of this platform's own services
  (agent-registry, memory-service, etc.) have templates yet. Don't assume
  this chart deploys the full platform.
- `mcp-gateway-kuadrant/` — **complete and installable.** Wraps the upstream
  [Kuadrant MCP Gateway](https://github.com/Kuadrant/mcp-gateway) OCI chart
  with this platform's values. This is the production MCP Gateway path; see
  its own README for prerequisites (Kubernetes cluster, Gateway API, Istio)
  and install instructions.

Local development does not use Helm at all — it uses
`docker-compose.yml` at the repo root. See `docs/STRUCTURE.md` for the full
picture of what's implemented vs. planned across `infrastructure/`.
