# Kubernetes Manifests

**Status: not yet implemented.** This directory currently contains only this
README. None of the `base/`, `overlays/`, or `namespaces/` paths described
below exist yet — the structure and commands here describe the intended
design, not something you can run today. Local development uses Docker
Compose (`docker-compose.yml` at the repo root); production Kubernetes
deployment is not yet available except for the Kuadrant MCP Gateway chart at
`infrastructure/helm/mcp-gateway-kuadrant/`, which is real and installable.

This directory contains Kubernetes manifests for the Agent Platform.

## Structure (planned)

```
kubernetes/
├── base/                  # Base configurations (kustomize)
│   ├── agent-runtime/
│   ├── workflow-engine/
│   ├── agent-registry/
│   ├── mcp-registry/
│   └── mcp-gateway/
├── overlays/             # Environment-specific overlays (kustomize)
│   ├── development/
│   ├── staging/
│   └── production/
└── namespaces/           # Namespace definitions
    └── agent-platform.yaml
```

## Deployment

### Using kubectl
```bash
kubectl apply -f namespaces/
kubectl apply -k overlays/production/
```

### Using Helm
```bash
helm install agent-platform ../helm/ -f values-production.yaml
```

### Using ArgoCD
```bash
kubectl apply -f argocd/
```

## Environment Variables

All services read configuration from:
- ConfigMaps (public configuration)
- Secrets (sensitive data)
- Environment variables (precedence over ConfigMaps/Secrets)

## Health Checks

All services expose:
- `/health/live` - Liveness probe (is the service running?)
- `/health/ready` - Readiness probe (is the service ready to accept traffic?)

## Monitoring

Services emit:
- Prometheus metrics on `/metrics`
- OpenTelemetry traces to Jaeger
- Structured logs to stdout

## Scaling

Services use:
- HorizontalPodAutoscaler for automatic scaling
- PodDisruptionBudget for availability during disruptions
- Pod affinity for distribution across nodes
