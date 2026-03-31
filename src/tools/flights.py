"""
Mock MCP Flight Tool Server for the Agentic Travel Planner (Phase 1).

Provides deterministic hardcoded flight search results that exercise the full
ranking and formatting logic used by the Flight_Agent.

Requirements: 19.3, 19.4, 10.2, 10.3
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

# JSON Schema for flight search input validation
FLIGHT_SEARCH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["origin", "destination", "departure_date", "adults"],
    "properties": {
        "origin": {
            "type": "string",
            "pattern": "^[A-Z]{3}$",
            "description": "Departure airport IATA code (3 uppercase letters)",
        },
        "destination": {
            "type": "string",
            "pattern": "^[A-Z]{3}$",
            "description": "Arrival airport IATA code (3 uppercase letters)",
        },
        "departure_date": {
            "type": "string",
            "pattern": r"^\d{4}-\d{2}-\d{2}$",
            "description": "Departure date in ISO 8601 format (YYYY-MM-DD)",
        },
        "return_date": {
            "type": ["string", "null"],
            "pattern": r"^\d{4}-\d{2}-\d{2}$",
            "description": "Return date in ISO 8601 format (YYYY-MM-DD), or null for one-way",
        },
        "adults": {
            "type": "integer",
            "minimum": 1,
            "maximum": 9,
            "description": "Number of adult travelers",
        },
        "max_results": {
            "type": "integer",
            "minimum": 1,
            "maximum": 50,
            "default": 10,
            "description": "Maximum number of results to return",
        },
    },
    "additionalProperties": False,
}


def validate_flight_search_input(params: dict) -> None:
    """
    Validate flight search input parameters against the JSON schema.

    Raises:
        ValueError: with a structured error dict as the message if validation fails.
    """
    import re

    required_fields = FLIGHT_SEARCH_SCHEMA["required"]
    properties = FLIGHT_SEARCH_SCHEMA["properties"]

    # Check required fields
    for field in required_fields:
        if field not in params:
            raise ValueError({
                "error_type": "validation_error",
                "message": f"Missing required field: '{field}'",
                "retry_after_seconds": None,
            })

    # Check for unexpected fields
    if FLIGHT_SEARCH_SCHEMA.get("additionalProperties") is False:
        for key in params:
            if key not in properties:
                raise ValueError({
                    "error_type": "validation_error",
                    "message": f"Unexpected field: '{key}'",
                    "retry_after_seconds": None,
                })

    # Validate each field
    for field, value in params.items():
        if field not in properties:
            continue
        schema = properties[field]

        # Type check (handle union types like ["string", "null"])
        expected_types = schema.get("type")
        if expected_types is not None:
            if isinstance(expected_types, list):
                allowed = []
                for t in expected_types:
                    if t == "string":
                        allowed.append(str)
                    elif t == "integer":
                        allowed.append(int)
                    elif t == "null":
                        allowed.append(type(None))
                if not isinstance(value, tuple(allowed)):
                    raise ValueError({
                        "error_type": "validation_error",
                        "message": f"Field '{field}' must be one of types {expected_types}, got {type(value).__name__}",
                        "retry_after_seconds": None,
                    })
            else:
                type_map = {"string": str, "integer": int, "number": float, "boolean": bool}
                expected_py = type_map.get(expected_types)
                if expected_py and not isinstance(value, expected_py):
                    # Allow int where number is expected
                    if expected_types == "number" and isinstance(value, int):
                        pass
                    else:
                        raise ValueError({
                            "error_type": "validation_error",
                            "message": f"Field '{field}' must be of type '{expected_types}', got {type(value).__name__}",
                            "retry_after_seconds": None,
                        })

        # Skip further checks if value is None (allowed for nullable fields)
        if value is None:
            continue

        # Pattern check
        if "pattern" in schema and isinstance(value, str):
            if not re.match(schema["pattern"], value):
                raise ValueError({
                    "error_type": "validation_error",
                    "message": f"Field '{field}' value '{value}' does not match required pattern '{schema['pattern']}'",
                    "retry_after_seconds": None,
                })

        # Minimum / maximum for integers
        if "minimum" in schema and isinstance(value, int):
            if value < schema["minimum"]:
                raise ValueError({
                    "error_type": "validation_error",
                    "message": f"Field '{field}' must be >= {schema['minimum']}, got {value}",
                    "retry_after_seconds": None,
                })
        if "maximum" in schema and isinstance(value, int):
            if value > schema["maximum"]:
                raise ValueError({
                    "error_type": "validation_error",
                    "message": f"Field '{field}' must be <= {schema['maximum']}, got {value}",
                    "retry_after_seconds": None,
                })


# ---------------------------------------------------------------------------
# Hardcoded mock flight data (deterministic — same input → same output)
# Pre-ranked by composite score: 0.5*price_norm + 0.3*duration_norm + 0.2*stops_norm
# ---------------------------------------------------------------------------

_MOCK_FLIGHTS_RAW = [
    # Cheapest, medium duration, 1 stop
    {
        "airline": "Spirit Airlines",
        "flight_number": "NK1042",
        "origin": "ORIGIN",
        "destination": "DESTINATION",
        "departure_time": "DEPARTURE_DATE T06:00:00",
        "arrival_time": "DEPARTURE_DATE T14:30:00",
        "duration_minutes": 510,
        "stops": 1,
        "price_per_person": "189.00",
        "total_price": "TOTAL_PRICE",
        "currency": "USD",
    },
    # Mid-price, short duration, direct
    {
        "airline": "Delta Air Lines",
        "flight_number": "DL0408",
        "origin": "ORIGIN",
        "destination": "DESTINATION",
        "departure_time": "DEPARTURE_DATE T08:15:00",
        "arrival_time": "DEPARTURE_DATE T13:45:00",
        "duration_minutes": 330,
        "stops": 0,
        "price_per_person": "312.00",
        "total_price": "TOTAL_PRICE",
        "currency": "USD",
    },
    # Mid-price, medium duration, 1 stop
    {
        "airline": "American Airlines",
        "flight_number": "AA0721",
        "origin": "ORIGIN",
        "destination": "DESTINATION",
        "departure_time": "DEPARTURE_DATE T10:00:00",
        "arrival_time": "DEPARTURE_DATE T17:20:00",
        "duration_minutes": 440,
        "stops": 1,
        "price_per_person": "265.00",
        "total_price": "TOTAL_PRICE",
        "currency": "USD",
    },
    # Higher price, shortest duration, direct
    {
        "airline": "United Airlines",
        "flight_number": "UA0555",
        "origin": "ORIGIN",
        "destination": "DESTINATION",
        "departure_time": "DEPARTURE_DATE T12:30:00",
        "arrival_time": "DEPARTURE_DATE T17:15:00",
        "duration_minutes": 285,
        "stops": 0,
        "price_per_person": "398.00",
        "total_price": "TOTAL_PRICE",
        "currency": "USD",
    },
    # Most expensive, long duration, 2 stops
    {
        "airline": "British Airways",
        "flight_number": "BA0117",
        "origin": "ORIGIN",
        "destination": "DESTINATION",
        "departure_time": "DEPARTURE_DATE T14:00:00",
        "arrival_time": "DEPARTURE_DATE T23:55:00",
        "duration_minutes": 595,
        "stops": 2,
        "price_per_person": "445.00",
        "total_price": "TOTAL_PRICE",
        "currency": "USD",
    },
]


def _compute_composite_score(
    price: float,
    duration: int,
    stops: int,
    all_prices: list[float],
    all_durations: list[int],
    all_stops: list[int],
) -> float:
    """Compute composite score: 0.5*price_norm + 0.3*duration_norm + 0.2*stops_norm."""
    def normalize(value: float, values: list[float]) -> float:
        min_v, max_v = min(values), max(values)
        if max_v == min_v:
            return 0.0
        return (value - min_v) / (max_v - min_v)

    price_norm = normalize(price, all_prices)
    duration_norm = normalize(duration, [float(d) for d in all_durations])
    stops_norm = normalize(stops, [float(s) for s in all_stops])

    return 0.5 * price_norm + 0.3 * duration_norm + 0.2 * stops_norm


def _build_flights(params: dict) -> list[dict]:
    """Build and rank the mock flight list for the given search params."""
    origin = params["origin"]
    destination = params["destination"]
    departure_date = params["departure_date"]
    adults = params["adults"]
    max_results = params.get("max_results", 10)

    prices = [float(f["price_per_person"]) for f in _MOCK_FLIGHTS_RAW]
    durations = [f["duration_minutes"] for f in _MOCK_FLIGHTS_RAW]
    stops_list = [f["stops"] for f in _MOCK_FLIGHTS_RAW]

    flights = []
    for raw in _MOCK_FLIGHTS_RAW:
        price_pp = float(raw["price_per_person"])
        total = price_pp * adults
        score = _compute_composite_score(
            price_pp, raw["duration_minutes"], raw["stops"],
            prices, durations, stops_list,
        )
        flight = {
            "airline": raw["airline"],
            "flight_number": raw["flight_number"],
            "origin": origin,
            "destination": destination,
            "departure_time": f"{departure_date}T{raw['departure_time'].split('T')[1]}",
            "arrival_time": f"{departure_date}T{raw['arrival_time'].split('T')[1]}",
            "duration_minutes": raw["duration_minutes"],
            "stops": raw["stops"],
            "price_per_person": str(round(price_pp, 2)),
            "total_price": str(round(total, 2)),
            "currency": raw["currency"],
            "_composite_score": round(score, 6),
        }
        flights.append(flight)

    # Sort ascending by composite score (lower = better)
    flights.sort(key=lambda f: f["_composite_score"])

    # Strip internal score field and apply max_results
    for f in flights:
        del f["_composite_score"]

    return flights[:max_results]


class MockFlightMCPServer:
    """
    Mock MCP server for flight search.

    Returns deterministic hardcoded flight options pre-ranked by composite score.
    Validates input against the JSON schema before returning results.
    """

    def search_flights(self, params: dict) -> dict:
        """
        Search for flights matching the given parameters.

        Args:
            params: dict matching FLIGHT_SEARCH_SCHEMA

        Returns:
            On success:
                {
                    "flights": [<FlightOption-compatible dicts>],
                    "search_metadata": {"source": "mock", "retrieved_at": "<ISO datetime>"}
                }
            On validation failure:
                {
                    "error_type": "validation_error",
                    "message": "<description>",
                    "retry_after_seconds": null
                }
        """
        try:
            validate_flight_search_input(params)
        except ValueError as exc:
            return exc.args[0]

        flights = _build_flights(params)
        retrieved_at = datetime.now(timezone.utc).isoformat()

        return {
            "flights": flights,
            "search_metadata": {
                "source": "mock",
                "retrieved_at": retrieved_at,
            },
        }
