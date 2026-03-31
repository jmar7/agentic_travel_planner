# Design Document — Agentic Travel Planner

## Overview

The Agentic Travel Planner is a multi-agent AI platform that lets travelers plan, book, and recover
from travel disruptions through natural language. The system is delivered in three incremental
prototype phases, each building directly on the previous one.

**Core technology choices:**
- **LangGraph (Python)** — state graph orchestration with typed state, conditional routing, parallel
  node execution, and `interrupt_before` HITL checkpoints
- **Amazon Bedrock AgentCore** — serverless runtime providing session isolation, managed memory
  (`AgentCoreMemorySaver`), and MCP tool integration
- **Pluggable LLM layer** — every agent receives its model via dependency injection; model IDs are
  configured per-agent in `agent_config.yaml` and never hardcoded. Defaults to Claude Sonnet 4.x
  for the Supervisor and Claude Haiku 3.x for specialist agents, but any Bedrock-hosted model can
  be substituted without code changes.
- **MCP Servers** — each external API is wrapped in a dedicated Model Context Protocol server so
  agents call tools through a uniform interface
- **React / Next.js** — frontend with Chat, Itinerary, Map, ApprovalGate, and VoiceInterface
- **Amazon Nova Sonic** — bidirectional speech-to-speech via Bedrock streaming API, proxied through
  a Next.js Audio_Proxy route to keep AWS credentials off the client

**Phase progression:**

| Phase | Scope | Key milestone |
|-------|-------|---------------|
| 1 | Single agent, mock tools, CLI | LangGraph + AgentCore integration validated |
| 2 | Multi-agent, HITL, memory, Amadeus API | Parallel execution + approval gates proven |
| 3 | React frontend, Nova Sonic voice, disruption recovery | Full end-to-end demo |

---

## Model Configuration

### Design Principle: Model-Agnostic Agents

No agent hardcodes a model ID. Every agent accepts a `ChatBedrockConverse` (or compatible
`BaseChatModel`) instance injected at construction time. This means swapping Claude Sonnet for
Claude Haiku — or any other Bedrock-hosted model — requires only a config change, not a code
change.

### Model Registry (`src/config/models.py`)

```python
from langchain_aws import ChatBedrockConverse
from functools import lru_cache

# Canonical model IDs — override via environment variables
MODEL_IDS = {
    "supervisor":   "SUPERVISOR_MODEL_ID",
    "flight":       "FLIGHT_AGENT_MODEL_ID",
    "hotel":        "HOTEL_AGENT_MODEL_ID",
    "activities":   "ACTIVITIES_AGENT_MODEL_ID",
    "budget":       "BUDGET_AGENT_MODEL_ID",
}

DEFAULTS = {
    "supervisor":   "anthropic.claude-sonnet-4-5",   # higher reasoning for routing
    "flight":       "anthropic.claude-haiku-3-5",    # fast, cheap for structured search
    "hotel":        "anthropic.claude-haiku-3-5",
    "activities":   "anthropic.claude-haiku-3-5",
    "budget":       "anthropic.claude-haiku-3-5",
}

@lru_cache(maxsize=None)
def get_model(agent_name: str) -> ChatBedrockConverse:
    import os
    model_id = os.getenv(MODEL_IDS[agent_name], DEFAULTS[agent_name])
    return ChatBedrockConverse(model=model_id)
```

### `agent_config.yaml` Model Stanza

```yaml
models:
  supervisor:    ${SUPERVISOR_MODEL_ID:-anthropic.claude-sonnet-4-5}
  flight:        ${FLIGHT_AGENT_MODEL_ID:-anthropic.claude-haiku-3-5}
  hotel:         ${HOTEL_AGENT_MODEL_ID:-anthropic.claude-haiku-3-5}
  activities:    ${ACTIVITIES_AGENT_MODEL_ID:-anthropic.claude-haiku-3-5}
  budget:        ${BUDGET_AGENT_MODEL_ID:-anthropic.claude-haiku-3-5}
```

### Agent Construction Pattern

Each specialist agent follows this pattern so the model is always injected, never imported directly:

```python
# src/agents/flight_agent.py
from src.config.models import get_model

class FlightAgent:
    def __init__(self, model=None):
        self.model = model or get_model("flight")

    def build_graph(self):
        # self.model is used for all LLM calls — never a hardcoded model ID
        ...
```

The Supervisor wires agents together at startup:

```python
# src/entrypoint.py
from src.config.models import get_model
from src.agents.supervisor import SupervisorAgent
from src.agents.flight_agent import FlightAgent
# ...

supervisor = SupervisorAgent(
    model=get_model("supervisor"),
    flight_agent=FlightAgent(model=get_model("flight")),
    hotel_agent=HotelAgent(model=get_model("hotel")),
    activities_agent=ActivitiesAgent(model=get_model("activities")),
    budget_agent=BudgetAgent(model=get_model("budget")),
)
```

