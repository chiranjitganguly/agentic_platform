import { langfusePlugin } from './plugin';

describe('langfuse', () => {
  it('should export plugin', () => {
    expect(langfusePlugin).toBeDefined();
  });
});
