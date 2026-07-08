# Kuadrant MCP Gateway (Production)

This wraps the upstream [Kuadrant MCP Gateway](https://github.com/Kuadrant/mcp-gateway)
Helm chart (`oci://ghcr.io/kuadrant/charts/mcp-gateway`) with this platform's
values. It is the **production** MCP Gateway implementation.

For local development, use Docker Compose and
`services/control-plane/mcp-gateway` instead — that is a separate, lightweight
FastAPI implementation with no relationship to this chart. See
`docs/STRUCTURE.md`'s "MCP Gateway" section for why there are two
implementations and how the choice is made.

## Why this can't run locally

Kuadrant MCP Gateway is Envoy-based and requires:

- A Kubernetes cluster
- Gateway API CRDs
- Istio, configured as the cluster's Gateway API provider

There is no Docker Compose path for it. Running the full stack (Kubernetes +
Istio + this chart) locally via kind/k3d is possible but adds real memory
overhead (kind's own control plane, istiod, the ingress gateway pod, and a
sidecar per meshed service) — expect it to add several GB on top of
whatever else you're running, which does not fit comfortably alongside the
rest of this platform's Docker Compose stack in an 8GB budget. Reserve
kind-based testing of this chart for gateway-specific work, not day-to-day
development.

## Architecture (what this chart deploys)

- **MCP Controller** — watches `MCPServerRegistration` resources and
  reconciles the broker/router configuration and an `EnvoyFilter` in the
  Gateway's namespace.
- **MCP Broker/Router** — the actual data-plane component clients talk to
  at `/mcp`; aggregates tools from all registered backend MCP servers into
  one unified MCP server.
- **MCPGatewayExtension** (CRD) — binds this MCP Gateway instance to a
  specific `Gateway` + listener (`gatewayRef` in `values.yaml`).
- **MCPServerRegistration** (CRD, one per backend MCP server) — points at
  an `HTTPRoute` for a backend MCP server; the controller discovers tools
  from it and the broker federates them.

CRDs (`mcp.kuadrant.io/mcpgatewayextensions`, `.../mcpserverregistrations`,
`.../mcpvirtualservers`) ship inside the chart itself and are installed
automatically by `helm install` if not already present. **Helm does not
upgrade CRDs on `helm upgrade`** — if you bump `MCP_GATEWAY_VERSION` and the
new chart version changed its CRDs, apply them manually first:

```bash
kubectl apply -k "https://github.com/kuadrant/mcp-gateway/config/crd?ref=v${MCP_GATEWAY_VERSION}"
```

## Prerequisites

1. A Kubernetes cluster with Gateway API and Istio already installed and
   configured as the Gateway API provider.
2. A `Gateway` resource for this MCP Gateway to attach to. Either:
   - Point `mcpGatewayExtension.gatewayRef` in `values.yaml` at an existing
     one (find it with `kubectl get gateway -A`), or
   - Set `gateway.create: true` in `values.yaml` and let this chart create
     one.

## Install

```bash
./install.sh
```

Or manually:

```bash
export MCP_GATEWAY_VERSION=0.7.1
helm upgrade -i mcp-gateway oci://ghcr.io/kuadrant/charts/mcp-gateway \
  --version ${MCP_GATEWAY_VERSION} \
  --namespace mcp-system \
  --create-namespace \
  -f values.yaml
```

Before installing, edit `values.yaml`:
- `gateway.publicHost` — set to a real hostname; the chart's own default
  (`mcp.127-0-0-1.sslip.io`) only resolves to localhost.
- `mcpGatewayExtension.gatewayRef.name` / `.namespace` — must match a real
  `Gateway` resource in your cluster.

## Verify

```bash
kubectl get pods -n mcp-system -l "app.kubernetes.io/instance=mcp-gateway"
kubectl get mcpgatewayextension -n mcp-system
kubectl get envoyfilter -n gateway-system -l app.kubernetes.io/managed-by=mcp-gateway-controller
```

## Registering a backend MCP server

Each backend MCP server needs an `HTTPRoute` (pointing at its Kubernetes
Service) plus an `MCPServerRegistration` referencing that route. See
`examples/echo-tools-registration.yaml` for a worked example wiring this
platform's `services/sample-mcp-servers/echo-tools` in — note that example
assumes `echo-tools` is already deployed as a Kubernetes Service, which this
repo does not yet provide manifests for (see `infrastructure/kubernetes/README.md`).

```bash
kubectl apply -f examples/echo-tools-registration.yaml -n mcp-system
```

Once registered, tools from that server are available through the gateway's
unified `/mcp` endpoint, prefixed per the registration's `spec.prefix`.

## Uninstall

```bash
helm uninstall mcp-gateway -n mcp-system
```

This does not remove the CRDs (Helm's default behavior) — if you want them
gone too:

```bash
kubectl delete crd mcpgatewayextensions.mcp.kuadrant.io \
  mcpserverregistrations.mcp.kuadrant.io \
  mcpvirtualservers.mcp.kuadrant.io
```

Only do this if no other release in the cluster depends on them.
