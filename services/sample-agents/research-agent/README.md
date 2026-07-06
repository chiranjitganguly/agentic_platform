# Research Agent

Sample agent demonstrating LangGraph-based agentic reasoning for research tasks.

## Overview

This agent showcases how to build autonomous reasoning agents using LangGraph. It performs:
- Multi-step research on topics
- Web search integration (via MCP Gateway)
- Finding synthesis and analysis
- Iterative reasoning with conditional logic

## Key Concepts

### LangGraph Architecture

The agent uses a **cyclic state graph** for reasoning:

```
research_node (gather findings)
       ↓
analyze_node (synthesize findings)
       ↓
decide_node (should continue?)
       ↓
   ├─→ continue → research_node
   └─→ end → EXIT
```

### State Management

The agent maintains a `ResearchState` TypedDict:

```python
class ResearchState(TypedDict):
    query: str                      # Research topic
    research_findings: list[str]    # Accumulated findings
    analysis: str                   # Synthesized analysis
    messages: list[dict]            # Conversation history
    iteration: int                  # Current iteration count
```

## Running Locally

### Prerequisites

```bash
python --version  # 3.11+
uv --version
```

### Setup

```bash
# Install dependencies
uv sync

# Copy environment template
cp .env.example .env
```

### Start Service

```bash
# Development with reload
python -m uvicorn src.main:app --reload

# Or with Docker
docker build -t research-agent:latest .
docker run -p 8000:8000 research-agent:latest
```

## API Endpoints

### Health Checks

```bash
# Liveness
curl http://localhost:8000/health/live

# Readiness
curl http://localhost:8000/health/ready
```

### Agent Card

```bash
curl http://localhost:8000/card
```

### Invoke Agent

```bash
curl -X POST http://localhost:8000/invoke \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What are the latest trends in AI?",
    "max_iterations": 5
  }'
```

### Metrics

```bash
curl http://localhost:8000/metrics
```

### A2A (Agent2Agent) Protocol Endpoints

