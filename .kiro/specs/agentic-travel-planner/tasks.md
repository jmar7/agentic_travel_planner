# Implementation Plan: Agentic Travel Planner

## Overview

Three-phase incremental build: Phase 1 establishes the LangGraph + AgentCore walking skeleton with
mock tools and a CLI; Phase 2 adds multi-agent parallel execution, HITL gates, memory, and the
Amadeus API; Phase 3 delivers the React/Next.js frontend, Nova Sonic voice pipeline, disruption
recovery, and serverless deployment.

All Python agents use dependency-injected models via `get_model()`. All property-based tests use
`hypothesis` (backend) or `fast-check` (frontend). Tasks marked `*` are optional and can be
skipped for a faster MVP.

---

## Phase 1: Walking Skeleton

### Tasks

- [x] 1. Scaffold project structure and tooling
  - Create directory layout: `src/agents/`, `src/tools/`, `src/config/`, `src/memory/`,
    `tests/`, `frontend/`, `agentcore/`
  - Add `pyproject.toml` (or `requirements.txt`) with: `langgraph`, `langchain-aws`,
    `langchain-core`, `pydantic`, `hypothesis`, `pytest`, `boto3`
  - Add `.env.example` listing all required environment variables
  - _Requirements: 19.6, 12.4_

- [x] 2. Implement `Graph_State` TypedDict and core Pydantic models
  - Write `src/state.py` with `Graph_State`, `HITLStatus` enum, and stub `Itinerary` type
  - Write `src/models/itinerary.py` with `FlightOption`, `AccommodationOption`, `Activity`,
    `DayPlan`, `Itinerary`, `TradeOff`, `WeatherSummary` Pydantic models
  - Write `src/models/preferences.py` with `PreferenceProfile` and `DisruptionContext`
  - _Requirements: 11.1, 19.6_

  - [ ]* 2.1 Write property test for Graph_State round-trip serialization
    - **Property 13: Graph_State round-trip serialization**
    - **Validates: Requirements 11.6**

- [x] 3. Implement model configuration layer
  - Write `src/config/models.py` with `MODEL_IDS`, `DEFAULTS`, and `get_model()` using
    `lru_cache` and `ChatBedrockConverse`
  - Write `agentcore/agent_config.yaml` with `models:` stanza using env-var substitution
    defaults for all five agents
  - _Requirements: 12.4, 11 (extensibility)_

  - [ ]* 3.1 Write property test for model substitution output schema compliance
    - **Property 22: Model substitution does not change agent output schema**
    - **Validates: Requirements 11 (extensibility)**

- [x] 4. Implement mock MCP tool servers
  - Write `src/tools/flights.py` — `MockFlightMCPServer` returning deterministic hardcoded
    `FlightOption` list; validate input against JSON schema before returning
  - Write `src/tools/hotels.py` — `MockHotelMCPServer` returning deterministic hardcoded
    `AccommodationOption` list; validate input against JSON schema
  - Both tools must exercise the full ranking and formatting logic used by real agents
  - _Requirements: 19.3, 19.4, 10.2, 10.3_

  - [ ]* 4.1 Write property test for mock tool determinism
    - **Property 5: Mock tool determinism**
    - **Validates: Requirements 2.5, 19.3, 19.4**

  - [ ]* 4.2 Write property test for MCP input validation structured error
    - **Property 15: MCP_Server input validation returns structured error**
    - **Validates: Requirements 10.2**


- [-] 5. Implement Phase 1 Supervisor agent and LangGraph graph
  - Write `src/agents/supervisor.py` — single-node LangGraph state graph; accepts injected
    `model` via `get_model("supervisor")`; calls mock flight and hotel tools; assembles a
    combined response into `Graph_State`
  - Write `src/graph.py` — compile the graph and expose it for inspection/visualization
  - Write `src/entrypoint.py` — wrap compiled graph with AgentCore `@entrypoint` decorator;
    inject `session_id`
  - _Requirements: 19.1, 19.2, 11.2, 11.5, 12.1_

  - [ ]* 5.1 Write property test for Supervisor request decomposition
    - **Property 1: Supervisor decomposes any valid trip request into sub-tasks**
    - **Validates: Requirements 1.1**

