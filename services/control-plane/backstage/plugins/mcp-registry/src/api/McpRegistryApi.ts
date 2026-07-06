import { createApiRef, DiscoveryApi, FetchApi } from '@backstage/core-plugin-api';
import { McpServer, SearchServersResponse, SearchToolsResponse, ToolMetadata } from './types';

export const mcpRegistryApiRef = createApiRef<McpRegistryApi>({
  id: 'plugin.mcp-registry.service',
});

export interface McpRegistryApi {
  listServers(): Promise<McpServer[]>;
  listTools(): Promise<ToolMetadata[]>;
}

export class McpRegistryApiClient implements McpRegistryApi {
  private readonly discoveryApi: DiscoveryApi;
  private readonly fetchApi: FetchApi;

  constructor(options: { discoveryApi: DiscoveryApi; fetchApi: FetchApi }) {
    this.discoveryApi = options.discoveryApi;
    this.fetchApi = options.fetchApi;
  }

  private async getBaseUrl(): Promise<string> {
    const proxyUrl = await this.discoveryApi.getBaseUrl('proxy');
    return `${proxyUrl}/mcp-registry`;
  }

  async listServers(): Promise<McpServer[]> {
    const baseUrl = await this.getBaseUrl();
    const response = await this.fetchApi.fetch(
      `${baseUrl}/api/v1/search/servers?limit=100&offset=0`,
    );
    if (!response.ok) {
      throw new Error(`Failed to list servers: ${response.status} ${response.statusText}`);
    }
    const data: SearchServersResponse = await response.json();
    return data.servers;
  }

  async listTools(): Promise<ToolMetadata[]> {
    const baseUrl = await this.getBaseUrl();
    const response = await this.fetchApi.fetch(
      `${baseUrl}/api/v1/search/tools?limit=100&offset=0`,
    );
    if (!response.ok) {
      throw new Error(`Failed to list tools: ${response.status} ${response.statusText}`);
    }
    const data: SearchToolsResponse = await response.json();
    return data.tools;
  }
}
