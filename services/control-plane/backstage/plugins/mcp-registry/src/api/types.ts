export type ServerVersion = {
  version: string;
  released_at: string;
  is_stable: boolean;
  changelog?: string;
};

export type ServerOwnership = {
  owner_id: string;
  owner_name: string;
  owner_email?: string;
  team?: string;
};

export type ServerHealth = {
  status: string;
  checked_at?: string;
  message?: string;
};

export type McpServer = {
  id: string;
  name: string;
  description?: string;
  endpoint_url: string;
  transport: string;
  auth_type: string;
  current_version: ServerVersion;
  ownership: ServerOwnership;
  health: ServerHealth;
  tags: string[];
  extra_metadata: Record<string, unknown>;
  tool_count: number;
  created_at: string;
  updated_at: string;
};

export type SearchServersResponse = {
  total: number;
  limit: number;
  offset: number;
  servers: McpServer[];
};

export type ToolMetadata = {
  tool_id: string;
  server_id: string;
  server_name: string;
  server_version: string;
  name: string;
  description?: string;
  input_schema: Record<string, unknown>;
};

export type SearchToolsResponse = {
  total: number;
  limit: number;
  offset: number;
  tools: ToolMetadata[];
};
