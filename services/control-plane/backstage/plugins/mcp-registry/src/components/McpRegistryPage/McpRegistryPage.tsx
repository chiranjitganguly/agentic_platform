import { useState } from 'react';
import { Tabs, Tab } from '@material-ui/core';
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
import { mcpRegistryApiRef } from '../../api';
import { McpServer, ToolMetadata } from '../../api/types';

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

const serverColumns: TableColumn<McpServer>[] = [
  { title: 'Name', field: 'name' },
  { title: 'Endpoint', field: 'endpoint_url' },
  { title: 'Transport', field: 'transport' },
  { title: 'Tools', field: 'tool_count' },
  {
    title: 'Health',
    field: 'health.status',
    render: row => <HealthStatus status={row.health?.status} />,
  },
  {
    title: 'Tags',
    field: 'tags',
    render: row => (row.tags ?? []).join(', '),
  },
];

const toolColumns: TableColumn<ToolMetadata>[] = [
  { title: 'Tool', field: 'name' },
  { title: 'Server', field: 'server_name' },
  { title: 'Description', field: 'description' },
];

const ServersTable = () => {
  const api = useApi(mcpRegistryApiRef);
  const { value: servers, loading, error } = useAsync(
    async () => api.listServers(),
    [api],
  );

  if (loading) return <Progress />;
  if (error) return <ResponseErrorPanel error={error} />;
  return (
    <Table
      title="Registered MCP Servers"
      options={{ search: true, paging: true, pageSize: 20 }}
      columns={serverColumns}
      data={servers ?? []}
    />
  );
};

const ToolsTable = () => {
  const api = useApi(mcpRegistryApiRef);
  const { value: tools, loading, error } = useAsync(
    async () => api.listTools(),
    [api],
  );

  if (loading) return <Progress />;
  if (error) return <ResponseErrorPanel error={error} />;
  return (
    <Table
      title="Tools Across All Servers"
      options={{ search: true, paging: true, pageSize: 20 }}
      columns={toolColumns}
      data={tools ?? []}
    />
  );
};

export const McpRegistryPage = () => {
  const [tab, setTab] = useState(0);

  return (
    <Page themeId="tool">
      <Header title="MCP Registry" subtitle="Discover MCP servers and their tools">
        <HeaderLabel label="Owner" value="Agent Platform" />
      </Header>
      <Content>
        <ContentHeader title="MCP Servers &amp; Tools" />
        <Tabs value={tab} onChange={(_, value) => setTab(value)} indicatorColor="primary">
          <Tab label="Servers" />
          <Tab label="Tools" />
        </Tabs>
        {tab === 0 ? <ServersTable /> : <ToolsTable />}
      </Content>
    </Page>
  );
};
