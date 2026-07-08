#!/usr/bin/env bash
# Install Kuadrant MCP Gateway into an existing Kubernetes cluster.
#
# Prerequisites (not handled by this script):
#   - A Kubernetes cluster with Gateway API CRDs installed
#   - Istio installed and configured as the Gateway API provider
#   - A Gateway resource already existing (or set gateway.create=true in
#     values.yaml and let this chart create one -- see values.yaml comments)
#
# This chart ships its own CRDs (mcp.kuadrant.io/*) under crds/ and Helm 3
# installs them automatically on first `helm install`. Helm does NOT
# upgrade CRDs on subsequent `helm upgrade` calls -- if a newer chart
# version changes the CRDs, apply them manually:
#   kubectl apply -k "https://github.com/kuadrant/mcp-gateway/config/crd?ref=v${MCP_GATEWAY_VERSION}"
#
# This is the PRODUCTION MCP Gateway path. For local development, use
# Docker Compose and services/control-plane/mcp-gateway instead -- this
# script has no relationship to that service.

set -euo pipefail

MCP_GATEWAY_VERSION="${MCP_GATEWAY_VERSION:-0.7.1}"
NAMESPACE="${MCP_GATEWAY_NAMESPACE:-mcp-system}"
VALUES_FILE="$(dirname "$0")/values.yaml"

echo "Checking for an existing Gateway resource (informational only)..."
kubectl get gateway -A || true

echo ""
echo "Installing Kuadrant MCP Gateway ${MCP_GATEWAY_VERSION} into namespace ${NAMESPACE}..."
helm upgrade -i mcp-gateway "oci://ghcr.io/kuadrant/charts/mcp-gateway" \
  --version "${MCP_GATEWAY_VERSION}" \
  --namespace "${NAMESPACE}" \
  --create-namespace \
  -f "${VALUES_FILE}"

echo ""
echo "Verifying rollout..."
kubectl get pods -n "${NAMESPACE}" -l "app.kubernetes.io/instance=mcp-gateway"
kubectl get mcpgatewayextension -n "${NAMESPACE}"

echo ""
echo "Done. Register backend MCP servers by applying MCPServerRegistration"
echo "resources -- see examples/echo-tools-registration.yaml for a worked example."
