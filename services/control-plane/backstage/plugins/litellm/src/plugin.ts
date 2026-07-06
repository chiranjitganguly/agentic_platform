import {
  createApiFactory,
  createPlugin,
  createRoutableExtension,
  discoveryApiRef,
  fetchApiRef,
} from '@backstage/core-plugin-api';

import { rootRouteRef } from './routes';
import { liteLlmApiRef, LiteLlmApiClient } from './api';

export const litellmPlugin = createPlugin({
  id: 'litellm',
  apis: [
    createApiFactory({
      api: liteLlmApiRef,
      deps: { discoveryApi: discoveryApiRef, fetchApi: fetchApiRef },
      factory: ({ discoveryApi, fetchApi }) =>
        new LiteLlmApiClient({ discoveryApi, fetchApi }),
    }),
  ],
  routes: {
    root: rootRouteRef,
  },
});

export const LitellmPage = litellmPlugin.provide(
  createRoutableExtension({
    name: 'LitellmPage',
    component: () =>
      import('./components/LiteLlmPage').then(m => m.LiteLlmPage),
    mountPoint: rootRouteRef,
  }),
);
