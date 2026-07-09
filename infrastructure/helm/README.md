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
- `kong/` — **complete and installable.** Wraps the upstream
  [Kong Gateway](https://github.com/Kong/kong) OSS Helm chart
  (`kong/kong` from `charts.konghq.com`) in DB-less/declarative mode. Kong
  is the platform's **sole** API Gateway, for both external and internal
  service-to-service traffic — there is no separate custom gateway.
  Unlike Kuadrant, this has a local Docker Compose equivalent (the `kong`
  service in `docker-compose.yml`, config in
  `infrastructure/docker/kong.yml`) since it needs neither Gateway API
  CRDs nor a service mesh. See its own README for install instructions.

Local development does not use Helm at all — it uses
`docker-compose.yml` at the repo root. See `docs/STRUCTURE.md` for the full
picture of what's implemented vs. planned across `infrastructure/`.
