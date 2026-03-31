"""
Mock MCP Hotel Tool Server for the Agentic Travel Planner (Phase 1).

Provides deterministic hardcoded hotel search results that exercise the full
ranking and formatting logic used by the Hotel_Agent.

Requirements: 19.3, 19.4, 10.2, 10.3
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

# JSON Schema for hotel search input validation
HOTEL_SEARCH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["location", "check_in", "check_out", "adults"],
    "properties": {
        "location": {
            "type": "string",
            "minLength": 1,
            "description": "City name or destination string",
        },
        "check_in": {
            "type": "string",
            "pattern": r"^\d{4}-\d{2}-\d{2}$",
            "description": "Check-in date in ISO 8601 format (YYYY-MM-DD)",
        },
        "check_out": {
            "type": "string",
            "pattern": r"^\d{4}-\d{2}-\d{2}$",
            "description": "Check-out date in ISO 8601 format (YYYY-MM-DD)",
        },
        "adults": {
            "type": "integer",
            "minimum": 1,
            "maximum": 9,
            "description": "Number of adult guests",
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


def validate_hotel_search_input(params: dict) -> None:
    """
    Validate hotel search input parameters against the JSON schema.

    Raises:
        ValueError: with a structured error dict as the message if validation fails.
    """
    import re

    required_fields = HOTEL_SEARCH_SCHEMA["required"]
    properties = HOTEL_SEARCH_SCHEMA["properties"]

    # Check required fields
    for field in required_fields:
        if field not in params:
            raise ValueError({
                "error_type": "validation_error",
                "message": f"Missing required field: '{field}'",
                "retry_after_seconds": None,
            })

    # Check for unexpected fields
    if HOTEL_SEARCH_SCHEMA.get("additionalProperties") is False:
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

        # Type check
        expected_types = schema.get("type")
        if expected_types is not None:
            type_map = {"string": str, "integer": int, "number": float, "boolean": bool}
            expected_py = type_map.get(expected_types)
            if expected_py and not isinstance(value, expected_py):
                if expected_types == "number" and isinstance(value, int):
                    pass
                else:
                    raise ValueError({
                        "error_type": "validation_error",
                        "message": f"Field '{field}' must be of type '{expected_types}', got {type(value).__name__}",
                        "retry_after_seconds": None,
                    })

        # Pattern check
        if "pattern" in schema and isinstance(value, str):
            if not re.match(schema["pattern"], value):
                raise ValueError({
                    "error_type": "validation_error",
                    "message": f"Field '{field}' value '{value}' does not match required pattern '{schema['pattern']}'",
                    "retry_after_seconds": None,
                })

        # minLength for strings
        if "minLength" in schema and isinstance(value, str):
            if len(value) < schema["minLength"]:
                raise ValueError({
                    "error_type": "validation_error",
                    "message": f"Field '{field}' must have at least {schema['minLength']} character(s)",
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
# Hardcoded mock hotel data (deterministic — same input → same output)
# Mix of boutique and chain hotels with varying star ratings, prices, distances
# ---------------------------------------------------------------------------

_MOCK_HOTELS_RAW = [
    {
        "property_name": "The Artisan Boutique Hotel",
        "star_rating": 4.5,
        "nightly_rate": "185.00",
        "currency": "USD",
        "distance_km": 0.8,
        "loyalty_program": None,
        "is_boutique": True,
    },
    {
        "property_name": "Marriott City Center",
        "star_rating": 4.0,
        "nightly_rate": "210.00",
        "currency": "USD",
        "distance_km": 1.2,
        "loyalty_program": "Marriott Bonvoy",
        "is_boutique": False,
    },
    {
        "property_name": "The Garden Inn",
        "star_rating": 3.5,
        "nightly_rate": "120.00",
        "currency": "USD",
        "distance_km": 2.1,
        "loyalty_program": None,
        "is_boutique": True,
    },
    {
        "property_name": "Hilton Downtown",
        "star_rating": 4.0,
        "nightly_rate": "245.00",
        "currency": "USD",
        "distance_km": 0.5,
        "loyalty_program": "Hilton Honors",
        "is_boutique": False,
    },
    {
        "property_name": "Casa Pequeña",
        "star_rating": 3.0,
        "nightly_rate": "95.00",
        "currency": "USD",
        "distance_km": 3.4,
        "loyalty_program": None,
        "is_boutique": True,
    },
]


def _nights_between(check_in: str, check_out: str) -> int:
    """Return the number of nights between two ISO date strings."""
    from datetime import date

    fmt = "%Y-%m-%d"
    d_in = datetime.strptime(check_in, fmt).date()
    d_out = datetime.strptime(check_out, fmt).date()
    delta = (d_out - d_in).days
    return max(delta, 1)


def _build_hotels(params: dict) -> list[dict]:
    """Build the mock hotel list for the given search params."""
    check_in = params["check_in"]
    check_out = params["check_out"]
    max_results = params.get("max_results", 10)

    nights = _nights_between(check_in, check_out)

    hotels = []
    for raw in _MOCK_HOTELS_RAW:
        nightly = float(raw["nightly_rate"])
        total = nightly * nights
        hotel = {
            "property_name": raw["property_name"],
            "star_rating": raw["star_rating"],
            "nightly_rate": str(round(nightly, 2)),
            "total_cost": str(round(total, 2)),
            "currency": raw["currency"],
            "check_in": check_in,
            "check_out": check_out,
            "distance_km": raw["distance_km"],
            "loyalty_program": raw["loyalty_program"],
            "is_boutique": raw["is_boutique"],
        }
        hotels.append(hotel)

    # Default ranking: price-to-rating ratio descending (higher = better value)
    # rating / nightly_rate — higher star rating per dollar is better
    hotels.sort(
        key=lambda h: float(h["star_rating"]) / float(h["nightly_rate"]),
        reverse=True,
    )

    return hotels[:max_results]


class MockHotelMCPServer:
    """
    Mock MCP server for hotel search.

    Returns deterministic hardcoded accommodation options ranked by price-to-rating ratio.
    Validates input against the JSON schema before returning results.
    """

    def search_hotels(self, params: dict) -> dict:
        """
        Search for hotels matching the given parameters.

        Args:
            params: dict matching HOTEL_SEARCH_SCHEMA

        Returns:
            On success:
                {
                    "hotels": [<AccommodationOption-compatible dicts>],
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
            validate_hotel_search_input(params)
        except ValueError as exc:
            return exc.args[0]

        hotels = _build_hotels(params)
        retrieved_at = datetime.now(timezone.utc).isoformat()

        return {
            "hotels": hotels,
            "search_metadata": {
                "source": "mock",
                "retrieved_at": retrieved_at,
            },
        }
