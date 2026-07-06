import { createDevApp } from '@backstage/dev-utils';
import { mcpRegistryPlugin, McpRegistryPage } from '../src/plugin';

createDevApp()
  .registerPlugin(mcpRegistryPlugin)
  .addPage({
    element: <McpRegistryPage />,
    title: 'Root Page',
    path: '/mcp-registry',
  })
  .render();
