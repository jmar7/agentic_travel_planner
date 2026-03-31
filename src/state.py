"""
LangGraph Graph_State TypedDict and HITLStatus enum for the Agentic Travel Planner.

Defines the shared state that flows through the LangGraph state graph across all
agent nodes within a single session.
"""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING, Annotated, Optional
from typing_extensions import TypedDict

from langgraph.graph.message import add_messages

if TYPE_CHECKING:
    from src.models.itinerary import Itinerary
    from src.models.preferences import DisruptionContext, PreferenceProfile


class HITLStatus(str, Enum):
    """Human-in-the-loop gate status for a session."""

    NOT_REACHED = "not_reached"
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    MODIFIED = "modified"
    TIMED_OUT = "timed_out"


class Graph_State(TypedDict):
    """
    Shared LangGraph state that is passed between all agent nodes in a session.

    Fields
    ------
    session_id:
        Unique identifier for the current session (UUID string).
    traveler_id:
        Identifier for the authenticated traveler.
    raw_request:
        The original natural-language trip request submitted by the traveler.
    messages:
        Full conversation history. Uses the ``add_messages`` reducer so messages
        are appended rather than replaced on each state update.
    itinerary:
        The assembled ``Itinerary`` object. ``None`` until all specialist agents
        have completed and the Supervisor has merged their results.
    agent_results:
        Per-agent output keyed by agent name (e.g. ``"flight"``, ``"hotel"``).
        Each value is a raw dict so that agents remain loosely coupled.
    hitl_status:
        Current state of the human-in-the-loop gate for this session.
    preference_profile:
        The traveler's long-term ``PreferenceProfile`` loaded from AgentCore
        Memory at session start. ``None`` when no profile exists yet.
    disruption:
        Context for an active disruption recovery workflow. ``None`` during
        normal planning sessions.
    errors:
        Accumulator for non-fatal error messages produced by any agent node.
    """

    # Session identity
    session_id: str
    traveler_id: str

    # Raw input
    raw_request: str

    # Conversation history (append-only via add_messages reducer)
    messages: Annotated[list, add_messages]

    # Assembled itinerary (None until all agents complete)
    itinerary: Optional["Itinerary"]

    # Per-agent results keyed by agent name
    agent_results: dict[str, dict]

    # HITL gate state
    hitl_status: HITLStatus

    # Loaded at session start, updated at session end
    preference_profile: Optional["PreferenceProfile"]

    # Disruption recovery context
    disruption: Optional["DisruptionContext"]

    # Error accumulator
    errors: list[str]