### Default Model Assignments and Rationale

| Agent | Default Model | Rationale |
|-------|--------------|-----------|
| Supervisor | Claude Sonnet 4.x | Complex routing, decomposition, HITL logic — benefits from stronger reasoning |
| Flight Agent | Claude Haiku 3.x | Structured search + ranking — fast and cheap; output is schema-validated |
| Hotel Agent | Claude Haiku 3.x | Same as Flight — structured output, preference filtering |
| Activities Agent | Claude Haiku 3.x | Day-plan generation is templated; Haiku handles it well at lower cost |
| Budget Agent | Claude Haiku 3.x | Arithmetic + trade-off generation — deterministic enough for Haiku |

### Swapping Models

To run all agents on the cheapest available model (e.g., for cost benchmarking):

```bash
export SUPERVISOR_MODEL_ID=anthropic.claude-haiku-3-5
export FLIGHT_AGENT_MODEL_ID=anthropic.claude-haiku-3-5
# ... etc
agentcore launch --local
```

To upgrade the Supervisor to a more capable model without touching specialist agents:

```bash
export SUPERVISOR_MODEL_ID=anthropic.claude-opus-4-5
agentcore launch --local
```

Any Bedrock-hosted model that supports the Converse API (tool use + streaming) is a valid
substitution. The `ChatBedrockConverse` wrapper handles the API differences transparently.

### Correctness Property: Model substitution does not change agent output schema

*For any* agent invoked with model A and the same invoked with model B (where both support tool
use), the output SHALL parse successfully against the agent's Pydantic output model regardless of
which model produced it. Agent correctness is defined by output schema compliance, not by which
model generated the response.

**Validates: Requirements 11 (LangGraph architecture extensibility)**

---

## Architecture

### Phase 1 — Walking Skeleton

```
┌─────────────────────────────────────────────────────┐
│  CLI (stdin/stdout)                                  │
└──────────────────────┬──────────────────────────────┘
                       │ Python function call
┌──────────────────────▼──────────────────────────────┐
│  AgentCore Local Runtime  (agentcore launch --local) │
│  ┌──────────────────────────────────────────────┐   │
│  │  Supervisor Agent  (LangGraph state graph)   │   │
│  │  ┌────────────┐  ┌────────────────────────┐  │   │
│  │  │ mock_flight│  │ mock_hotel             │  │   │
│  │  │ _tool      │  │ _tool                  │  │   │
│  │  └────────────┘  └────────────────────────┘  │   │
│  └──────────────────────────────────────────────┘   │
│  agent_config.yaml                                   │
└─────────────────────────────────────────────────────┘
```

Single LangGraph graph with one Supervisor node. The Supervisor calls mock flight and hotel tools
directly. No memory, no HITL, no frontend. The `@entrypoint` decorator wraps the graph for
AgentCore compatibility.

### Phase 2 — Multi-Agent + HITL + Memory

```
┌─────────────────────────────────────────────────────────────────┐
│  AgentCore Runtime  (local or serverless)                        │
│                                                                  │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │  Supervisor  (LangGraph state graph)                      │  │
│  │                                                           │  │
│  │  decompose ──► parallel fan-out ──► HITL_Gate ──► done   │  │
│  │                    │                                      │  │
│  │         ┌──────────┼──────────┐                          │  │
│  │         ▼          ▼          ▼                          │  │
│  │   ┌──────────┐ ┌──────────┐ ┌────────────┐              │  │
│  │   │ Flight   │ │ Hotel    │ │ Activities │              │  │
│  │   │ Subgraph │ │ Subgraph │ │ Subgraph   │              │  │
│  │   └────┬─────┘ └────┬─────┘ └─────┬──────┘              │  │
│  │        └────────────┴─────────────┘                      │  │
│  │                      ▼                                    │  │
│  │              ┌───────────────┐                            │  │
│  │              │ Budget Agent  │                            │  │
│  │              └───────────────┘                            │  │
│  └───────────────────────────────────────────────────────────┘  │
│                                                                  │
│  ┌──────────────────────┐  ┌──────────────────────────────────┐ │
│  │ AgentCore Memory     │  │ MCP Tool Servers                 │ │
│  │ (AgentCoreMemorySaver│  │  • Amadeus (flights)             │ │
│  │  + Preference_Profile│  │  • Mock hotels                   │ │
│  │  store)              │  │  • Google Places (activities)    │ │
│  └──────────────────────┘  │  • OpenWeather                   │ │
│                             │  • Exchange rates                │ │
│                             └──────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

The Supervisor decomposes the request, fans out to Flight, Hotel, and Activities subgraphs in
parallel using LangGraph's `Send` API, collects results, invokes Budget_Agent sequentially, then
hits a `interrupt_before` HITL_Gate before any booking node.

### Phase 3 — Frontend + Voice + Disruption Recovery

```
┌──────────────────────────────────────────────────────────────────┐
│  Next.js Frontend                                                 │
│  ┌──────────┐ ┌───────────┐ ┌─────┐ ┌─────────────┐            │
│  │  Chat    │ │ Itinerary │ │ Map │ │ ApprovalGate│            │
│  └──────────┘ └───────────┘ └─────┘ └─────────────┘            │
│  ┌──────────────────────────────────────────────────┐            │
│  │  VoiceInterface  (useNovaSonic hook)              │            │
│  │  Web Audio API → PCM → Audio_Proxy → Nova Sonic  │            │
│  └──────────────────────────────────────────────────┘            │
│                                                                   │
│  ┌──────────────────────────────────────────────────┐            │
│  │  Audio_Proxy  (Next.js API route)                │            │
│  │  browser ◄──── binary WS ────► Nova Sonic        │            │
│  └──────────────────────────────────────────────────┘            │
└──────────────────────────┬───────────────────────────────────────┘
                           │ WebSocket (streaming) + REST (session mgmt)
