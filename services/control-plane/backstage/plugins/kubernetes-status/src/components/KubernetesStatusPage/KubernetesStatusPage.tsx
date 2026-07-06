import {
  Content,
  ContentHeader,
  Header,
  InfoCard,
  Page,
  StatusWarning,
  StatusPending,
} from '@backstage/core-components';
import { Typography, Grid } from '@material-ui/core';

// There is no live Kubernetes cluster wired into this repo yet
// (infrastructure/kubernetes is "not yet implemented"; infrastructure/helm
// is partially implemented). This page is intentionally static/
// informational rather than pointed at @backstage/plugin-kubernetes and a
// live cluster, to avoid implying a live integration that doesn't exist.
// Named "kubernetes-status" (not "kubernetes") to keep that distinction
// visible in the sidebar and package name.
export const KubernetesStatusPage = () => (
  <Page themeId="tool">
    <Header title="Kubernetes" subtitle="Deployment status (no live cluster yet)" />
    <Content>
      <ContentHeader title="Deployment Readiness" />
      <Grid container spacing={2} direction="column">
        <Grid item xs={12} md={8}>
          <InfoCard title="infrastructure/kubernetes/">
            <Typography paragraph>
              <StatusPending>Not yet implemented</StatusPending>
            </Typography>
            <Typography paragraph>
              Only a README describing the intended layout (
              <code>base/</code>, <code>overlays/</code>, <code>namespaces/</code>) exists
              today; no manifests are checked in yet.
            </Typography>
          </InfoCard>
        </Grid>
        <Grid item xs={12} md={8}>
          <InfoCard title="infrastructure/helm/">
            <Typography paragraph>
              <StatusWarning>Partially implemented</StatusWarning>
            </Typography>
            <Typography paragraph>
              The root chart declares Bitnami subchart dependencies
              (Postgres/Redis/MinIO) only &mdash; there are no per-service
              templates yet, so <code>helm install</code> at the root only
              deploys shared infrastructure, not this platform's own
              services.
            </Typography>
            <Typography paragraph>
              The one complete, installable chart is{' '}
              <code>infrastructure/helm/mcp-gateway-kuadrant/</code>, which
              wraps the upstream Kuadrant MCP Gateway. It requires a real
              Kubernetes cluster with Gateway API and Istio already
              installed &mdash; it is not runnable via Docker Compose.
            </Typography>
          </InfoCard>
        </Grid>
        <Grid item xs={12} md={8}>
          <InfoCard title="Pointing this page at a real cluster later">
            <Typography paragraph>
              Once a cluster (kind, an EKS/GKE cluster, etc.) is available,
              swap this plugin for <code>@backstage/plugin-kubernetes</code>{' '}
              (already a dependency of the app package) and configure the{' '}
              <code>kubernetes:</code> block in <code>app-config.yaml</code>{' '}
              with real cluster credentials. See{' '}
              <a
                href="https://backstage.io/docs/features/kubernetes/configuration"
                target="_blank"
                rel="noreferrer"
              >
                the Backstage Kubernetes plugin docs
              </a>{' '}
              for the configuration shape.
            </Typography>
          </InfoCard>
        </Grid>
      </Grid>
    </Content>
  </Page>
);