- [~] 6. Write Phase 1 test suite (no live credentials required)
  - Write `tests/test_graph.py` — unit tests for graph definition, tool invocation, and state
    transitions using injected mock MCP servers
  - Verify `@entrypoint` decorator compatibility and that the graph can be compiled and
    visualized without running the full system
  - _Requirements: 19.5, 11.5_

- [~] 7. Phase 1 checkpoint — validate walking skeleton end-to-end
  - Ensure all Phase 1 tests pass: `pytest tests/ --tb=short`
  - Verify `agentcore launch --local` starts the local runtime on the configured port
  - Verify a CLI trip planning request returns a combined mock flight + hotel response
  - Ensure all tests pass, ask the user if questions arise.
  - _Requirements: 19.1, 19.2, 12.2_

---

## Phase 2: Multi-Agent + HITL + Memory

- [ ] 8. Implement specialist agent subgraphs
  - Write `src/agents/flight_agent.py` — `FlightAgent` class with injected model; composite
    ranking `0.5*price_norm + 0.3*duration_norm + 0.2*stops_norm`; retry once on 10s timeout;
    alternative date window (±3 days) on empty results
  - Write `src/agents/hotel_agent.py` — `HotelAgent` with injected model; rank by
    `Preference_Profile` relevance or `rating/nightly_rate`; boutique filter; 5 km radius
    expansion on empty results
  - Write `src/agents/activities_agent.py` — `ActivitiesAgent` with injected model; day-by-day
    plan (≥2 slots/day); interest + avoidance filters; secondary source supplementation
  - Write `src/agents/budget_agent.py` — `BudgetAgent` with injected model; sum costs; ≥2
    trade-offs when over budget; exchange-rate conversion with cache fallback
  - _Requirements: 2.1–2.5, 3.1–3.5, 4.1–4.5, 5.1–5.5_

  - [ ]* 8.1 Write property test for flight ranking by composite score
    - **Property 3: Flight search results are ranked by composite score**
    - **Validates: Requirements 2.1**

  - [ ]* 8.2 Write property test for agent output schema compliance
    - **Property 4: Agent output schema compliance**
    - **Validates: Requirements 2.2, 3.4, 4.4**

  - [ ]* 8.3 Write property test for hotel ranking respects Preference_Profile
    - **Property 6: Hotel ranking respects Preference_Profile**
    - **Validates: Requirements 3.2, 3.3**

  - [ ]* 8.4 Write property test for day plan coverage
    - **Property 7: Day plan covers every trip day with minimum activity slots**
    - **Validates: Requirements 4.1**

  - [ ]* 8.5 Write property test for budget total equals sum of components
    - **Property 8: Budget total equals sum of components**
    - **Validates: Requirements 5.1, 5.4**

  - [ ]* 8.6 Write property test for over-budget trade-offs
    - **Property 9: Over-budget itinerary yields at least 2 trade-offs**
    - **Validates: Requirements 5.2**

- [ ] 9. Upgrade Supervisor to multi-agent parallel fan-out
  - Refactor `src/agents/supervisor.py` to use LangGraph `Send` API for parallel execution of
    `FlightAgent`, `HotelAgent`, and `ActivitiesAgent`; invoke `BudgetAgent` sequentially after
    all three complete
  - Implement conditional routing edges: `needs_flights`, `needs_hotels`, `needs_activities`
  - Implement result merging: each specialist result written to `Graph_State.agent_results`
    without overwriting other agents' results
  - Handle missing parameter clarification (single clarifying question) and ambiguous/
    contradictory request error messages
  - _Requirements: 1.1, 1.3, 1.5, 11.2, 11.3, 11.4, 20.1, 20.2_

  - [ ]* 9.1 Write property test for agent results merged into shared Graph_State
    - **Property 14: Agent results merged into shared Graph_State**
    - **Validates: Requirements 11.4**

