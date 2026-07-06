import {
  createApiFactory,
  createPlugin,
  createRoutableExtension,
  discoveryApiRef,
  fetchApiRef,
} from '@backstage/core-plugin-api';

import { rootRouteRef } from './routes';
import { mcpRegistryApiRef, McpRegistryApiClient } from './api';

export const mcpRegistryPlugin = createPlugin({
  id: 'mcp-registry',
  apis: [
    createApiFactory({
      api: mcpRegistryApiRef,
      deps: { discoveryApi: discoveryApiRef, fetchApi: fetchApiRef },
      factory: ({ discoveryApi, fetchApi }) =>
        new McpRegistryApiClient({ discoveryApi, fetchApi }),
    }),
  ],
  routes: {
    root: rootRouteRef,
  },
});

export const McpRegistryPage = mcpRegistryPlugin.provide(
  createRoutableExtension({
    name: 'McpRegistryPage',
    component: () =>
      import('./components/McpRegistryPage').then(m => m.McpRegistryPage),
    mountPoint: rootRouteRef,
  }),
);
