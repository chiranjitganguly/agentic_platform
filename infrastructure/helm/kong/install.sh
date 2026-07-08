#!/usr/bin/env bash
# Install Kong OSS (DB-less/declarative mode) into an existing Kubernetes
# cluster, as the platform's production API Gateway.
#
# This is a separate, additional gateway option alongside the existing
# custom api-gateway service (services/control-plane/api-gateway) -- it does
# not replace it. For local development, docker-compose.yml runs the same
# Kong OSS image in the same DB-less mode; see infrastructure/docker/kong.yml
# for the equivalent declarative config with Compose hostnames instead of
# in-cluster Service DNS names.

set -euo pipefail

KONG_CHART_VERSION="${KONG_CHART_VERSION:-3.4.1}"
NAMESPACE="${KONG_NAMESPACE:-agent-platform}"
VALUES_FILE="$(dirname "$0")/values.yaml"

echo "Adding/updating the Kong Helm repo..."
helm repo add kong https://charts.konghq.com
helm repo update kong

echo ""
echo "Installing Kong OSS ${KONG_CHART_VERSION} into namespace ${NAMESPACE}..."
helm upgrade -i kong kong/kong \
  --version "${KONG_CHART_VERSION}" \
  --namespace "${NAMESPACE}" \
  --create-namespace \
  -f "${VALUES_FILE}"

echo ""
echo "Verifying rollout..."
kubectl get pods -n "${NAMESPACE}" -l "app.kubernetes.io/instance=kong"
kubectl get svc -n "${NAMESPACE}" -l "app.kubernetes.io/instance=kong"

echo ""
echo "Done. The proxy is exposed via the kong-kong-proxy LoadBalancer"
echo "Service; the Admin API (TLS, port 8444) is ClusterIP-only by design"
echo "-- reach it via kubectl port-forward, not a public LoadBalancer."
