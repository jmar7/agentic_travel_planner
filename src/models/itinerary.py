"""
Pydantic v2 models for the Agentic Travel Planner itinerary domain.

These models represent the structured output produced by the specialist agents
(Flight_Agent, Hotel_Agent, Activities_Agent, Budget_Agent) and assembled by
the Supervisor into a complete ``Itinerary``.
"""

from __future__ import annotations

from datetime import date, time
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class FlightOption(BaseModel):
    """A single flight option returned by the Flight_Agent."""

    airline: str = Field(..., description="Airline name (e.g. 'British Airways').")
    flight_number: str = Field(..., description="IATA flight number (e.g. 'BA0117').")
    origin: str = Field(..., description="Departure airport IATA code (e.g. 'LHR').")
    destination: str = Field(..., description="Arrival airport IATA code (e.g. 'JFK').")
    departure_time: str = Field(..., description="ISO 8601 datetime of departure.")
    arrival_time: str = Field(..., description="ISO 8601 datetime of arrival.")
    duration_minutes: int = Field(..., ge=0, description="Total flight duration in minutes.")
    stops: int = Field(..., ge=0, description="Number of layover stops (0 = direct).")
    price_per_person: Decimal = Field(..., ge=0, description="Fare per traveler.")
    total_price: Decimal = Field(..., ge=0, description="Total fare for the whole party.")
    currency: str = Field(..., description="ISO 4217 currency code (e.g. 'USD').")


class AccommodationOption(BaseModel):
    """A single accommodation option returned by the Hotel_Agent."""

    property_name: str = Field(..., description="Name of the hotel or property.")
    star_rating: float = Field(..., ge=0, le=5, description="Star rating (0–5).")
    nightly_rate: Decimal = Field(..., ge=0, description="Cost per night.")
    total_cost: Decimal = Field(..., ge=0, description="Total cost for the full stay.")
    currency: str = Field(..., description="ISO 4217 currency code.")
    check_in: date = Field(..., description="Check-in date.")
    check_out: date = Field(..., description="Check-out date.")
    distance_km: float = Field(
        ..., ge=0, description="Distance in km from key activity areas."
    )
    loyalty_program: Optional[str] = Field(
        None, description="Loyalty programme name if applicable."
    )
    is_boutique: bool = Field(
        ..., description="True if the property is classified as boutique."
    )


class Activity(BaseModel):
    """A single activity or experience in a day plan."""

    name: str = Field(..., description="Activity name.")
    category: str = Field(
        ..., description="Category (e.g. 'food', 'history', 'outdoor')."
    )
    start_time: Optional[time] = Field(None, description="Scheduled start time if known.")
    duration_minutes: int = Field(..., ge=0, description="Estimated duration in minutes.")
    estimated_cost: Decimal = Field(..., ge=0, description="Estimated cost per person.")
    currency: str = Field(..., description="ISO 4217 currency code.")
    opening_hours: str = Field(..., description="Human-readable opening hours string.")
    description: str = Field(..., description="Brief description of the activity.")
    location_lat: float = Field(..., description="Latitude of the activity location.")
    location_lng: float = Field(..., description="Longitude of the activity location.")
    is_supplemented: bool = Field(
        ...,
        description="True if this activity was sourced from the secondary places provider.",
    )
    weather_flagged: bool = Field(
        ...,
        description="True if this is an outdoor activity with adverse weather forecast.",
    )


class WeatherSummary(BaseModel):
    """Daily weather summary for a trip day."""

    high_temp: float = Field(..., description="Forecast high temperature.")
    low_temp: float = Field(..., description="Forecast low temperature.")
    temp_unit: str = Field(..., description="Temperature unit: 'C' or 'F'.")
    precipitation_probability: float = Field(
        ..., ge=0, le=1, description="Probability of precipitation (0–1)."
    )
    condition: str = Field(
        ..., description="Human-readable condition (e.g. 'Sunny', 'Rain')."
    )


class DayPlan(BaseModel):
    """All travel components for a single day of the trip."""

    day_date: date = Field(..., description="Calendar date for this day.")
    flight: Optional[FlightOption] = Field(
        None, description="Flight on this day, if any."
    )
    accommodation: AccommodationOption = Field(
        ..., description="Accommodation for this night."
    )
    activities: list[Activity] = Field(
        default_factory=list, description="Ordered list of activities for the day."
    )
    weather_summary: Optional[WeatherSummary] = Field(
        None, description="Weather forecast for this day."
    )


class TradeOff(BaseModel):
    """A cost-saving trade-off option proposed by the Budget_Agent."""

    description: str = Field(
        ..., description="Human-readable description of the trade-off."
    )
    cost_saving: Decimal = Field(..., ge=0, description="Amount saved by this trade-off.")
    currency: str = Field(..., description="ISO 4217 currency code for the saving.")
    affected_component: str = Field(
        ..., description="Component affected: 'flight', 'hotel', or 'activity'."
    )


class Itinerary(BaseModel):
    """
    Complete day-by-day travel plan assembled by the Supervisor from all
    specialist agent outputs.
    """

    itinerary_id: str = Field(..., description="Unique identifier for this itinerary.")
    traveler_id: str = Field(..., description="Identifier of the traveler.")
    destination: str = Field(..., description="Primary destination of the trip.")
    days: list[DayPlan] = Field(
        default_factory=list, description="Ordered list of day plans."
    )
    total_cost: Decimal = Field(
        ..., ge=0, description="Sum of all flight, accommodation, and activity costs."
    )
    currency: str = Field(
        ..., description="ISO 4217 currency code for all monetary totals."
    )
    budget: Decimal = Field(..., ge=0, description="Traveler's stated budget.")
    is_over_budget: bool = Field(
        ..., description="True when total_cost exceeds budget."
    )
    trade_off_options: list[TradeOff] = Field(
        default_factory=list,
        description="Trade-off suggestions when the itinerary is over budget.",
    )
