export interface Config {
  langfuse?: {
    /**
     * Browser-reachable URL for the Langfuse dashboard.
     * @visibility frontend
     */
    uiUrl?: string;
  };
}
