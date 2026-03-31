"""
LangGraph graph definition for the Agentic Travel Planner (Phase 1).

Builds a StateGraph with a single "supervisor" node and exports:
- `graph`: the compiled graph (default, uses real model + mock servers)
- `build_graph(...)`: factory function for testing with injected dependencies

Requirements: 19.1, 19.2, 11.2, 11.5
"""

from __future__ import annotations

from langgraph.graph import StateGraph, END

from src.state import Graph_State
from src.agents.supervisor import SupervisorAgent


def build_graph(
    flight_server=None,
    hotel_server=None,
    model=None,
) -> "CompiledGraph":
    """
    Build and compile the Phase 1 LangGraph state graph.

    Args:
        flight_server: Optional injected MockFlightMCPServer (for testing).
        hotel_server:  Optional injected MockHotelMCPServer (for testing).
        model:         Optional injected LLM (for testing without AWS credentials).

    Returns:
        A compiled LangGraph graph ready for invocation.
    """
    supervisor = SupervisorAgent(
        model=model,
        flight_server=flight_server,
        hotel_server=hotel_server,
    )

    builder = StateGraph(Graph_State)
    builder.add_node("supervisor", supervisor.run)
    builder.set_entry_point("supervisor")
    builder.add_edge("supervisor", END)

    return builder.compile()


# Default compiled graph — model and servers are lazily initialized on first use
graph = build_graph()
