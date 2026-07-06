import { useApi } from '@backstage/core-plugin-api';
import {
  Content,
  ContentHeader,
  Header,
  HeaderLabel,
  Page,
  Progress,
  ResponseErrorPanel,
  StatusOK,
  StatusWarning,
  StatusError,
  Table,
  TableColumn,
} from '@backstage/core-components';
import useAsync from 'react-use/lib/useAsync';
import { agentRegistryApiRef } from '../../api';
import { Agent } from '../../api/types';

const HealthStatus = ({ status }: { status: string }) => {
  const normalized = status?.toLowerCase();
  if (normalized === 'healthy' || normalized === 'ok') {
    return <StatusOK>{status}</StatusOK>;
  }
  if (normalized === 'degraded' || normalized === 'warning') {
    return <StatusWarning>{status}</StatusWarning>;
  }
  return <StatusError>{status ?? 'unknown'}</StatusError>;
};

const columns: TableColumn<Agent>[] = [
  { title: 'Name', field: 'name' },
  {
    title: 'Owner',
    field: 'ownership.owner_name',
    render: row => row.ownership?.owner_name ?? row.ownership?.owner_id,
  },
  {
    title: 'Version',
    field: 'current_version.version',
    render: row => row.current_version?.version ?? '—',
  },
  {
    title: 'Health',
    field: 'health_status.status',
    render: row => <HealthStatus status={row.health_status?.status} />,
  },
  {
    title: 'Tags',
    field: 'tags',
    render: row => (row.tags ?? []).join(', '),
  },
  {
    title: 'Capabilities',
    field: 'capabilities',
    render: row => (row.capabilities ?? []).join(', '),
  },
];

export const AgentRegistryPage = () => {
  const api = useApi(agentRegistryApiRef);
  const { value: agents, loading, error } = useAsync(
    async () => api.listAgents(),
    [api],
  );

  let content;
  if (loading) {
    content = <Progress />;
  } else if (error) {
    content = <ResponseErrorPanel error={error} />;
  } else {
    content = (
      <Table
        title="Registered Agents"
        options={{ search: true, paging: true, pageSize: 20 }}
        columns={columns}
        data={agents ?? []}
      />
    );
  }

  return (
    <Page themeId="tool">
      <Header title="Agent Registry" subtitle="Discover and inspect registered agents">
        <HeaderLabel label="Owner" value="Agent Platform" />
      </Header>
      <Content>
        <ContentHeader title="Agents">
          {agents ? `${agents.length} agent(s)` : null}
        </ContentHeader>
        {content}
      </Content>
    </Page>
  );
};
