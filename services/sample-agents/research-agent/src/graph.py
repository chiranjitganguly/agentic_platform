"""LangGraph implementation for Research Agent."""

from typing import Any

import structlog
from langgraph.graph import END, StateGraph
from opentelemetry import trace

from src.config import Settings
from src.models import ResearchState

logger = structlog.get_logger(__name__)
tracer = trace.get_tracer(__name__)


class ResearchGraph:
    """LangGraph-based research agent.

    This agent performs multi-step reasoning to research and analyze topics.
    It uses a cyclical graph pattern: Research → Analyze → Decide (Continue/End).
    """

    def __init__(self, settings: Settings):
        """Initialize the research graph.

        Args:
            settings: Configuration settings
        """
        self.settings = settings
        self.graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """Build the LangGraph state machine.

        Returns:
            Compiled StateGraph for agent reasoning
        """
        with tracer.start_as_current_span("build_graph"):
            workflow = StateGraph(ResearchState)

            # Add nodes for different reasoning steps
            workflow.add_node("research", self._research_node)
            workflow.add_node("analyze", self._analyze_node)
            workflow.add_node("decide", self._decide_node)

            # Set entry point
            workflow.set_entry_point("research")

            # Add edges for conditional logic
            workflow.add_edge("research", "analyze")
            workflow.add_edge("analyze", "decide")

            # Conditional edge: continue research or end
            workflow.add_conditional_edges(
                "decide",
                self._should_continue,
                {
                    "continue": "research",
                    "end": END,
                },
            )

            # Compile the graph
            graph = workflow.compile()
            logger.info("Research graph compiled successfully")
            return graph

    async def _research_node(self, state: ResearchState) -> ResearchState:
        """Research node: Search for information on the topic.

        Args:
            state: Current graph state

        Returns:
            Updated state with new findings
        """
        with tracer.start_as_current_span("research_node"):
            iteration = state.get("iteration", 0)
            logger.info("Researching", query=state["query"], iteration=iteration)

            # In production, call MCP Gateway for web search
            # findings = await research_tools.web_search(state["query"])

            # For demo, simulate findings
            findings = [
                f"Finding {iteration + 1}: Information about {state['query']}",
                f"Finding {iteration + 2}: Additional context about {state['query']}",
            ]

            state["research_findings"].extend(findings)
            state["iteration"] = iteration + 1

            return state

    async def _analyze_node(self, state: ResearchState) -> ResearchState:
        """Analyze node: Synthesize findings into coherent analysis.

        Args:
            state: Current graph state

        Returns:
            Updated state with analysis
        """
        with tracer.start_as_current_span("analyze_node"):
            logger.info("Analyzing findings", finding_count=len(state["research_findings"]))

            # In production, call LLM via LiteLLM to analyze findings
            # analysis = await call_litellm(
            #     model=self.settings.litellm_model,
            #     prompt=f"Analyze these findings: {state['research_findings']}"
            # )

            # For demo, synthesize findings
            analysis = (
                f"Analysis of '{state['query']}': "
                f"Based on {len(state['research_findings'])} findings, "
                f"here is the synthesized analysis."
            )

            state["analysis"] = analysis

            return state

    async def _decide_node(self, state: ResearchState) -> ResearchState:
        """Decide node: Determine if more research is needed.

        Args:
            state: Current graph state

        Returns:
            Updated state with decision
        """
        with tracer.start_as_current_span("decide_node"):
            logger.info("Deciding", iteration=state["iteration"])

            # Simple decision logic for demo
            state["messages"].append(
                {
                    "role": "assistant",
                    "content": f"Iteration {state['iteration']}: Evaluated findings.",
                }
            )

            return state

    def _should_continue(self, state: ResearchState, max_iterations: int | None = None) -> str:
        """Determine if research should continue.

        Args:
            state: Current graph state
            max_iterations: Iteration bound for this invocation. Defaults to
                self.settings.max_iterations, since this method is also
                registered directly as a LangGraph conditional-edge
                callback (see _build_graph), which invokes it as
                `self._should_continue(state)` with no way to pass a
                per-call override -- that compiled graph path is
                currently unused (invoke() calls the simulated
                _simulate_graph_execution instead), but the default
                keeps this method correct if that changes.

        Returns:
            "continue" to research more, "end" to finish
        """
        effective_max_iterations = max_iterations if max_iterations is not None else self.settings.max_iterations

        # Stop if max iterations reached
        if state["iteration"] >= effective_max_iterations:
            logger.info("Max iterations reached", iterations=state["iteration"])
            return "end"

        # Continue research for demo purposes
        if state["iteration"] < 2:
            return "continue"

        return "end"

    async def invoke(self, query: str, max_iterations: int | None = None) -> dict[str, Any]:
        """Invoke the research agent.

        Args:
            query: Research query
            max_iterations: Optional override for max iterations (defaults to settings.max_iterations)

        Returns:
            Dictionary with findings and analysis
        """
        with tracer.start_as_current_span("research_invoke"):
            logger.info("Invoking research agent", query=query)

            # Create initial state
            initial_state: ResearchState = {
                "query": query,
                "research_findings": [],
                "analysis": "",
                "messages": [{"role": "user", "content": query}],
                "iteration": 0,
            }

            # Resolved per-call rather than mutating self.settings, which
            # is shared across concurrent requests to this agent -- an
            # earlier version wrote `self.settings.max_iterations =
            # max_iterations` here, which both raced with other
            # in-flight requests and raised a Pydantic validation error
            # ("Settings object has no field max_iterations") since the
            # field was never declared as mutable/existent in the first
            # place (confirmed by reproduction).
            effective_max_iterations = max_iterations if max_iterations else self.settings.max_iterations

            # Run the graph (note: in async context, would need async graph)
            # final_state = await self.graph.ainvoke(initial_state)

            # For demo, simulate graph execution
            final_state = await self._simulate_graph_execution(initial_state, effective_max_iterations)

            return {
                "findings": final_state["research_findings"],
                "analysis": final_state["analysis"],
                "iterations": final_state["iteration"],
                "messages": final_state["messages"],
            }

    async def _simulate_graph_execution(self, state: ResearchState, max_iterations: int) -> ResearchState:
        """Simulate graph execution for demo purposes.

        Args:
            state: Initial state
            max_iterations: Iteration bound for this invocation

        Returns:
            Final state after graph execution
        """
        while state["iteration"] < max_iterations:
            state = await self._research_node(state)
            state = await self._analyze_node(state)
            state = await self._decide_node(state)

            if self._should_continue(state, max_iterations) == "end":
                break

        return state
