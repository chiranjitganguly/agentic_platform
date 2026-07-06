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

// Langfuse already ships a full LLM-observability dashboard, so this
// plugin intentionally stays a thin link-out card rather than
// reimplementing trace visualization inside Backstage.
export const LangfusePage = () => {
  const configApi = useApi(configApiRef);
  const langfuseUiUrl =
    configApi.getOptionalString('langfuse.uiUrl') ?? 'http://localhost:3002';

  return (
    <Page themeId="tool">
      <Header title="Langfuse" subtitle="LLM observability and tracing" />
      <Content>
        <ContentHeader title="LLM Traces" />
        <Grid container spacing={2} direction="column">
          <Grid item xs={12} md={8}>
            <InfoCard title="Langfuse Dashboard">
              <Typography paragraph>
                Langfuse provides a complete dashboard for browsing LLM
                traces, costs, and evaluation scores. Rather than duplicate
                that inside Backstage, this page links directly to it.
              </Typography>
              <Typography paragraph>
                Wired into <code>litellm-service</code> via LiteLLM's{' '}
                <code>success_callback</code>/<code>failure_callback</code>{' '}
                hooks; only active when <code>LANGFUSE_ENABLED=true</code>.
                Only up under the <code>observability</code> and{' '}
                <code>gateways</code> Docker Compose profiles (not{' '}
                <code>platform</code>).
              </Typography>
              <Button
                variant="contained"
                color="primary"
                endIcon={<OpenInNewIcon />}
                href={langfuseUiUrl}
                target="_blank"
                rel="noreferrer"
              >
                Open Langfuse
              </Button>
            </InfoCard>
          </Grid>
        </Grid>
      </Content>
    </Page>
  );
};
