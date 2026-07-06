import { createApiRef, DiscoveryApi, FetchApi } from '@backstage/core-plugin-api';
import { Agent, SearchAgentsResponse } from './types';

export const agentRegistryApiRef = createApiRef<AgentRegistryApi>({
  id: 'plugin.agent-registry.service',
});

export interface AgentRegistryApi {
  listAgents(): Promise<Agent[]>;
  getAgent(agentId: string): Promise<Agent>;
}

export class AgentRegistryApiClient implements AgentRegistryApi {
  private readonly discoveryApi: DiscoveryApi;
  private readonly fetchApi: FetchApi;

  constructor(options: { discoveryApi: DiscoveryApi; fetchApi: FetchApi }) {
    this.discoveryApi = options.discoveryApi;
    this.fetchApi = options.fetchApi;
  }

  private async getBaseUrl(): Promise<string> {
    const proxyUrl = await this.discoveryApi.getBaseUrl('proxy');
    return `${proxyUrl}/agent-registry`;
  }

  // Agent Registry has no bare "list all" GET endpoint; POST /api/v1/search
  // with an empty body returns everything, paginated. See platform docs.
  async listAgents(): Promise<Agent[]> {
    const baseUrl = await this.getBaseUrl();
    const response = await this.fetchApi.fetch(
      `${baseUrl}/api/v1/search`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ limit: 100, offset: 0 }),
      },
    );
    if (!response.ok) {
      throw new Error(`Failed to list agents: ${response.status} ${response.statusText}`);
    }
    const data: SearchAgentsResponse = await response.json();
    return data.agents;
  }

  async getAgent(agentId: string): Promise<Agent> {
    const baseUrl = await this.getBaseUrl();
    const response = await this.fetchApi.fetch(
      `${baseUrl}/api/v1/discover/${encodeURIComponent(agentId)}`,
    );
    if (!response.ok) {
      throw new Error(`Failed to get agent ${agentId}: ${response.status} ${response.statusText}`);
    }
    return response.json();
  }
}