┌──────────────────────────▼───────────────────────────────────────┐
│  AgentCore Serverless Runtime                                     │
│  (Phase 2 backend + disruption recovery workflow)                 │
│  + long-term Preference_Profile learning                          │
└──────────────────────────────────────────────────────────────────┘
```

Phase 3 adds the React/Next.js frontend, the Nova Sonic voice pipeline, the disruption recovery
workflow in the Supervisor graph, and long-term preference extraction at session end.

---

## Components and Interfaces

### Backend Components

#### Supervisor Agent (`src/agents/supervisor.py`)

Responsibilities:
- Parse and decompose natural-language trip requests
- Fan out to specialist subgraphs via LangGraph `Send` API
- Merge specialist results into `Graph_State`
- Insert `interrupt_before` HITL_Gates before booking nodes
- Handle disruption recovery by re-invoking affected specialists
- Load/save `Preference_Profile` via AgentCore Memory at session boundaries
- Accepts injected `model` (default: `get_model("supervisor")`) — swap via `SUPERVISOR_MODEL_ID` env var

Conditional routing logic:
```
decompose_request
    ├── needs_flights? → Flight_Agent subgraph
    ├── needs_hotels?  → Hotel_Agent subgraph
    ├── needs_activities? → Activities_Agent subgraph
    └── (all three run in parallel via Send)
        ↓
    Budget_Agent (sequential, needs all three results)
        ↓
    HITL_Gate (interrupt_before booking_node)
        ↓
    booking_node (only reached after approval)
