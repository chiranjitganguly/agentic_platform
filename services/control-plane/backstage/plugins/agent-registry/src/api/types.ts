export type AgentVersion = {
  version: string;
  released_at: string;
  is_stable: boolean;
  changelog?: string;
};

export type AgentOwnership = {
  owner_id: string;
  owner_name: string;
  owner_email?: string;
  team?: string;
};

export type AgentHealthStatus = {
  status: string;
  last_checked_at?: string;
  uptime_percentage?: number;
  message?: string;
};

export type Agent = {
  id: string;
  name: string;
  description?: string;
  current_version: AgentVersion;
  ownership: AgentOwnership;
  health_status: AgentHealthStatus;
  capabilities: string[];
  tags: string[];
  extra_metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
};

export type SearchAgentsResponse = {
  total: number;
  limit: number;
  offset: number;
  agents: Agent[];
};
