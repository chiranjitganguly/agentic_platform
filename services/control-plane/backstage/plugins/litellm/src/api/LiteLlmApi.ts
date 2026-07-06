import { createApiRef, DiscoveryApi, FetchApi } from '@backstage/core-plugin-api';
import { ConfigResponse, ReadinessResponse } from './types';

export const liteLlmApiRef = createApiRef<LiteLlmApi>({
  id: 'plugin.litellm.service',
});

export interface LiteLlmApi {
  getReadiness(): Promise<ReadinessResponse>;
  getConfig(): Promise<ConfigResponse>;
}

export class LiteLlmApiClient implements LiteLlmApi {
  private readonly discoveryApi: DiscoveryApi;
  private readonly fetchApi: FetchApi;

  constructor(options: { discoveryApi: DiscoveryApi; fetchApi: FetchApi }) {
    this.discoveryApi = options.discoveryApi;
    this.fetchApi = options.fetchApi;
  }

  private async getBaseUrl(): Promise<string> {
    const proxyUrl = await this.discoveryApi.getBaseUrl('proxy');
    return `${proxyUrl}/litellm-service`;
  }

  async getReadiness(): Promise<ReadinessResponse> {
    const baseUrl = await this.getBaseUrl();
    const response = await this.fetchApi.fetch(`${baseUrl}/health/ready`);
    if (!response.ok) {
      throw new Error(`Failed to fetch readiness: ${response.status} ${response.statusText}`);
    }
    return response.json();
  }

  async getConfig(): Promise<ConfigResponse> {
    const baseUrl = await this.getBaseUrl();
    const response = await this.fetchApi.fetch(`${baseUrl}/config`);
    if (!response.ok) {
      throw new Error(`Failed to fetch config: ${response.status} ${response.statusText}`);
    }
    return response.json();
  }
}