```

#### Flight Agent (`src/agents/flight_agent.py`)

Responsibilities:
- Query flight MCP_Server (mock in Phase 1, Amadeus in Phase 2+)
- Rank results by composite score: `0.5*price_norm + 0.3*duration_norm + 0.2*stops_norm`
- Return top 3 options with full metadata
- Handle disruption recovery: search alternatives within ±24h/48h windows
- Retry once on MCP_Server timeout (10s threshold)
- Accepts injected `model` (default: `get_model("flight")`) — swap via `FLIGHT_AGENT_MODEL_ID` env var

#### Hotel Agent (`src/agents/hotel_agent.py`)

Responsibilities:
- Query hotel MCP_Server
- Rank by `Preference_Profile` relevance when available, else price-to-rating ratio
- Filter boutique vs. chain based on profile
- Expand search radius by 5 km on empty results
- Return top 3 options with full metadata
- Accepts injected `model` (default: `get_model("hotel")`) — swap via `HOTEL_AGENT_MODEL_ID` env var

#### Activities Agent (`src/agents/activities_agent.py`)

Responsibilities:
- Generate day-by-day plan covering every trip day (≥2 slots/day)
- Filter by stated interests and `Preference_Profile` avoidance flags
- Query OpenWeather MCP_Server per day; flag outdoor activities on rain/extreme weather
- Supplement from secondary places source if primary returns insufficient results
- Accepts injected `model` (default: `get_model("activities")`) — swap via `ACTIVITIES_AGENT_MODEL_ID` env var

#### Budget Agent (`src/agents/budget_agent.py`)

Responsibilities:
- Sum flight + accommodation + activity costs
- Compare against stated budget; propose ≥2 trade-offs if over budget
- Convert all costs via exchange-rate MCP_Server; cache rates on failure
- Maintain running total as itinerary is modified during session
- Accepts injected `model` (default: `get_model("budget")`) — swap via `BUDGET_AGENT_MODEL_ID` env var

#### Graph Entry Point (`src/entrypoint.py`)

Wraps the compiled LangGraph graph with the AgentCore `@entrypoint` decorator. Handles session ID
injection, `AgentCoreMemorySaver` initialization, and `Preference_Profile` loading at session start.

#### MCP Tool Servers (`src/tools/`)

Each external API is a separate MCP server module:

| Module | API | Phase |
|--------|-----|-------|
| `flights.py` | Mock (P1) → Amadeus self-service (P2+) | 1 |
| `hotels.py` | Mock (P1) → Booking.com (P2+) | 1 |
| `places.py` | Google Places API | 2 |
| `weather.py` | OpenWeather API | 2 |
| `currency.py` | Exchange rates API | 2 |

All MCP servers validate input against a JSON Schema before calling the upstream API and return
structured errors on validation failure or network error.

#### Memory Module (`src/memory/preferences.py`)

Wraps AgentCore Memory for:
- Short-term: `AgentCoreMemorySaver` checkpointing of `Graph_State` within a session
- Long-term: `Preference_Profile` extraction at session end (accommodation type, activity
  categories, budget tier, dietary restrictions, avoided venue types)
- Read-after-write consistency guarantee via AgentCore Memory's scoped namespace per `traveler_id`

### Frontend Components (Phase 3)

#### `Chat.tsx`

- Renders full conversation history (messages, agent responses, HITL prompts)
- Sends text messages via WebSocket (`useAgent` hook)
- Renders `<Itinerary>` inline when agent response contains itinerary data
- Renders `<ApprovalGate>` and disables input when HITL_Gate is active
- Reconnects with exponential backoff (up to 5 retries) on WebSocket disconnect

#### `Itinerary.tsx`

- One card per trip day with flights, accommodation, activities in chronological order
- Re-renders on state update without full page reload (React state-driven)

#### `Map.tsx`

- Interactive map (Leaflet or Google Maps JS SDK) with markers for accommodation + activities
- Click-to-highlight: clicking a marker scrolls the corresponding Itinerary card into view

#### `ApprovalGate.tsx`

- Displays: proposed action summary, itemized cost breakdown, cancellation policy
- Three actions: Approve, Reject, Modify (inline edit form)
- Responds to voice commands from `VoiceInterface` ("approve"/"confirm" → approve,
  "reject"/"cancel" → reject)

#### `VoiceInterface.tsx` + `useNovaSonic.ts`

- Captures 16 kHz mono PCM via Web Audio API
- VAD detects speech start/stop; transmits only during speech segments
- Streams PCM to `Audio_Proxy`; plays back synthesized speech within 300 ms of first chunk
- Four visual states: idle, listening, processing, speaking
- Emits transcripts (both traveler speech and agent response) to `Chat`
- Graceful degradation when Web Audio API unavailable or mic denied

#### `Audio_Proxy` (Next.js API route)

- Relays binary WebSocket frames (PCM) from browser to Nova Sonic Bedrock streaming API
- Returns synthesized speech as binary WebSocket frames
- Parses Nova Sonic transcript events → JSON WebSocket text frames
- Authenticates with server-side AWS credentials (never exposed to browser)
- Discards malformed frames, logs error, continues without terminating connection

### Key Interfaces

#### WebSocket Protocol (Frontend ↔ AgentCore)

```
Client → Server (text frame):
{
  "type": "message",
  "session_id": "<uuid>",
  "content": "<traveler text>"
}

Client → Server (text frame, HITL response):
{
  "type": "hitl_response",
  "session_id": "<uuid>",
  "decision": "approve" | "reject" | "modify",
  "modifications": { ... }   // present only for "modify"
}

Server → Client (text frame):
{
  "type": "agent_response" | "itinerary" | "hitl_gate" | "error",
  "session_id": "<uuid>",
  "content": { ... }
}
```

#### Audio WebSocket Protocol (Browser ↔ Audio_Proxy)

```
Browser → Audio_Proxy: binary frames (16 kHz mono PCM, 20 ms chunks)
Audio_Proxy → Browser: binary frames (synthesized speech PCM)
Audio_Proxy → Browser: text frames (JSON transcript events)
  { "type": "transcript", "speaker": "user" | "agent", "text": "..." }
