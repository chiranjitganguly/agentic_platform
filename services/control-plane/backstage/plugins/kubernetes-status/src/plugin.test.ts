import { kubernetesStatusPlugin } from './plugin';

describe('kubernetes-status', () => {
  it('should export plugin', () => {
    expect(kubernetesStatusPlugin).toBeDefined();
  });
});
