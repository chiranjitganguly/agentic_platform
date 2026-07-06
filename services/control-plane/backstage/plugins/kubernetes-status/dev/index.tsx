import { createDevApp } from '@backstage/dev-utils';
import { kubernetesStatusPlugin, KubernetesStatusPage } from '../src/plugin';

createDevApp()
  .registerPlugin(kubernetesStatusPlugin)
  .addPage({
    element: <KubernetesStatusPage />,
    title: 'Root Page',
    path: '/kubernetes-status',
  })
  .render();
