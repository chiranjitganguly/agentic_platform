import {
  createPlugin,
  createRoutableExtension,
} from '@backstage/core-plugin-api';

import { rootRouteRef } from './routes';

export const langfusePlugin = createPlugin({
  id: 'langfuse',
  routes: {
    root: rootRouteRef,
  },
});

export const LangfusePage = langfusePlugin.provide(
  createRoutableExtension({
    name: 'LangfusePage',
    component: () =>
      import('./components/LangfusePage').then(m => m.LangfusePage),
    mountPoint: rootRouteRef,
  }),
);