In addition to the endpoints above, this agent is discoverable and
callable via the standard [A2A protocol](../../../sdk/platform-sdk/README.md#a2a-agent2agent-protocol-support),
letting other agents (on this platform or elsewhere) call it without
knowing about `/invoke`'s specific request shape.

```bash
# Discovery (always public, no auth required)
curl http://localhost:8000/.well-known/agent.json

# Invocation requires a bearer token signed with the same SECRET_KEY
# this agent was started with (see src/a2a_executor.py for the executor
# that bridges A2A tasks to ResearchGraph.invoke())
curl -X POST http://localhost:8000/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <jwt>" \
  -d '{
    "jsonrpc": "2.0",
    "id": "1",
    "method": "message/stream",
    "params": {
      "message": {"role": "user", "parts": [{"kind": "text", "text": "research query here"}], "messageId": "m1"}
    }
  }'
```

See `demo_a2a_two_agents.py` in this directory for a full working
example of this agent's A2A output being handed to the Google ADK
Agent for summarization.

## Code Structure

### Main Components

**graph.py** - LangGraph State Machine

```python
# Defines the research workflow
class ResearchGraph:
    def _build_graph(self) -> StateGraph:
        # Nodes: research, analyze, decide
        # Edges: conditional routing
        # End condition: max iterations or quality satisfied
```

**tools.py** - Agent Tools

```python
class ResearchTools:
    async def web_search(query: str) -> list[dict]
    async def synthesize(findings: list[str]) -> str
    async def evaluate_quality(findings, analysis) -> float
```

**models.py** - Type Definitions

```python
class ResearchState(TypedDict)    # Graph state
class AgentCard(BaseModel)         # Discovery metadata
class InvokeRequest(BaseModel)     # API request
class InvokeResponse(BaseModel)    # API response
```

### Data Flow

```
POST /invoke
    ↓
invoke() endpoint
    ↓
ResearchGraph.invoke()
    ↓
graph.ainvoke(initial_state)
    ↓
Execute nodes in sequence:
  - research_node: gather_findings()
  - analyze_node: synthesize()
  - decide_node: evaluate()
    ↓
return InvokeResponse
```

## LangGraph Patterns

### 1. State Definition

```python
class ResearchState(TypedDict):
    """Defines all state that flows through the graph."""
    query: str
    research_findings: list[str]
    analysis: str
    messages: list[dict[str, str]]
    iteration: int
```

### 2. Node Implementation

```python
async def _research_node(self, state: ResearchState) -> ResearchState:
    """Node receives state, processes, returns updated state."""
    findings = await research_tools.web_search(state["query"])
    state["research_findings"].extend(findings)
    return state
```

### 3. Conditional Edges

```python
workflow.add_conditional_edges(
    "decide",
    self._should_continue,  # Function returns "continue" or "end"
    {
        "continue": "research",
        "end": END,
    },
)
```

### 4. Graph Compilation

```python
graph = workflow.compile()  # Creates executable graph
# Later: result = graph.invoke(initial_state)
```

## Integration Points

### LiteLLM for LLM Calls

```python
# In analyze_node:
response = await litellm_client.acompletion(
    model=self.settings.litellm_model,
    messages=state["messages"],
)
```

### MCP Gateway for Tools

```python
# In web_search:
response = await httpx_client.post(
    f"{self.mcp_gateway_url}/tools/web-search/invoke",
    json={"query": query}
)
```

### OpenTelemetry Tracing

```python
with tracer.start_as_current_span("research_node") as span:
    span.set_attribute("query", state["query"])
    # Node execution
```

## Development

### Testing the Graph

```bash
# Unit test individual nodes
pytest tests/test_graph.py

# Integration test with full graph
pytest tests/test_integration.py -v

# With coverage
pytest --cov=src
```

### Type Checking

```bash
mypy src/
```

### Code Quality

```bash
ruff check src/ --fix
ruff format src/
```

## Production Deployment

### Docker

```bash
docker build -t agent-platform/research-agent:latest .
docker push ghcr.io/your-org/research-agent:latest
```

### Kubernetes

```bash
helm install research-agent \
  ../../../infrastructure/helm/agents/research-agent/ \
  --namespace production
```

### Scaling Considerations

- **Stateless**: No agent state stored in service
- **Async**: Supports concurrent requests
- **Observability**: Traces and metrics for monitoring
- **Reproducibility**: Same query produces deterministic results

## Monitoring

### Key Metrics

```
agent_invocations_total{agent_id="research-agent", status="success|error"}
agent_invocation_duration_seconds{agent_id="research-agent"}
```

### Traces

Access in Jaeger:
- Operation: `research_invoke`
- Child spans: `research_node`, `analyze_node`, `decide_node`
- Attributes: `query`, `iteration`, `finding_count`

## Troubleshooting

### Agent Doesn't Progress

Check iteration counter and `_should_continue` logic.

### Empty Findings

Verify web search tool is accessible at MCP Gateway URL.

### Slow Responses

Check:
- LiteLLM proxy latency
- Tool execution time
- Network connectivity

## Advanced Extensions

### Custom Reasoning Loops

```python
class AdvancedResearchGraph(ResearchGraph):
    async def _research_node(self, state):
        # Custom search strategy
        # Multi-source retrieval
        # Relevance filtering
```

### Tool Chaining

```python
# In node:
findings = await tool1(query)
enhanced = await tool2(findings)
analysis = await tool3(enhanced)
```

### Memory Management

```python
# Add vector store for semantic search
# Cache findings to avoid redundant searches
# Implement session persistence
```

## References

- [LangGraph Documentation](https://python.langchain.com/docs/langgraph)
- [LangChain Integration](https://python.langchain.com/)
- [Agent Platform Architecture](../../../CLAUDE.md)
- [Observability Guide](../../../docs/ARCHITECTURE.md)