```

#### MCP Tool Schema (example: flight search)

```json
{
  "tool": "search_flights",
  "input": {
    "origin": "string (IATA)",
    "destination": "string (IATA)",
    "departure_date": "string (ISO 8601)",
    "return_date": "string (ISO 8601) | null",
    "adults": "integer",
    "max_results": "integer (default 10)"
  },
  "output": {
    "flights": [FlightOption],
    "search_metadata": { "source": "string", "retrieved_at": "ISO 8601" }
  },
  "error": {
    "error_type": "validation_error | network_error | rate_limit | not_found",
    "message": "string",
    "retry_after_seconds": "integer | null"
  }
}
```

---

## Data Models

### `Graph_State` (LangGraph TypedDict)

```python
from typing import TypedDict, Optional, Annotated
from langgraph.graph.message import add_messages

class Graph_State(TypedDict):
    # Session identity
    session_id: str
    traveler_id: str

    # Raw input
    raw_request: str

    # Conversation history (append-only via add_messages reducer)
    messages: Annotated[list, add_messages]

    # Assembled itinerary (None until all agents complete)
    itinerary: Optional["Itinerary"]

    # Per-agent results (keyed by agent name)
    agent_results: dict[str, dict]

    # HITL state
    hitl_status: "HITLStatus"  # pending | approved | rejected | modified

    # Loaded at session start, updated at session end
    preference_profile: Optional["PreferenceProfile"]

    # Disruption recovery context
    disruption: Optional["DisruptionContext"]

    # Error accumulator
    errors: list[str]
```

### Itinerary Pydantic Models (Phase 2+)

```python
from pydantic import BaseModel
from datetime import date, time
from decimal import Decimal

class FlightOption(BaseModel):
    airline: str
    flight_number: str
    origin: str          # IATA code
    destination: str     # IATA code
    departure_time: str  # ISO 8601 datetime
    arrival_time: str    # ISO 8601 datetime
    duration_minutes: int
    stops: int
    price_per_person: Decimal
    total_price: Decimal
    currency: str

class AccommodationOption(BaseModel):
    property_name: str
    star_rating: float
    nightly_rate: Decimal
    total_cost: Decimal
    currency: str
    check_in: date
    check_out: date
    distance_km: float   # from key activity areas
    loyalty_program: Optional[str]
    is_boutique: bool

class Activity(BaseModel):
    name: str
    category: str
    start_time: Optional[time]
    duration_minutes: int
    estimated_cost: Decimal
    currency: str
    opening_hours: str
    description: str
    location_lat: float
    location_lng: float
    is_supplemented: bool  # True if from secondary source
    weather_flagged: bool  # True if outdoor + bad weather forecast

class DayPlan(BaseModel):
    day_date: date
    flight: Optional[FlightOption]
    accommodation: AccommodationOption
    activities: list[Activity]
    weather_summary: Optional["WeatherSummary"]

class WeatherSummary(BaseModel):
    high_temp: float
    low_temp: float
    temp_unit: str   # "C" or "F"
    precipitation_probability: float
    condition: str   # "Sunny", "Rain", etc.

class Itinerary(BaseModel):
    itinerary_id: str
    traveler_id: str
    destination: str
    days: list[DayPlan]
    total_cost: Decimal
    currency: str
    budget: Decimal
    is_over_budget: bool
    trade_off_options: list["TradeOff"]

class TradeOff(BaseModel):
    description: str
    cost_saving: Decimal
    currency: str
    affected_component: str  # "flight" | "hotel" | "activity"
```

### `Preference_Profile` Schema

```python
class PreferenceProfile(BaseModel):
    traveler_id: str
    accommodation_type: list[str]      # ["boutique", "hostel", "resort", ...]
    avoided_accommodation: list[str]   # ["chain", ...]
    activity_categories: list[str]     # ["food", "history", "outdoor", ...]
    avoided_activity_types: list[str]  # ["tourist_trap", ...]
    budget_tier: str                   # "budget" | "mid" | "luxury"
    dietary_restrictions: list[str]    # ["vegetarian", "halal", ...]
    preferred_currency: str            # ISO 4217
    preferred_temp_unit: str           # "C" | "F"
    explicit_preferences: list[str]    # free-text statements from traveler
    last_updated: str                  # ISO 8601
```

### `DisruptionContext`

```python
class DisruptionContext(BaseModel):
    disruption_type: str          # "flight_cancellation" | "delay" | "hotel_issue"
    affected_flight_id: Optional[str]
    original_departure: Optional[str]
    search_window_hours: int      # starts at 24, extends to 48 if needed
    affected_activity_ids: list[str]
    recovery_itinerary: Optional[Itinerary]
```

### `HITLStatus`

```python
from enum import Enum

class HITLStatus(str, Enum):
    NOT_REACHED = "not_reached"
    PENDING     = "pending"
    APPROVED    = "approved"
    REJECTED    = "rejected"
    MODIFIED    = "modified"
    TIMED_OUT   = "timed_out"
