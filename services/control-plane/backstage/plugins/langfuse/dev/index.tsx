import { createDevApp } from '@backstage/dev-utils';
import { langfusePlugin, LangfusePage } from '../src/plugin';

createDevApp()
  .registerPlugin(langfusePlugin)
  .addPage({
    element: <LangfusePage />,
    title: 'Root Page',
    path: '/langfuse',
  })
  .render();
