"""
AgentCore entrypoint for the Agentic Travel Planner (Phase 1).

Wraps the compiled LangGraph graph with the AgentCore @entrypoint decorator.
Gracefully stubs the decorator when bedrock_agentcore is not installed so that
Phase 1 tests work without AgentCore.

Requirements: 12.1, 19.1, 19.2
"""

from __future__ import annotations

import uuid
from typing import Any

from src.graph import graph
from src.state import HITLStatus

# ---------------------------------------------------------------------------
# Graceful AgentCore import — stub decorator when package is not installed
# ---------------------------------------------------------------------------

try:
    from bedrock_agentcore.runtime import entrypoint as agentcore_entrypoint
    _AGENTCORE_AVAILABLE = True
except ImportError:
    _AGENTCORE_AVAILABLE = False

    def agentcore_entrypoint(fn):  # type: ignore[misc]
        """No-op stub when bedrock_agentcore is not installed."""
        return fn


# ---------------------------------------------------------------------------
# Entrypoint function
# ---------------------------------------------------------------------------

@agentcore_entrypoint
def travel_planner(request: dict[str, Any]) -> dict[str, Any]:
    """
    AgentCore entrypoint for the travel planner graph.

    Args:
        request: dict containing at minimum:
            - "raw_request": str — the traveler's natural-language trip request
            - "session_id": str (optional) — injected by AgentCore runtime
            - "traveler_id": str (optional)

    Returns:
        The final Graph_State as a dict.
    """
    # Build initial state with sensible defaults
    initial_state = {
        "session_id": request.get("session_id") or str(uuid.uuid4()),
        "traveler_id": request.get("traveler_id") or "anonymous",
        "raw_request": request.get("raw_request", ""),
        "messages": [],
        "itinerary": None,
        "agent_results": {},
        "hitl_status": HITLStatus.NOT_REACHED,
        "preference_profile": None,
        "disruption": None,
        "errors": [],
    }

    result = graph.invoke(initial_state)
    return dict(result)