```

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a
system — essentially, a formal statement about what the system should do. Properties serve as the
bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Supervisor decomposes any valid trip request into sub-tasks

*For any* natural-language trip request containing destination, dates, party size, and budget, the
Supervisor SHALL produce sub-tasks for all four specialist agents (Flight, Hotel, Activities,
Budget) in the resulting `Graph_State.agent_results` keys.

**Validates: Requirements 1.1**

---

### Property 2: Itinerary assembly precedes booking

*For any* execution of the Supervisor graph, the `itinerary` field of `Graph_State` SHALL be
non-None and `hitl_status` SHALL be `APPROVED` before any booking node is reached. No booking
node is reachable from a state where `hitl_status != APPROVED`.

**Validates: Requirements 1.2, 6.7**

---

### Property 3: Flight search results are ranked by composite score

*For any* flight search response containing N ≥ 3 options, the returned list SHALL be ordered in
ascending order of `0.5*price_norm + 0.3*duration_norm + 0.2*stops_norm`, where each component
is normalized to [0, 1] within the result set.

**Validates: Requirements 2.1**

---

### Property 4: Agent output schema compliance

*For any* successful invocation of Flight_Agent, Hotel_Agent, or Activities_Agent, every item in
the returned list SHALL contain all required fields as defined by the corresponding Pydantic model
(`FlightOption`, `AccommodationOption`, `Activity`). No required field SHALL be None or absent.

**Validates: Requirements 2.2, 3.4, 4.4, 20.6**

---

### Property 5: Mock tool determinism

*For any* input to the mock flight tool or mock hotel tool, invoking the tool multiple times with
the same input SHALL return byte-for-byte identical responses. The mock tools SHALL have no
side effects that affect their output.

**Validates: Requirements 2.5, 19.3, 19.4**

---

### Property 6: Hotel ranking respects Preference_Profile

*For any* hotel search result list and `Preference_Profile` that specifies boutique preference,
the top 3 returned options SHALL contain no chain hotels unless fewer than 3 boutique options
exist in the result set. When no profile is present, results SHALL be ordered by
`rating / nightly_rate` descending.

**Validates: Requirements 3.2, 3.3**

---

### Property 7: Day plan covers every trip day with minimum activity slots

*For any* trip of N days, the `Activities_Agent` output SHALL contain exactly N `DayPlan` entries,
and each `DayPlan` SHALL contain at least 2 `Activity` entries.

**Validates: Requirements 4.1**

---

### Property 8: Budget total equals sum of components

*For any* `Itinerary`, `total_cost` SHALL equal the arithmetic sum of all `FlightOption.total_price`
values plus all `AccommodationOption.total_cost` values plus all `Activity.estimated_cost` values,
after currency conversion to the traveler's preferred currency. This invariant SHALL hold after
every itinerary modification during a session.

**Validates: Requirements 5.1, 5.4**

---

### Property 9: Over-budget itinerary yields at least 2 trade-offs

*For any* `Itinerary` where `total_cost > budget`, the `trade_off_options` list SHALL contain at
least 2 `TradeOff` entries, each with a positive `cost_saving` and a non-empty `description`.

**Validates: Requirements 5.2**

---

### Property 10: HITL_Gate pauses execution and presents action summary

*For any* graph execution that reaches a HITL_Gate node, the `Graph_State.hitl_status` SHALL
transition to `PENDING` and the agent response SHALL include a non-empty action summary, itemized
cost breakdown, and cancellation policy before any booking node is executed.

**Validates: Requirements 6.2**

---

### Property 11: Modification at HITL_Gate re-invokes only affected agent

*For any* HITL_Gate modification request targeting a specific component (flight, hotel, or
activity), only the specialist agent responsible for that component SHALL be re-invoked. The other
two specialist agents' results in `Graph_State.agent_results` SHALL remain unchanged.

**Validates: Requirements 6.5**

---

### Property 12: Disruption recovery identifies all affected components

*For any* disruption report, the Supervisor SHALL load the active `Itinerary` from
`AgentCore_Memory` and the `Graph_State.disruption.affected_activity_ids` list SHALL contain the
IDs of all activities scheduled after the disrupted flight's original departure time.

**Validates: Requirements 7.1, 7.4**

---

### Property 13: Graph_State round-trip serialization

*For any* valid `Graph_State`, serializing it to JSON and deserializing it SHALL produce an
equivalent `Graph_State` where all fields compare equal. No data SHALL be lost or mutated through
the serialization round-trip.

**Validates: Requirements 11.6**

---

### Property 14: Agent results merged into shared Graph_State

*For any* specialist agent subgraph that completes successfully, the corresponding key in
`Graph_State.agent_results` SHALL be populated with the agent's output before the Supervisor
proceeds to the next node. The merge SHALL not overwrite results from other agents.

**Validates: Requirements 11.4**

---

### Property 15: MCP_Server input validation returns structured error

*For any* invocation of an MCP tool with input that fails schema validation, the MCP_Server SHALL
return a response with `error_type = "validation_error"`, a non-empty `message`, and SHALL NOT
call the upstream API.

**Validates: Requirements 10.2**

---

### Property 16: MCP_Server output conforms to defined schema on success

*For any* valid input to any MCP tool, the returned response SHALL parse successfully against the
tool's defined output Pydantic model with no validation errors.

**Validates: Requirements 10.4**

---

### Property 17: Preference_Profile read-after-write consistency

*For any* `Preference_Profile` update written to `AgentCore_Memory`, reading the profile
immediately after the write SHALL return a profile where all updated fields reflect the written
values.

**Validates: Requirements 8.7**

---

### Property 18: Preference_Profile persists across sessions

*For any* preference signal extracted at the end of session S, starting a new session S+1 for the
same `traveler_id` SHALL result in a `Graph_State.preference_profile` that contains the signals
from session S.

**Validates: Requirements 8.2, 8.3**

---

### Property 19: Audio_Proxy PCM round-trip

*For any* valid 16 kHz mono PCM audio buffer, encoding it as a binary WebSocket frame, passing it
through the `Audio_Proxy` protocol, and decoding the returned binary frame SHALL produce an audio
buffer that is equivalent to the original (same sample count, same sample values within floating-
point tolerance).

**Validates: Requirements 17.4**

---

### Property 20: Audio_Proxy transcript serialization round-trip

*For any* Nova Sonic transcript event object, serializing it to a JSON WebSocket text frame and
deserializing it SHALL produce an equivalent object with identical `speaker` and `text` fields.

**Validates: Requirements 17.3**

---

### Property 21: No cross-traveler data leakage

*For any* two distinct `traveler_id` values A and B, a session authenticated as traveler A SHALL
never receive `Graph_State`, `Itinerary`, or `Preference_Profile` data belonging to traveler B in
any agent response.

**Validates: Requirements 9.5**

---

## Error Handling

### Agent-Level Errors

| Scenario | Behavior |
|----------|----------|
| Specialist agent timeout | Supervisor marks result as unavailable, continues with available results, informs traveler which component is missing (Req 24.1) |
| MCP_Server network error | Agent retries once after 2s; on second failure returns graceful fallback message (Req 2.4, 24.3) |
| MCP_Server rate limit | MCP_Server returns `retry_after_seconds`; agent waits and retries once (Req 10.5) |
| Flight search returns 0 results | Flight_Agent returns alternatives within ±3 days (Req 2.3) |
| Hotel search returns 0 results | Hotel_Agent expands radius by 5 km (Req 3.5) |
| Activities insufficient results | Activities_Agent supplements from secondary source, flags entries (Req 4.5) |
| Exchange-rate MCP unavailable | Budget_Agent uses cached rates, displays staleness warning (Req 5.5) |
| Graph enters unexpected state | Supervisor logs state, returns error to traveler, resets to initial planning state (Req 24.5) |

### HITL Errors

| Scenario | Behavior |
|----------|----------|
| HITL_Gate timeout (30 min) | Platform saves `Graph_State` to `AgentCore_Memory`, notifies traveler session is paused (Req 6.6) |
| Ambiguous voice HITL response | Platform asks traveler to confirm intent before proceeding (Req 18.4) |

### Memory Errors

| Scenario | Behavior |
|----------|----------|
| `AgentCore_Memory` unavailable at session start | Platform proceeds without personalization, notifies traveler (Req 8.6) |
| `AgentCore_Memory` unavailable during session | Platform continues with in-memory state; warns traveler that session may not be resumable |

### Frontend Errors

| Scenario | Behavior |
|----------|----------|
| WebSocket disconnect | Chat component displays reconnection indicator, retries with exponential backoff up to 5 times (Req 13.6) |
| AgentCore 5xx error | Frontend displays user-friendly error, offers retry option (Req 24.2) |
| Web Audio API unavailable / mic denied | VoiceInterface hides voice controls, displays degradation message, text input remains functional (Req 16.8) |
| Malformed Audio_Proxy WebSocket frame | Audio_Proxy discards frame, logs error, continues without terminating connection (Req 17.5) |

### Error Classification

The platform distinguishes two error classes (Req 24.4):
- **User errors** (invalid input, unsupported destination, contradictory dates): returned as
  descriptive messages prompting the traveler to clarify
- **System errors** (API failures, timeouts, runtime errors): returned as generic user-friendly
  messages; full details logged server-side with `session_id` and stack trace

---

## Testing Strategy

### Dual Testing Approach

Both unit tests and property-based tests are required. They are complementary:
- **Unit tests** verify specific examples, integration points, and error conditions
- **Property-based tests** verify universal properties across randomly generated inputs

### Property-Based Testing

**Library:** `hypothesis` (Python) for backend; `fast-check` (TypeScript) for frontend

**Configuration:** Each property test runs a minimum of 100 iterations (`@settings(max_examples=100)`).

Each property test MUST be tagged with a comment referencing the design property:
```python
# Feature: agentic-travel-planner, Property 3: Flight search results are ranked by composite score
@given(flight_search_results())
@settings(max_examples=100)
def test_flight_ranking(results):
    ...
