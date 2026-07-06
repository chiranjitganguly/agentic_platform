export type ProviderInfo = {
  name: string;
  models: string[];
  priority?: number;
  [key: string]: unknown;
};

export type ReadinessResponse = {
  status: string;
  message: string;
  providers?: Record<string, ProviderInfo>;
};

export type ConfigResponse = {
  providers?: Record<string, ProviderInfo>;
  total_providers?: number;
  status?: string;
};
