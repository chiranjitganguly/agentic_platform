import {
  Content,
  ContentHeader,
  Header,
  InfoCard,
  Page,
} from '@backstage/core-components';
import { configApiRef, useApi } from '@backstage/core-plugin-api';
import { Typography, Button, Grid } from '@material-ui/core';
import OpenInNewIcon from '@material-ui/icons/OpenInNew';

// Temporal already ships a full Web UI (temporal-ui container), so this
// plugin intentionally stays a thin link-out card rather than
// reimplementing workflow visualization inside Backstage.
export const TemporalPage = () => {
  const configApi = useApi(configApiRef);
  const temporalUiUrl =
    configApi.getOptionalString('temporal.uiUrl') ?? 'http://localhost:8080';

  return (
  <Page themeId="tool">
    <Header title="Temporal" subtitle="Workflow orchestration engine" />
    <Content>
      <ContentHeader title="Workflow Durability" />
      <Grid container spacing={2} direction="column">
        <Grid item xs={12} md={8}>
          <InfoCard title="Temporal Web UI">
            <Typography paragraph>
              Temporal already provides a complete Web UI for browsing
              namespaces, workflow executions, and task queues. Rather than
              duplicate that inside Backstage, this page links directly to
              it.
            </Typography>
            <Typography paragraph>
              Available under the <code>platform</code>, <code>observability</code>, and{' '}
              <code>gateways</code> Docker Compose profiles as the{' '}
              <code>temporal-ui</code> service.
            </Typography>
            <Button
              variant="contained"
              color="primary"
              endIcon={<OpenInNewIcon />}
              href={temporalUiUrl}
              target="_blank"
              rel="noreferrer"
            >
              Open Temporal UI
            </Button>
          </InfoCard>
        </Grid>
      </Grid>
    </Content>
  </Page>
  );
};