- [ ] 10. Implement HITL gate via `interrupt_before`
  - Add `interrupt_before` checkpoint in `src/graph.py` before every booking node
  - Implement HITL state transitions in `Graph_State.hitl_status`:
    `NOT_REACHED → PENDING → APPROVED | REJECTED | MODIFIED`
  - On `APPROVED`: resume graph execution and proceed to booking node
  - On `REJECTED`: return to planning state, prompt traveler for changes
  - On `MODIFIED`: re-invoke only the affected specialist agent; leave other agents' results
    unchanged in `Graph_State.agent_results`
  - Implement 30-minute timeout: save `Graph_State` to memory and notify traveler
  - _Requirements: 6.1–6.7, 20.3_

  - [ ]* 10.1 Write property test for HITL_Gate pauses execution
    - **Property 10: HITL_Gate pauses execution and presents action summary**
    - **Validates: Requirements 6.2**

  - [ ]* 10.2 Write property test for modification re-invokes only affected agent
    - **Property 11: Modification at HITL_Gate re-invokes only affected agent**
    - **Validates: Requirements 6.5**

  - [ ]* 10.3 Write property test for itinerary assembly precedes booking
    - **Property 2: Itinerary assembly precedes booking**
    - **Validates: Requirements 1.2, 6.7**


- [ ] 11. Implement AgentCore Memory integration
  - Write `src/memory/preferences.py` — wrap `AgentCoreMemorySaver` for short-term
    `Graph_State` checkpointing; implement `Preference_Profile` extraction at session end
    (accommodation type, activity categories, budget tier, dietary restrictions, avoided venues)
  - Update `src/entrypoint.py` to initialize `AgentCoreMemorySaver`, load `Preference_Profile`
    at session start, and save preference signals at session end
  - Handle `AgentCore_Memory` unavailable at session start: proceed without personalization,
    notify traveler
  - _Requirements: 8.1–8.7, 20.4_

  - [ ]* 11.1 Write property test for Preference_Profile read-after-write consistency
    - **Property 17: Preference_Profile read-after-write consistency**
    - **Validates: Requirements 8.7**

  - [ ]* 11.2 Write property test for Preference_Profile persists across sessions
    - **Property 18: Preference_Profile persists across sessions**
    - **Validates: Requirements 8.2, 8.3**

- [ ] 12. Integrate Amadeus self-service API (real flight data)
  - Update `src/tools/flights.py` to add `AmadeusFlightMCPServer` alongside the mock; select
    implementation via config flag in `agent_config.yaml`
  - Implement input schema validation, structured error responses (`validation_error`,
    `network_error`, `rate_limit`, `not_found`), and `retry_after_seconds`
  - Add structured logging for every MCP invocation: tool name, session_id, status, latency
    (PII-redacted)
  - _Requirements: 10.1–10.6, 20.5, 22.2_

  - [ ]* 12.1 Write property test for MCP output conforms to schema on success
    - **Property 16: MCP_Server output conforms to defined schema on success**
    - **Validates: Requirements 10.4**

- [ ] 13. Add remaining MCP tool servers (Phase 2 APIs)
  - Write `src/tools/places.py` — Google Places MCP server with interest/avoidance filters and
    secondary source fallback
  - Write `src/tools/weather.py` — OpenWeather MCP server; handle >10-day forecast unavailability
  - Write `src/tools/currency.py` — exchange-rate MCP server with in-memory cache fallback and
    staleness warning
  - All servers: input schema validation, structured errors, logging
  - _Requirements: 4.2, 4.3, 4.5, 5.3, 5.5, 10.1, 23.1–23.4_

- [ ] 14. Implement session isolation and identity scoping
  - Update `src/entrypoint.py` to scope all `AgentCore_Memory` reads/writes by `traveler_id`
  - Ensure `Graph_State` and `Preference_Profile` are never accessible across different
    `traveler_id` values
  - Add structured logging for unauthorized access attempts
  - _Requirements: 9.1–9.5_

  - [ ]* 14.1 Write property test for no cross-traveler data leakage
    - **Property 21: No cross-traveler data leakage**
    - **Validates: Requirements 9.5**

- [ ] 15. Add observability and structured logging
  - Emit structured log entry per agent node execution: agent name, session_id, input/output
    state hash, duration
  - Emit structured log entry per MCP tool call: tool name, session_id, status, latency
  - Log unhandled exceptions with stack trace, session_id, agent name before returning error
  - Ensure no PII in any log entry; propagate trace context across node boundaries
  - _Requirements: 22.1–22.5_

