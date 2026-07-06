import { createDevApp } from '@backstage/dev-utils';
import { agentRegistryPlugin, AgentRegistryPage } from '../src/plugin';

createDevApp()
  .registerPlugin(agentRegistryPlugin)
  .addPage({
    element: <AgentRegistryPage />,
    title: 'Root Page',
    path: '/agent-registry',
  })
  .render();
