import { mcpRegistryPlugin } from './plugin';

describe('mcp-registry', () => {
  it('should export plugin', () => {
    expect(mcpRegistryPlugin).toBeDefined();
  });
});