- [ ] 16. Phase 2 checkpoint — validate multi-agent system
  - Ensure all Phase 2 tests pass: `pytest tests/ --tb=short`
  - Verify parallel fan-out executes Flight, Hotel, and Activities agents concurrently
  - Verify HITL gate pauses and resumes correctly with approve/reject/modify flows
  - Verify `Graph_State` persists across process restarts via `AgentCoreMemorySaver`
  - Ensure all tests pass, ask the user if questions arise.
  - _Requirements: 20.1–20.6_

---

## Phase 3: Frontend + Voice + Disruption Recovery

- [ ] 17. Scaffold Next.js frontend project
  - Initialize Next.js app in `frontend/` with TypeScript, Tailwind CSS, and ESLint
  - Add dependencies: `fast-check` (property tests), `jest`, `@testing-library/react`,
    `leaflet` or Google Maps JS SDK, `playwright`
  - Configure WebSocket client utility (`src/lib/agentSocket.ts`) with exponential backoff
    reconnection (up to 5 retries)
  - _Requirements: 13.1, 13.6, 21.1, 21.5_

- [ ] 18. Implement Chat component
  - Write `frontend/src/components/Chat.tsx` — renders full conversation history (messages,
    agent responses, HITL prompts); sends text via WebSocket (`useAgent` hook); shows loading
    indicator; renders `<Itinerary>` inline on itinerary responses; renders `<ApprovalGate>`
    and disables input when HITL gate is active; reconnects with exponential backoff on
    WebSocket disconnect
  - _Requirements: 13.1–13.6_

  - [ ]* 18.1 Write unit tests for Chat component
    - Test WebSocket reconnection logic, HITL gate input disabling, itinerary inline rendering
    - _Requirements: 13.2, 13.5, 13.6_

- [ ] 19. Implement Itinerary and Map components
  - Write `frontend/src/components/Itinerary.tsx` — one card per day with flights,
    accommodation, activities in chronological order; re-renders on state update without full
    page reload; displays all required fields per card type
  - Write `frontend/src/components/Map.tsx` — interactive map with markers for accommodation
    and activities; click-to-highlight scrolls corresponding Itinerary card into view
  - _Requirements: 14.1–14.7_

  - [ ]* 19.1 Write property test for Itinerary rendering with random itinerary data
    - Use `fast-check` to generate random `Itinerary` objects and verify all day cards render
      without errors and display required fields
    - _Requirements: 14.1–14.4_


- [ ] 20. Implement ApprovalGate component
  - Write `frontend/src/components/ApprovalGate.tsx` — displays proposed action summary,
    itemized cost breakdown, cancellation policy; Approve / Reject / Modify actions; Modify
    opens inline edit form for dates, class, property; sends approval/rejection signal via
    WebSocket; prevents new messages while gate is active; responds to voice commands from
    `VoiceInterface` ("approve"/"confirm" → approve, "reject"/"cancel" → reject)
  - _Requirements: 15.1–15.6_

  - [ ]* 20.1 Write unit tests for ApprovalGate component
    - Test approve/reject/modify flows, voice command triggers, input blocking
    - _Requirements: 15.1–15.6_

- [ ] 21. Implement `useNovaSonic` hook and VoiceInterface component
  - Write `frontend/src/hooks/useNovaSonic.ts` — encapsulates Nova Sonic streaming state;
    exposes `isListening`, `isProcessing`, `isSpeaking`, `transcript`, `startListening()`,
    `stopListening()`; captures 16 kHz mono PCM via Web Audio API; implements VAD; streams
    PCM to `Audio_Proxy`; begins audio playback within 300 ms of first chunk; emits transcripts
    (traveler + agent) to Chat
  - Write `frontend/src/components/VoiceInterface.tsx` — four visual states: idle, listening,
    processing, speaking; real-time audio level visualization in listening state; graceful
    degradation when Web Audio API unavailable or mic denied
  - _Requirements: 16.1–16.10, 21.6_

  - [ ]* 21.1 Write property test for useNovaSonic hook state machine transitions
    - Use `fast-check` to generate sequences of events and verify valid state transitions
      (idle → listening → processing → speaking → idle)
    - _Requirements: 16.5_

  - [ ]* 21.2 Write unit tests for VoiceInterface component
    - Test all four visual states, graceful degradation, audio level visualization
    - _Requirements: 16.5, 16.8, 16.10_

