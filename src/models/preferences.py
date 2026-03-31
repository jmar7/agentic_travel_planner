"""
Pydantic v2 models for traveler preferences and disruption recovery context.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from src.models.itinerary import Itinerary


class PreferenceProfile(BaseModel):
    """
    Long-term preference record for a traveler, persisted in AgentCore Memory.

    Loaded at session start and injected into the initial ``Graph_State`` so
    that all specialist agents can personalise their results without querying
    memory directly.
    """

    traveler_id: str = Field(..., description="Identifier of the traveler.")
    accommodation_type: list[str] = Field(
        default_factory=list,
        description="Preferred accommodation types (e.g. ['boutique', 'resort']).",
    )
    avoided_accommodation: list[str] = Field(
        default_factory=list,
        description="Accommodation types to exclude (e.g. ['chain']).",
    )
    activity_categories: list[str] = Field(
        default_factory=list,
        description="Preferred activity categories (e.g. ['food', 'history', 'outdoor']).",
    )
    avoided_activity_types: list[str] = Field(
        default_factory=list,
        description="Activity types to exclude (e.g. ['tourist_trap']).",
    )
    budget_tier: str = Field(
        ..., description="Budget tier: 'budget', 'mid', or 'luxury'."
    )
    dietary_restrictions: list[str] = Field(
        default_factory=list,
        description="Dietary restrictions (e.g. ['vegetarian', 'halal']).",
    )
    preferred_currency: str = Field(
        ..., description="ISO 4217 preferred currency code (e.g. 'USD')."
    )
    preferred_temp_unit: str = Field(
        ..., description="Preferred temperature unit: 'C' or 'F'."
    )
    explicit_preferences: list[str] = Field(
        default_factory=list,
        description="Free-text preference statements made by the traveler.",
    )
    last_updated: str = Field(
        ..., description="ISO 8601 datetime of the last profile update."
    )


class DisruptionContext(BaseModel):
    """
    Context for an active disruption recovery workflow.

    Populated by the Supervisor when a traveler reports a disruption and
    stored in ``Graph_State.disruption`` for the duration of the recovery flow.
    """

    disruption_type: str = Field(
        ...,
        description=(
            "Type of disruption: 'flight_cancellation', 'delay', or 'hotel_issue'."
        ),
    )
    affected_flight_id: Optional[str] = Field(
        None, description="ID of the disrupted flight, if applicable."
    )
    original_departure: Optional[str] = Field(
        None, description="ISO 8601 datetime of the original scheduled departure."
    )
    search_window_hours: int = Field(
        default=24,
        ge=1,
        description=(
            "Hours around the original departure to search for alternatives. "
            "Starts at 24 and extends to 48 when no alternatives are found."
        ),
    )
    affected_activity_ids: list[str] = Field(
        default_factory=list,
        description="IDs of activities that fall after the disrupted departure time.",
    )
    recovery_itinerary: Optional["Itinerary"] = Field(
        None,
        description="Revised itinerary assembled during disruption recovery, if ready.",
    )
