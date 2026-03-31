"""
Phase 1 Supervisor Agent for the Agentic Travel Planner.

Single-node LangGraph agent that:
- Extracts trip details from raw_request using LLM (with regex fallback for testing)
- Calls mock flight and hotel MCP servers
- Assembles results into Graph_State

Requirements: 19.1, 19.2, 11.2, 11.5, 12.1
"""

from __future__ import annotations

import re
from typing import Any

from src.state import Graph_State


def _extract_trip_details_regex(raw_request: str) -> dict[str, Any]:
    """
    Fallback regex/keyword extraction when no LLM is available.
    Parses common trip request patterns to extract origin, destination, dates, adults.
    """
    text = raw_request.upper()

    # Extract IATA codes (3 uppercase letters) — look for "FROM XYZ" or "XYZ TO ABC"
    iata_pattern = r"\b([A-Z]{3})\b"
    iata_matches = re.findall(iata_pattern, text)

    # Filter out common English words that are 3 letters
    common_words = {
        "THE", "AND", "FOR", "ARE", "BUT", "NOT", "YOU", "ALL", "CAN", "HER",
        "WAS", "ONE", "OUR", "OUT", "DAY", "GET", "HAS", "HIM", "HIS", "HOW",
        "ITS", "MAY", "NEW", "NOW", "OLD", "SEE", "TWO", "WAY", "WHO", "BOY",
        "DID", "ITS", "LET", "PUT", "SAY", "SHE", "TOO", "USE", "FLY", "FEW",
        "GOT", "HAD", "HIT", "HOT", "HOW", "JOY", "LAY", "LED", "LET", "LIE",
        "LOT", "LOW", "MAN", "MET", "MID", "MIX", "MOB", "MOD", "MOM", "MOP",
        "MOW", "MUD", "MUG", "MUM", "NAP", "NAY", "NET", "NIL", "NIT", "NOD",
        "NOR", "OAK", "OAR", "OAT", "ODD", "ODE", "OFF", "OFT", "OHM", "OIL",
        "OPT", "ORB", "ORE", "OUR", "OWE", "OWL", "OWN", "PAD", "PAL", "PAN",
        "PAP", "PAR", "PAT", "PAW", "PAY", "PEA", "PEG", "PEN", "PEP", "PET",
        "PEW", "PIE", "PIG", "PIN", "PIT", "PLY", "POD", "POP", "POT", "POW",
        "PRY", "PUB", "PUG", "PUN", "PUP", "PUS", "PYX", "RAG", "RAM", "RAN",
        "RAP", "RAT", "RAW", "RAY", "RED", "REF", "RIB", "RID", "RIG", "RIM",
        "RIP", "ROB", "ROD", "ROE", "ROT", "ROW", "RUB", "RUG", "RUM", "RUN",
        "RUT", "SAC", "SAD", "SAG", "SAP", "SAT", "SAW", "SET", "SEW", "SIN",
        "SIP", "SIR", "SIT", "SIX", "SKI", "SKY", "SLY", "SOB", "SOD", "SON",
        "SOP", "SOT", "SOW", "SOY", "SPA", "SPY", "STY", "SUB", "SUM", "SUN",
        "SUP", "TAB", "TAD", "TAN", "TAP", "TAR", "TAT", "TAX", "TEA", "TEN",
        "TIE", "TIN", "TIP", "TOE", "TON", "TOP", "TOT", "TOW", "TOY", "TUB",
        "TUG", "TUN", "TUP", "TUT", "TUX", "TWO", "URN", "VAN", "VAT", "VET",
        "VIA", "VIE", "VOW", "WAD", "WAG", "WAR", "WAS", "WAX", "WEB", "WED",
        "WEE", "WET", "WHO", "WHY", "WIG", "WIN", "WIT", "WOE", "WOK", "WON",
        "WOO", "WOW", "YAK", "YAM", "YAP", "YAW", "YEA", "YEW", "YOB", "YOD",
        "YON", "YOU", "ZAP", "ZAX", "ZED", "ZEE", "ZEN", "ZIT", "ZOO",
        # Travel-specific common words
        "FLY", "AIR", "JET", "BUS", "CAR", "VAN", "MAP", "BAG", "BED", "INN",
        "SPA", "GYM", "BAR", "PUB", "EAT", "SEA", "SKI", "SUN", "FUN", "ART",
        "USD", "EUR", "GBP", "JPY", "CAD", "AUD", "CHF",
    }
    iata_codes = [code for code in iata_matches if code not in common_words]

    origin = iata_codes[0] if len(iata_codes) >= 1 else "JFK"
    destination = iata_codes[1] if len(iata_codes) >= 2 else "LAX"

    # Extract dates (YYYY-MM-DD or MM/DD/YYYY or "Month DD" patterns)
    date_patterns = [
        r"\b(\d{4}-\d{2}-\d{2})\b",
        r"\b(\d{2}/\d{2}/\d{4})\b",
    ]
    dates = []
    for pattern in date_patterns:
        dates.extend(re.findall(pattern, raw_request))

    departure_date = dates[0] if dates else "2025-08-01"
    return_date = dates[1] if len(dates) >= 2 else None

    # Extract number of adults
    adults_match = re.search(
        r"\b(\d+)\s*(?:adult|person|people|passenger|traveler|traveller)s?\b",
        raw_request,
        re.IGNORECASE,
    )
    adults = int(adults_match.group(1)) if adults_match else 1

    # Extract destination city name for hotel search
    # Look for "to <City>" or "in <City>" patterns
    city_match = re.search(
        r"\b(?:to|in|visit(?:ing)?|going to|travel(?:ling)? to)\s+([A-Za-z\s]+?)(?:\s+from|\s+on|\s+for|\s+with|\s*,|\s*\.|\s*$)",
        raw_request,
        re.IGNORECASE,
    )
    destination_city = city_match.group(1).strip() if city_match else destination

    return {
        "origin": origin,
        "destination": destination,
        "destination_city": destination_city,
        "departure_date": departure_date,
        "return_date": return_date,
        "adults": adults,
    }