- [ ] 22. Implement Audio_Proxy Next.js API route
  - Write `frontend/src/app/api/audio-proxy/route.ts` — relays binary WebSocket frames (PCM)
    from browser to Nova Sonic Bedrock streaming API; returns synthesized speech as binary
    frames; parses Nova Sonic transcript events into JSON text frames; authenticates with
    server-side AWS credentials (never exposed to browser); discards malformed frames, logs
    error, continues without terminating connection
  - _Requirements: 16.2, 16.9, 17.1–17.5_

  - [ ]* 22.1 Write property test for Audio_Proxy PCM round-trip
    - **Property 19: Audio_Proxy PCM round-trip**
    - **Validates: Requirements 17.4**

  - [ ]* 22.2 Write property test for transcript serialization round-trip
    - **Property 20: Audio_Proxy transcript serialization round-trip**
    - **Validates: Requirements 17.3**

- [ ] 23. Implement voice-driven HITL confirmations
  - Update `VoiceInterface.tsx` and `ApprovalGate.tsx` to recognize spoken approval phrases
    ("yes", "approve", "confirm", "go ahead") and rejection phrases ("no", "reject", "cancel",
    "change it") when a HITL gate is active
  - Implement ambiguous-response handling: ask traveler to confirm intent before proceeding
  - Update `ApprovalGate` visual state within 500 ms of voice decision
  - _Requirements: 18.1–18.4_

- [ ] 24. Implement disruption recovery workflow
  - Add `disruption_recovery` subgraph to `src/agents/supervisor.py`: detect disruption report,
    load active `Itinerary` from `AgentCore_Memory`, identify all affected components
    (flights, hotel date adjustment if arrival shifts >3h, activities after disrupted departure)
  - `FlightAgent`: search alternatives within ±24h; extend to ±48h if none found; notify
    traveler of extended window
  - `HotelAgent`: check date adjustment need on >3h arrival shift
  - `ActivitiesAgent`: reschedule affected activities to available slots
  - Present complete revised Itinerary via HITL gate before any rebooking
  - _Requirements: 7.1–7.7, 21.2_

  - [ ]* 24.1 Write property test for disruption recovery identifies all affected components
    - **Property 12: Disruption recovery identifies all affected components**
    - **Validates: Requirements 7.1, 7.4**

- [ ] 25. Implement long-term preference learning
  - Update `src/memory/preferences.py` to extract preference signals at session end: accepted
    hotel type, rejected activity categories, explicit preference statements
  - Immediately update `Preference_Profile` on explicit traveler preference statements and
    confirm the update to the traveler
  - Ensure new sessions load updated profile and inject into initial `Graph_State`
  - _Requirements: 8.2, 8.3, 8.5, 21.3_

- [ ] 26. Configure AgentCore serverless deployment
  - Finalize `agentcore/agent_config.yaml` with all required env vars, MCP server endpoints,
    memory configuration, identity settings, and model stanza
  - Verify `@entrypoint` decorator is compatible with AgentCore serverless runtime interface
  - Add startup warning when a required MCP server is unreachable (log + continue with degraded
    tool availability)
  - _Requirements: 12.1–12.5, 21.4_

- [ ] 27. Write frontend integration and Playwright tests
  - Write Playwright tests for: full planning flow (text), voice HITL confirmation, disruption
    recovery UI, WebSocket reconnection
  - _Requirements: 13.1–13.6, 15.1–15.6, 18.1–18.4, 21.5_

- [ ] 28. Final checkpoint — full end-to-end validation
  - Ensure all backend tests pass: `pytest tests/ --tb=short`
  - Ensure all frontend tests pass: `npm test -- --run`
  - Verify disruption recovery flow assembles revised itinerary within 60 seconds
  - Verify voice HITL approval/rejection updates ApprovalGate within 500 ms
  - Verify serverless deployment config is valid and `agentcore launch --local` starts cleanly
  - Ensure all tests pass, ask the user if questions arise.
  - _Requirements: 7.7, 18.3, 21.4_

---

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP
- Each task references specific requirements for traceability
- Property tests use `hypothesis` (backend) and `fast-check` (frontend) with `max_examples=100`
- Each property test must include a comment: `# Feature: agentic-travel-planner, Property N: ...`
- Mock MCP servers are injected via dependency injection — no live credentials needed for Phase 1/2 tests
- Model IDs are never hardcoded; always use `get_model(agent_name)` or the injected `model` parameter
