import { agentRegistryPlugin } from './plugin';

describe('agent-registry', () => {
  it('should export plugin', () => {
    expect(agentRegistryPlugin).toBeDefined();
  });
});
