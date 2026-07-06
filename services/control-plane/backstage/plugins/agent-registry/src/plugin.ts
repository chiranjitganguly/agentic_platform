import {
  createApiFactory,
  createPlugin,
  createRoutableExtension,
  discoveryApiRef,
  fetchApiRef,
} from '@backstage/core-plugin-api';

import { rootRouteRef } from './routes';
import { agentRegistryApiRef, AgentRegistryApiClient } from './api';

export const agentRegistryPlugin = createPlugin({
  id: 'agent-registry',
  apis: [
    createApiFactory({
      api: agentRegistryApiRef,
      deps: { discoveryApi: discoveryApiRef, fetchApi: fetchApiRef },
      factory: ({ discoveryApi, fetchApi }) =>
        new AgentRegistryApiClient({ discoveryApi, fetchApi }),
    }),
  ],
  routes: {
    root: rootRouteRef,
  },
});

export const AgentRegistryPage = agentRegistryPlugin.provide(
  createRoutableExtension({
    name: 'AgentRegistryPage',
    component: () =>
      import('./components/AgentRegistryPage').then(m => m.AgentRegistryPage),
    mountPoint: rootRouteRef,
  }),
);