def _extract_trip_details_llm(model: Any, raw_request: str) -> dict[str, Any]:
    """
    Use the LLM to extract structured trip details from the raw request.
    Falls back to regex extraction if the LLM call fails.
    """
    prompt = f"""Extract trip details from this travel request and respond with ONLY a JSON object.

Travel request: {raw_request}

Respond with exactly this JSON structure (no markdown, no explanation):
{{
  "origin": "<3-letter IATA airport code or best guess>",
  "destination": "<3-letter IATA airport code or best guess>",
  "destination_city": "<destination city name>",
  "departure_date": "<YYYY-MM-DD>",
  "return_date": "<YYYY-MM-DD or null>",
  "adults": <integer>
}}"""

    try:
        response = model.invoke(prompt)
        content = response.content if hasattr(response, "content") else str(response)

        # Strip markdown code blocks if present
        content = re.sub(r"```(?:json)?\s*", "", content).strip()
        content = content.rstrip("```").strip()

        import json
        details = json.loads(content)

        # Validate required fields
        required = ["origin", "destination", "departure_date", "adults"]
        for field in required:
            if field not in details:
                raise ValueError(f"Missing field: {field}")

        # Ensure destination_city has a fallback
        if "destination_city" not in details or not details["destination_city"]:
            details["destination_city"] = details["destination"]

        return details
    except Exception:
        # Fall back to regex extraction
        return _extract_trip_details_regex(raw_request)


class SupervisorAgent:
    """
    Phase 1 Supervisor Agent.

    Accepts injected model and MCP servers for testability without live AWS credentials.
    """

    def __init__(self, model=None, flight_server=None, hotel_server=None):
        from src.tools.flights import MockFlightMCPServer
        from src.tools.hotels import MockHotelMCPServer

        # Lazy-load the real model only when not injected (avoids AWS calls in tests)
        self._model = model
        self.flight_server = flight_server or MockFlightMCPServer()
        self.hotel_server = hotel_server or MockHotelMCPServer()

    @property
    def model(self):
        if self._model is None:
            from src.config.models import get_model
            self._model = get_model("supervisor")
        return self._model

    def _extract_trip_details(self, raw_request: str) -> dict[str, Any]:
        """Extract trip details using LLM if available, otherwise regex fallback."""
        if self._model is not None:
            return _extract_trip_details_llm(self._model, raw_request)
        # No model injected — use regex fallback (safe for testing without credentials)
        return _extract_trip_details_regex(raw_request)

    def run(self, state: Graph_State) -> dict:
        """
        LangGraph node function. Extracts trip details, calls mock tools, assembles results.

        Returns a dict of state fields to update (LangGraph node return pattern).
        """
        raw_request = state.get("raw_request", "")
        errors: list[str] = list(state.get("errors") or [])
        agent_results: dict[str, dict] = dict(state.get("agent_results") or {})

        # Step 1: Extract trip details
        trip = self._extract_trip_details(raw_request)

        # Step 2: Search flights
        flight_params = {
            "origin": trip["origin"],
            "destination": trip["destination"],
            "departure_date": trip["departure_date"],
            "adults": trip["adults"],
        }
        if trip.get("return_date"):
            flight_params["return_date"] = trip["return_date"]

        flight_result = self.flight_server.search_flights(flight_params)
        if "error_type" in flight_result:
            errors.append(f"flight_search error: {flight_result.get('message', 'unknown error')}")
            agent_results["flight"] = {}
        else:
            agent_results["flight"] = flight_result

        # Step 3: Search hotels
        # Derive check_in / check_out from departure_date and return_date
        check_in = trip["departure_date"]
        check_out = trip.get("return_date") or trip["departure_date"]

        # If no return date, default to 1 night after departure
        if check_out == check_in:
            from datetime import date, timedelta
            try:
                d = date.fromisoformat(check_in)
                check_out = (d + timedelta(days=1)).isoformat()
            except ValueError:
                check_out = check_in

        hotel_params = {
            "location": trip.get("destination_city") or trip["destination"],
            "check_in": check_in,
            "check_out": check_out,
            "adults": trip["adults"],
        }

        hotel_result = self.hotel_server.search_hotels(hotel_params)
        if "error_type" in hotel_result:
            errors.append(f"hotel_search error: {hotel_result.get('message', 'unknown error')}")
            agent_results["hotel"] = {}
        else:
            agent_results["hotel"] = hotel_result

        return {
            "agent_results": agent_results,
            "errors": errors,
        }
