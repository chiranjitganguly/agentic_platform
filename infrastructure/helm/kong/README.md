# Kong OSS (Production)

This wraps the upstream [Kong Gateway](https://github.com/Kong/kong) OSS
Helm chart (`kong/kong` from `https://charts.konghq.com`) with this
platform's values, running Kong in **DB-less/declarative** mode (no Kong-
managed Postgres database).

This is an **additional** gateway option alongside the existing custom
`services/control-plane/api-gateway` FastAPI service — it does not replace it.
Both route to the same set of backend services.

For local development, `docker-compose.yml` runs the same Kong OSS image
(`kong:3.7`) in the same DB-less mode; see `infrastructure/docker/kong.yml`
for the equivalent declarative config using Docker Compose hostnames
instead of in-cluster Kubernetes Service DNS names. Keep the two files'
route definitions in sync when adding or removing a backend service.

## Why DB-less mode

Declarative config (a static `kong.yml`) means Kong's routing state is
just a file — no separate database to provision, back up, or keep in sync
with a GitOps source of truth. Routes are defined once, in
`values.yaml`'s `dblessConfig.config`, and reloaded on every
`helm upgrade`.

## Architecture (what this chart deploys)

- **Kong proxy** — the actual data-plane component clients talk to, on
  ports 8000 (HTTP) / 8443 (HTTPS), exposed via a `LoadBalancer` Service.
- **Kong Admin API** — TLS-only on port 8444, `ClusterIP` (not publicly
  exposed) since it can reconfigure the entire gateway; reach it via
  `kubectl port-forward` for inspection/debugging.
- Ingress Controller mode (`ingressController.enabled`) is off — this
  deployment uses declarative routing, not Kubernetes `Ingress` or Gateway
  API resources.

## Prerequisites

A Kubernetes cluster. Unlike the Kuadrant MCP Gateway chart
(`../mcp-gateway-kuadrant/`), Kong OSS in this configuration has no
dependency on Gateway API CRDs or a service mesh — it's a plain
Deployment + Service, which is also why it has a Docker Compose
equivalent and Kuadrant does not.

## Install

```bash
./install.sh
```

Or manually:

```bash
helm repo add kong https://charts.konghq.com
helm repo update kong
export KONG_CHART_VERSION=3.4.1
helm upgrade -i kong kong/kong \
  --version ${KONG_CHART_VERSION} \
  --namespace agent-platform \
  --create-namespace \
  -f values.yaml
```

Before installing to a real cluster, edit `values.yaml`'s `dblessConfig`
routes if backend service hostnames/namespaces differ from the
`agent-platform` namespace assumed here.

## Verify

```bash
kubectl get pods -n agent-platform -l "app.kubernetes.io/instance=kong"
kubectl get svc -n agent-platform -l "app.kubernetes.io/instance=kong"

# Admin API is ClusterIP-only; port-forward to reach it
kubectl port-forward -n agent-platform svc/kong-kong-admin 8444:8444 &
curl -sk https://localhost:8444/status
```

## Adding a route

Edit `values.yaml`'s `dblessConfig.config` (a `services:`/`routes:` block
per backend, same shape as Kong's native declarative config format), then:

```bash
helm upgrade kong kong/kong --version ${KONG_CHART_VERSION} \
  --namespace agent-platform -f values.yaml
```

Kong reloads the declarative config on upgrade; no restart or manual
Admin API call needed. Make the equivalent edit to
`infrastructure/docker/kong.yml` so local dev and production stay in
sync.

## Uninstall

```bash
helm uninstall kong -n agent-platform
```