```

**Property test mapping:**

| Design Property | Test file | Generator needed |
|-----------------|-----------|-----------------|
| P1: Supervisor decomposes request | `tests/test_supervisor.py` | `st.builds(TripRequest, ...)` |
| P2: Itinerary precedes booking | `tests/test_graph.py` | `st.builds(Graph_State, ...)` |
| P3: Flight ranking by composite score | `tests/test_flight_agent.py` | `st.lists(flight_option())` |
| P4: Agent output schema compliance | `tests/test_agents.py` | `st.builds(SearchParams, ...)` |
| P5: Mock tool determinism | `tests/test_tools.py` | `st.builds(FlightSearchInput, ...)` |
| P6: Hotel ranking respects profile | `tests/test_hotel_agent.py` | `st.builds(PreferenceProfile, ...)` |
| P7: Day plan covers every trip day | `tests/test_activities_agent.py` | `st.integers(min_value=1, max_value=14)` |
| P8: Budget total equals sum | `tests/test_budget_agent.py` | `st.builds(Itinerary, ...)` |
| P9: Over-budget yields trade-offs | `tests/test_budget_agent.py` | `st.builds(Itinerary, ...)` |
| P10: HITL_Gate pauses execution | `tests/test_hitl.py` | `st.builds(Graph_State, ...)` |
| P11: Modification re-invokes only affected agent | `tests/test_hitl.py` | `st.sampled_from(["flight","hotel","activity"])` |
| P12: Disruption identifies affected components | `tests/test_disruption.py` | `st.builds(DisruptionContext, ...)` |
| P13: Graph_State round-trip serialization | `tests/test_state.py` | `st.builds(Graph_State, ...)` |
| P14: Agent results merged into state | `tests/test_supervisor.py` | `st.builds(AgentResult, ...)` |
| P15: MCP input validation returns structured error | `tests/test_mcp_servers.py` | `st.binary()` (invalid inputs) |
| P16: MCP output conforms to schema | `tests/test_mcp_servers.py` | `st.builds(ValidToolInput, ...)` |
| P17: Preference_Profile read-after-write | `tests/test_memory.py` | `st.builds(PreferenceProfile, ...)` |
| P18: Preference_Profile persists across sessions | `tests/test_memory.py` | `st.builds(SessionSignals, ...)` |
| P19: Audio_Proxy PCM round-trip | `tests/test_audio_proxy.py` | `st.binary(min_size=320)` (PCM frames) |
| P20: Transcript serialization round-trip | `tests/test_audio_proxy.py` | `st.builds(TranscriptEvent, ...)` |
| P21: No cross-traveler data leakage | `tests/test_isolation.py` | `st.builds(TravelerPair, ...)` |
| P22: Model substitution does not change output schema | `tests/test_model_config.py` | `st.sampled_from(VALID_MODEL_IDS)` |

### Unit Tests

Unit tests focus on:
- **Specific examples**: happy-path trip planning, disruption recovery scenario, preference learning
- **Edge cases**: empty flight results → alternative dates, hotel radius expansion, activities
  supplementation, exchange-rate cache fallback, HITL timeout state save
- **Error conditions**: MCP_Server timeout retry, graph unexpected state reset, malformed
  Audio_Proxy frame discard
- **Integration points**: `@entrypoint` decorator compatibility, `AgentCoreMemorySaver`
  initialization, WebSocket message routing

**Phase 1 test suite** (`tests/test_graph.py`) MUST run without live API credentials by using
mock MCP_Server implementations injected via dependency injection.

### Frontend Testing

- **Unit tests** (Jest + React Testing Library): component rendering, ApprovalGate approve/reject
  actions, Chat WebSocket reconnection logic, VoiceInterface state transitions
- **Property tests** (fast-check): `useNovaSonic` hook state machine transitions, Itinerary
  component rendering with randomly generated itinerary data
- **Integration tests** (Playwright): full planning flow, voice HITL confirmation, disruption
  recovery UI

### Test Execution

```bash
# Backend (single run, no watch mode)
pytest tests/ --tb=short

# Backend property tests only
pytest tests/ -m property --tb=short

# Frontend
npm test -- --run
```
