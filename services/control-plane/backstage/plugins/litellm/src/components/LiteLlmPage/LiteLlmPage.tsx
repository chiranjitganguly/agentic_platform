import {
  Content,
  ContentHeader,
  Header,
  InfoCard,
  Page,
  Progress,
  ResponseErrorPanel,
  StatusOK,
  StatusWarning,
  Table,
  TableColumn,
} from '@backstage/core-components';
import { configApiRef, useApi } from '@backstage/core-plugin-api';
import { Typography, Button, Grid } from '@material-ui/core';
import OpenInNewIcon from '@material-ui/icons/OpenInNew';
import useAsync from 'react-use/lib/useAsync';
import { liteLlmApiRef } from '../../api';
import { ProviderInfo } from '../../api/types';

const providerColumns: TableColumn<ProviderInfo>[] = [
  { title: 'Provider', field: 'name' },
  {
    title: 'Models',
    field: 'models',
    render: row => (row.models ?? []).join(', '),
  },
];

const ProvidersStatus = () => {
  const api = useApi(liteLlmApiRef);
  const { value, loading, error } = useAsync(async () => {
    const [readiness, config] = await Promise.all([
      api.getReadiness(),
      api.getConfig(),
    ]);
    return { readiness, config };
  }, [api]);

  if (loading) return <Progress />;
  if (error) return <ResponseErrorPanel error={error} />;

  const providers = Object.entries(value?.config.providers ?? {}).map(
    ([name, info]) => ({ ...info, name }),
  );
  const isHealthy = value?.readiness.status === 'healthy' || value?.readiness.status === 'ok';

  return (
    <>
      <InfoCard title="Service Status">
        <Typography paragraph>
          {isHealthy ? <StatusOK>Healthy</StatusOK> : <StatusWarning>{value?.readiness.status}</StatusWarning>}
          {' — '}
          {value?.readiness.message}
        </Typography>
      </InfoCard>
      <Table
        title={`Configured Providers (${providers.length})`}
        options={{ search: false, paging: false }}
        columns={providerColumns}
        data={providers}
      />
    </>
  );
};

// LiteLLM also exposes its own admin UI/docs, so this plugin keeps the
// deep-dive experience there and only surfaces a lightweight status
// summary directly inside Backstage.
export const LiteLlmPage = () => {
  const configApi = useApi(configApiRef);
  const liteLlmUiUrl =
    configApi.getOptionalString('litellm.uiUrl') ?? 'http://localhost:8001';

  return (
    <Page themeId="tool">
      <Header title="LiteLLM" subtitle="Provider-agnostic LLM gateway" />
      <Content>
        <ContentHeader title="LLM Provider Status">
          <Button
            variant="contained"
            color="primary"
            endIcon={<OpenInNewIcon />}
            href={liteLlmUiUrl}
            target="_blank"
            rel="noreferrer"
          >
            Open LiteLLM Docs/UI
          </Button>
        </ContentHeader>
        <Grid container spacing={2} direction="column">
          <Grid item xs={12} md={8}>
            <ProvidersStatus />
          </Grid>
        </Grid>
      </Content>
    </Page>
  );
};
