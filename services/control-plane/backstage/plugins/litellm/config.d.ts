export interface Config {
  litellm?: {
    /**
     * Browser-reachable URL for LiteLLM's docs/admin UI.
     * @visibility frontend
     */
    uiUrl?: string;
  };
}
