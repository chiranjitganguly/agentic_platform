import {
  createPlugin,
  createRoutableExtension,
} from '@backstage/core-plugin-api';

import { rootRouteRef } from './routes';

export const kubernetesStatusPlugin = createPlugin({
  id: 'kubernetes-status',
  routes: {
    root: rootRouteRef,
  },
});

export const KubernetesStatusPage = kubernetesStatusPlugin.provide(
  createRoutableExtension({
    name: 'KubernetesStatusPage',
    component: () =>
      import('./components/KubernetesStatusPage').then(
        m => m.KubernetesStatusPage,
      ),
    mountPoint: rootRouteRef,
  }),
);
