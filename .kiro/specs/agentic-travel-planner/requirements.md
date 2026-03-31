# Requirements Document

## Introduction

The Agentic Travel Planner is a full-stack AI-powered platform that enables travelers to plan, book,
and recover from travel disruptions through a conversational multi-agent system. The platform
addresses four core pain points identified by McKinsey research: fragmented end-to-end planning,
stressful disruption recovery, generic personalization, and the trust deficit that prevents travelers
from delegating to AI.

The system is built on a LangGraph multi-agent backend deployed on Amazon Bedrock AgentCore, with a
React/Next.js frontend offering both text and voice interaction via Amazon Nova Sonic. Human-in-the-
loop (HITL) approval gates are mandatory before any booking action, reflecting the reality that only
2% of travelers trust full AI autonomy.

The platform is delivered in three prototype phases: a walking skeleton (single agent, CLI), a
multi-agent system with HITL and memory, and a full frontend with voice and disruption recovery.

---

## Glossary

- **Platform**: The Agentic Travel Planner system as a whole.
- **Traveler**: An end user who interacts with the Platform to plan or manage travel.
- **Developer**: An engineer who builds, extends, or deploys the Platform.
- **Supervisor**: The LangGraph orchestrator agent that decomposes requests and routes to specialist agents.
- **Flight_Agent**: The specialist agent responsible for flight search, comparison, and rebooking.
- **Hotel_Agent**: The specialist agent responsible for accommodation search and loyalty matching.
- **Activities_Agent**: The specialist agent responsible for local experiences, restaurants, and day plans.
- **Budget_Agent**: The specialist agent responsible for spend tracking, currency conversion, and trade-off suggestions.
- **MCP_Server**: A Model Context Protocol server that wraps an external API as a standardized tool.
- **AgentCore**: Amazon Bedrock AgentCore, the serverless runtime that hosts the agent graph.
- **AgentCore_Memory**: The AgentCore-managed memory store for short-term conversation state and long-term preferences.
- **AgentCoreMemorySaver**: The LangGraph checkpointer backed by AgentCore_Memory for graph state persistence.
- **HITL_Gate**: A human-in-the-loop checkpoint implemented via LangGraph `interrupt_before` that pauses execution until the Traveler approves or rejects a proposed action.
- **Itinerary**: A structured day-by-day travel plan containing flights, accommodation, and activities.
- **Session**: A single continuous interaction between a Traveler and the Platform, identified by a unique session ID.
- **Nova_Sonic**: Amazon Nova Sonic, the bidirectional speech-to-speech model used for voice interaction.
- **VoiceInterface**: The frontend React component that captures microphone input, streams audio to Nova_Sonic, and plays back synthesized speech.
- **ApprovalGate**: The frontend React component that presents a HITL_Gate decision to the Traveler.
- **VAD**: Voice Activity Detection — the mechanism that detects when the Traveler starts and stops speaking.
- **PCM**: Pulse-Code Modulation audio format at 16 kHz mono used for Nova_Sonic input.
- **Audio_Proxy**: The Next.js API route that relays audio streams between the browser and Nova_Sonic, keeping AWS credentials off the client.
- **Disruption**: An unexpected travel event such as a flight cancellation or significant delay that requires itinerary adjustment.
- **Preference_Profile**: The long-term record of a Traveler's inferred preferences stored in AgentCore_Memory.
- **Graph_State**: The LangGraph TypedDict that carries all inter-agent data within a single Session.


---

## Requirements

### Requirement 1: Conversational Trip Planning

**User Story:** As a Traveler, I want to describe a trip in natural language, so that the Platform
can produce a complete Itinerary without me visiting multiple booking sites.

#### Acceptance Criteria

1. WHEN a Traveler submits a natural-language trip request containing destination, dates, party size,
   and budget, THE Supervisor SHALL decompose the request into parallel sub-tasks for Flight_Agent,
   Hotel_Agent, Activities_Agent, and Budget_Agent.
2. WHEN all specialist agents have returned results, THE Supervisor SHALL assemble a complete
   Itinerary and present it to the Traveler before any booking action is taken.
3. WHEN the Traveler requests a trip with an unspecified parameter (e.g., no budget stated), THE
   Supervisor SHALL ask a single clarifying question to resolve the missing parameter before
   proceeding.
4. THE Platform SHALL complete Itinerary assembly and present it to the Traveler within 30 seconds
   of the initial request under normal network conditions.
5. IF the Traveler's request is ambiguous or contradictory (e.g., dates conflict), THEN THE
   Supervisor SHALL return a descriptive error message explaining the conflict and prompt the
   Traveler to clarify.

---

### Requirement 2: Flight Search and Comparison

**User Story:** As a Traveler, I want to see ranked flight options with price, duration, and stops,
so that I can make an informed choice.

#### Acceptance Criteria

1. WHEN the Supervisor delegates a flight search task, THE Flight_Agent SHALL query the configured
   flight MCP_Server and return at least 3 flight options ranked by a composite score of price,
   duration, and number of stops.
2. THE Flight_Agent SHALL include for each option: airline, departure and arrival times, total
   duration, number of stops, price per person, and total price for the party.
3. WHEN no flights are found for the requested dates and route, THE Flight_Agent SHALL return
   alternative date windows within ±3 days and notify the Supervisor.
4. IF the flight MCP_Server returns an error or times out after 10 seconds, THEN THE Flight_Agent
   SHALL retry once and, if the retry fails, return a graceful fallback message to the Supervisor.
5. WHERE mock flight data is configured (Phase 1), THE Flight_Agent SHALL return deterministic
   hardcoded responses that exercise the full ranking and presentation logic.

---

### Requirement 3: Hotel Search and Preference Matching

**User Story:** As a Traveler, I want hotel recommendations that match my stated and learned
preferences, so that I don't have to filter through irrelevant options.

#### Acceptance Criteria

1. WHEN the Supervisor delegates a hotel search task, THE Hotel_Agent SHALL query the configured
   hotel MCP_Server and return at least 3 accommodation options.
2. THE Hotel_Agent SHALL rank results by relevance to the Traveler's Preference_Profile when one
   exists, and by price-to-rating ratio when no profile is available.
3. WHEN the Traveler's Preference_Profile indicates a preference for boutique hotels, THE
   Hotel_Agent SHALL exclude chain hotels from the top 3 results unless no boutique options exist
   in the destination.
4. THE Hotel_Agent SHALL include for each option: property name, star rating, nightly rate, total
   cost for the stay, distance from key activity areas, and loyalty program compatibility.
5. IF the hotel MCP_Server returns no results for the requested location and dates, THEN THE
   Hotel_Agent SHALL expand the search radius by 5 km and notify the Supervisor of the adjustment.

---

### Requirement 4: Activities and Day-Plan Generation

**User Story:** As a Traveler, I want a day-by-day activity plan tailored to my interests, so that
I don't waste time researching what to do.

#### Acceptance Criteria

1. WHEN the Supervisor delegates an activities task, THE Activities_Agent SHALL generate a
   day-by-day plan covering every day of the trip, with at least 2 activity slots per day.
2. THE Activities_Agent SHALL incorporate the Traveler's stated interests (e.g., "food and
   history") as primary filters when querying the Google Places MCP_Server.
3. WHEN the Traveler's Preference_Profile indicates avoidance of tourist traps, THE
   Activities_Agent SHALL exclude venues with a tourist-trap flag or a local-authenticity score
   below the configured threshold.
4. THE Activities_Agent SHALL include for each activity: name, category, estimated duration,
   estimated cost, opening hours, and a brief description.
5. IF the Google Places MCP_Server returns fewer results than required to fill the day plan, THEN
   THE Activities_Agent SHALL supplement with results from the secondary places MCP_Server and
   flag supplemented entries in the Itinerary.

---

### Requirement 5: Budget Optimization

**User Story:** As a Traveler, I want the Platform to track my total trip cost and suggest trade-
offs when I'm over budget, so that I can stay within my spending limit.

#### Acceptance Criteria

1. WHEN the Supervisor assembles an Itinerary, THE Budget_Agent SHALL calculate the total estimated
   cost by summing flight, accommodation, and activity costs, and compare it against the Traveler's
   stated budget.
2. WHEN the total estimated cost exceeds the Traveler's budget, THE Budget_Agent SHALL propose at
   least 2 specific trade-off options (e.g., economy vs. business class, 3-star vs. 4-star hotel)
   with the cost saving for each.
3. THE Budget_Agent SHALL convert all costs to the Traveler's preferred currency using the
   configured exchange-rate MCP_Server, and display both the original and converted amounts.
4. WHILE a Session is active, THE Budget_Agent SHALL maintain a running total that updates whenever
   the Traveler modifies the Itinerary.
5. IF the exchange-rate MCP_Server is unavailable, THEN THE Budget_Agent SHALL use the most
   recently cached exchange rates and display a warning indicating the rates may be stale.


---

### Requirement 6: Human-in-the-Loop Approval Gates

**User Story:** As a Traveler, I want to review and approve every booking action before it is
executed, so that I remain in control and no charges are made without my consent.

#### Acceptance Criteria

1. THE Supervisor SHALL insert a HITL_Gate via `interrupt_before` before every node that issues a
   booking, payment, or reservation action.
2. WHEN a HITL_Gate is reached, THE Platform SHALL pause graph execution and present the proposed
   action to the Traveler with a summary of what will be booked, the total cost, and cancellation
   policy.
3. WHEN the Traveler approves a HITL_Gate, THE Supervisor SHALL resume graph execution and proceed
   with the booking action.
4. WHEN the Traveler rejects a HITL_Gate, THE Supervisor SHALL return to the planning state and
   prompt the Traveler to specify what should change.
5. WHEN the Traveler requests modifications at a HITL_Gate (e.g., "change the hotel"), THE
   Supervisor SHALL re-invoke the relevant specialist agent with the updated constraints and
   present a revised proposal without re-running unaffected agents.
6. IF a HITL_Gate receives no response from the Traveler within 30 minutes, THEN THE Platform
   SHALL save the Graph_State to AgentCore_Memory and notify the Traveler that the Session has
   been paused and can be resumed.
7. THE Platform SHALL never execute a booking, payment, or reservation action without a preceding
   explicit Traveler approval at a HITL_Gate.

---

### Requirement 7: Disruption Recovery

**User Story:** As a Traveler, I want the Platform to automatically detect and recover from travel
disruptions, so that I don't have to manually rebook everything when something goes wrong.

#### Acceptance Criteria

1. WHEN a Traveler reports a Disruption (e.g., "my flight got cancelled"), THE Supervisor SHALL
   retrieve the active Itinerary from AgentCore_Memory and identify all affected components.
2. WHEN a flight Disruption is identified, THE Flight_Agent SHALL search for alternative flights
   departing within 24 hours of the original departure and return at least 3 options.
3. WHEN a flight Disruption changes the arrival time by more than 3 hours, THE Hotel_Agent SHALL
   check whether the booked accommodation requires date adjustment and propose updated dates if
   needed.
4. WHEN a flight Disruption affects scheduled activities, THE Activities_Agent SHALL reschedule
   affected activities to available slots on the adjusted itinerary.
5. WHEN the recovery plan is assembled, THE Supervisor SHALL present the complete revised Itinerary
   to the Traveler via a HITL_Gate before executing any rebooking.
6. IF no alternative flights are available within 24 hours, THEN THE Flight_Agent SHALL extend the
   search window to 48 hours and notify the Traveler of the extended window.
7. THE Platform SHALL complete disruption recovery plan assembly and present it to the Traveler
   within 60 seconds of the Disruption report.

---

### Requirement 8: Memory and Personalization

**User Story:** As a Traveler, I want the Platform to remember my preferences across trips, so that
future recommendations improve without me repeating myself.

#### Acceptance Criteria

1. WHILE a Session is active, THE AgentCore_Memory SHALL persist the full Graph_State so that the
   Traveler can resume a paused Session without loss of context.
2. WHEN a Session ends, THE Platform SHALL extract preference signals from the Session (e.g.,
   accepted hotel type, rejected activity categories) and update the Traveler's Preference_Profile
   in AgentCore_Memory.
3. WHEN a Traveler starts a new Session, THE Supervisor SHALL load the Traveler's
   Preference_Profile and inject it into the initial Graph_State before invoking any specialist
   agent.
4. THE Platform SHALL store at minimum the following preference dimensions: accommodation type,
   activity categories, budget tier, dietary restrictions, and avoided venue types.
5. WHEN the Traveler explicitly states a preference (e.g., "I always prefer window seats"), THE
   Platform SHALL immediately update the Preference_Profile and confirm the update to the Traveler.
6. IF AgentCore_Memory is unavailable at Session start, THEN THE Platform SHALL proceed without
   personalization and notify the Traveler that preference loading failed.
7. FOR ALL Preference_Profile updates, reading the profile immediately after writing SHALL return
   the updated values (read-after-write consistency).

---

### Requirement 9: Session Isolation and Identity Management

**User Story:** As a Traveler, I want my travel data and preferences to be private and isolated
from other users, so that my personal information is not exposed.

#### Acceptance Criteria

1. THE AgentCore Identity & Gateway SHALL assign a unique session ID to every Session and use it
   to scope all AgentCore_Memory reads and writes.
2. THE Platform SHALL ensure that a Traveler's Graph_State and Preference_Profile are accessible
   only within Sessions authenticated with that Traveler's identity.
3. WHEN a Traveler authenticates, THE AgentCore Identity & Gateway SHALL validate the identity
   token before granting access to any Session data.
4. IF an unauthenticated request attempts to access Session data, THEN THE AgentCore Identity &
   Gateway SHALL reject the request with an authorization error and log the attempt.
5. THE Platform SHALL not include another Traveler's personal data, itinerary, or preferences in
   any response.


---

### Requirement 10: MCP Tool Server Integration

**User Story:** As a Developer, I want each external API wrapped in a standardized MCP_Server, so
that agents can call tools through a consistent interface without coupling to specific API clients.

#### Acceptance Criteria

1. THE Platform SHALL provide a dedicated MCP_Server for each external API: Amadeus/Skyscanner
   (flights), Booking.com/Hotels API (accommodation), Google Places/Maps (activities), OpenWeather
   (weather), and exchange rates (currency).
2. WHEN an agent invokes a tool on an MCP_Server, THE MCP_Server SHALL validate the input
   parameters against the tool's schema and return a structured error if validation fails.
3. THE Platform SHALL support swapping a mock MCP_Server for a real MCP_Server via configuration
   without changing agent code.
4. WHEN an MCP_Server call succeeds, THE MCP_Server SHALL return a response conforming to the
   defined output schema for that tool.
5. IF an MCP_Server call fails due to a network error or API rate limit, THEN THE MCP_Server SHALL
   return a structured error response including the error type, a human-readable message, and a
   retry-after duration where available.
6. THE Platform SHALL log all MCP_Server invocations including tool name, input parameters
   (redacted of PII), response status, and latency.

---

### Requirement 11: LangGraph State Graph Architecture

**User Story:** As a Developer, I want the agent orchestration defined as a typed LangGraph state
graph, so that the workflow is inspectable, testable, and extensible.

#### Acceptance Criteria

1. THE Platform SHALL define a Graph_State as a LangGraph TypedDict containing at minimum:
   session_id, traveler_id, raw_request, itinerary, agent_results, hitl_status, and
   preference_profile.
2. THE Supervisor SHALL be implemented as a LangGraph state graph with conditional edges that route
   to specialist agent subgraphs based on the current Graph_State.
3. THE Platform SHALL support parallel execution of Flight_Agent, Hotel_Agent, and
   Activities_Agent nodes when all three are required for a planning task.
4. WHEN a specialist agent subgraph completes, THE Supervisor SHALL merge the agent's output into
   the shared Graph_State before proceeding to the next node.
5. THE Platform SHALL expose the LangGraph graph definition in a form that can be visualized and
   inspected by Developers without running the full system.
6. FOR ALL valid Graph_State inputs to the Supervisor, serializing then deserializing the
   Graph_State SHALL produce an equivalent state (round-trip property).

---

### Requirement 12: AgentCore Deployment and Runtime

**User Story:** As a Developer, I want the agent graph deployable both locally and to the AgentCore
serverless runtime, so that I can develop and test locally before pushing to production.

#### Acceptance Criteria

1. THE Platform SHALL expose the LangGraph graph via an `@entrypoint` decorator compatible with
   the AgentCore runtime interface.
2. WHEN a Developer runs `agentcore launch --local`, THE Platform SHALL start a local AgentCore
   runtime serving the agent graph on a configurable port.
3. WHEN deployed to the AgentCore serverless runtime, THE Platform SHALL scale to handle concurrent
   Sessions without shared mutable state between Sessions.
4. THE Platform SHALL provide an `agent_config.yaml` that declares all required environment
   variables, MCP_Server endpoints, memory configuration, and identity settings.
5. IF the AgentCore runtime cannot reach a required MCP_Server at startup, THEN THE Platform SHALL
   log a startup warning identifying the unreachable MCP_Server and continue starting with
   degraded tool availability.

---

### Requirement 13: React/Next.js Frontend — Chat Interface

**User Story:** As a Traveler, I want a chat interface that supports both text and voice input, so
that I can interact with the Platform in whichever mode is most convenient.

#### Acceptance Criteria

1. THE Chat component SHALL display the full conversation history for the current Session,
   including Traveler messages, agent responses, and HITL_Gate prompts.
2. WHEN the Traveler submits a text message, THE Chat component SHALL send the message to the
   AgentCore backend via WebSocket and display a loading indicator until a response is received.
3. WHEN a voice transcript is produced by the VoiceInterface, THE Chat component SHALL append the
   transcript to the conversation history and treat it as equivalent to a typed message.
4. WHEN the agent response includes an Itinerary, THE Chat component SHALL render the Itinerary
   using the Itinerary component inline in the conversation.
5. WHEN the agent response includes a HITL_Gate, THE Chat component SHALL render the ApprovalGate
   component and disable the text input until the Traveler responds to the gate.
6. IF the WebSocket connection is lost, THEN THE Chat component SHALL display a reconnection
   indicator and attempt to reconnect with exponential backoff up to 5 retries.

---

### Requirement 14: Itinerary Visualization

**User Story:** As a Traveler, I want to see my trip plan as day-by-day cards with a map, so that
I can quickly understand and review the full itinerary.

#### Acceptance Criteria

1. THE Itinerary component SHALL render one card per day of the trip, each containing the day's
   flights (if any), accommodation, and activities in chronological order.
2. THE Itinerary component SHALL display for each flight card: airline, flight number, departure
   and arrival times and airports, duration, and price.
3. THE Itinerary component SHALL display for each accommodation card: property name, check-in and
   check-out dates, nightly rate, and total cost.
4. THE Itinerary component SHALL display for each activity card: name, time, duration, cost, and
   a brief description.
5. THE Map component SHALL render an interactive map with markers for all accommodation and
   activity locations in the Itinerary.
6. WHEN the Traveler clicks a marker on the Map component, THE Map component SHALL highlight the
   corresponding Itinerary card and scroll it into view.
7. WHEN the Itinerary is updated (e.g., after a HITL_Gate modification), THE Itinerary component
   SHALL re-render with the updated data without a full page reload.


---

### Requirement 15: HITL ApprovalGate UI

**User Story:** As a Traveler, I want a clear approval UI that shows exactly what I'm confirming
before any booking is made, so that I can make an informed decision.

#### Acceptance Criteria

1. THE ApprovalGate component SHALL display the proposed action summary, itemized cost breakdown,
   cancellation policy, and two clearly labeled actions: "Approve" and "Reject".
2. WHEN the Traveler clicks "Approve", THE ApprovalGate component SHALL send an approval signal
   to the backend and display a confirmation that the booking is proceeding.
3. WHEN the Traveler clicks "Reject", THE ApprovalGate component SHALL send a rejection signal
   and display a prompt asking the Traveler what they would like to change.
4. THE ApprovalGate component SHALL support a third action "Modify" that opens an inline edit
   form allowing the Traveler to adjust specific parameters (dates, class, property) before
   re-submitting to the agent.
5. WHEN the ApprovalGate is rendered, THE Chat component SHALL prevent the Traveler from sending
   new messages until the gate is resolved.
6. THE ApprovalGate component SHALL be operable via voice: WHEN the Traveler says "approve" or
   "confirm", THE VoiceInterface SHALL trigger the approve action; WHEN the Traveler says
   "reject" or "cancel", THE VoiceInterface SHALL trigger the reject action.

---

### Requirement 16: Amazon Nova Sonic Voice Interface

**User Story:** As a Traveler, I want to speak to the Platform and hear responses read back to me,
so that I can plan trips hands-free.

#### Acceptance Criteria

1. THE VoiceInterface component SHALL capture microphone audio using the Web Audio API at 16 kHz
   mono PCM and stream it to the Audio_Proxy.
2. THE Audio_Proxy SHALL relay the PCM audio stream to Nova_Sonic via the Bedrock streaming API
   and return synthesized speech audio to the browser.
3. THE VoiceInterface component SHALL implement VAD to detect speech start and end, and SHALL
   transmit audio only during detected speech segments.
4. WHEN Nova_Sonic returns a speech response, THE VoiceInterface component SHALL begin audio
   playback within 300 ms of receiving the first audio chunk.
5. THE VoiceInterface component SHALL display one of four visual states: idle (microphone
   available), listening (VAD detected speech), processing (waiting for Nova_Sonic response),
   and speaking (playing back response).
6. WHEN Nova_Sonic produces a transcript of the Traveler's speech, THE VoiceInterface SHALL emit
   the transcript to the Chat component for inclusion in the conversation history.
7. WHEN Nova_Sonic produces a transcript of the agent's spoken response, THE VoiceInterface SHALL
   emit the transcript to the Chat component so the response appears as text alongside the audio.
8. IF the Traveler's browser does not support the Web Audio API or microphone access is denied,
   THEN THE VoiceInterface component SHALL display a graceful degradation message and hide the
   voice controls, leaving text input fully functional.
9. THE Audio_Proxy SHALL authenticate all Nova_Sonic API calls using server-side AWS credentials
   and SHALL not expose AWS credentials to the browser client.
10. WHILE the VoiceInterface is in the listening state, THE VoiceInterface component SHALL display
    a real-time audio level visualization to confirm the microphone is active.

---

### Requirement 17: Nova Sonic Parser and Serializer

**User Story:** As a Developer, I want the audio streaming protocol between the browser and
Audio_Proxy to be well-defined and round-trippable, so that audio data is not corrupted in transit.

#### Acceptance Criteria

1. THE Audio_Proxy SHALL parse incoming binary WebSocket frames as 16 kHz mono PCM audio chunks.
2. THE Audio_Proxy SHALL serialize Nova_Sonic response audio into binary WebSocket frames for
   delivery to the browser.
3. THE Audio_Proxy SHALL parse Nova_Sonic transcript events from the Bedrock streaming response
   and serialize them as JSON WebSocket text frames.
4. FOR ALL valid PCM audio buffers, encoding then decoding the buffer through the Audio_Proxy
   protocol SHALL produce an equivalent audio buffer (round-trip property).
5. IF the Audio_Proxy receives a malformed WebSocket frame, THEN THE Audio_Proxy SHALL discard
   the frame, log the error, and continue processing subsequent frames without terminating the
   connection.

---

### Requirement 18: Voice-Driven HITL Confirmations

**User Story:** As a Traveler, I want to approve or reject booking proposals using my voice, so
that I can complete the full planning workflow hands-free.

#### Acceptance Criteria

1. WHEN a HITL_Gate is active and the VoiceInterface is in the listening state, THE Platform
   SHALL recognize spoken approval phrases ("yes", "approve", "confirm", "go ahead") and treat
   them as equivalent to clicking the "Approve" button.
2. WHEN a HITL_Gate is active and the VoiceInterface is in the listening state, THE Platform
   SHALL recognize spoken rejection phrases ("no", "reject", "cancel", "change it") and treat
   them as equivalent to clicking the "Reject" button.
3. WHEN a voice HITL response is received, THE ApprovalGate component SHALL update its visual
   state to reflect the Traveler's decision within 500 ms.
4. IF the spoken response at a HITL_Gate is ambiguous or not recognized as an approval or
   rejection phrase, THEN THE Platform SHALL ask the Traveler to confirm their intent before
   proceeding.


---

### Requirement 19: Phase 1 — Walking Skeleton

**User Story:** As a Developer, I want a minimal single-agent CLI prototype that demonstrates
end-to-end tool calling, so that the core LangGraph + AgentCore integration is validated before
adding complexity.

#### Acceptance Criteria

1. THE Platform SHALL provide a Phase 1 implementation containing a single Supervisor agent with
   mock flight and hotel tools, deployable via `agentcore launch --local`.
2. WHEN a Developer runs the Phase 1 CLI and submits a trip planning request, THE Supervisor SHALL
   invoke the mock flight tool and mock hotel tool and return a combined response.
3. THE mock flight tool SHALL return deterministic hardcoded flight options that exercise the
   ranking and formatting logic used by the real Flight_Agent.
4. THE mock hotel tool SHALL return deterministic hardcoded hotel options that exercise the
   ranking and formatting logic used by the real Hotel_Agent.
5. THE Phase 1 implementation SHALL include a test suite that verifies the LangGraph graph
   definition, tool invocation, and state transitions without requiring live API credentials.
6. THE Phase 1 scaffolding SHALL match the directory structure defined in the project plan:
   `src/agents/`, `src/tools/`, `src/state.py`, `src/graph.py`, `src/entrypoint.py`,
   `agentcore/agent_config.yaml`.

---

### Requirement 20: Phase 2 — Multi-Agent System with HITL and Memory

**User Story:** As a Developer, I want the Phase 2 implementation to demonstrate parallel multi-
agent execution, HITL gates, and memory persistence, so that the core platform differentiators are
proven before building the frontend.

#### Acceptance Criteria

1. THE Phase 2 implementation SHALL decompose the single Supervisor agent into a Supervisor plus
   four specialist agent subgraphs: Flight_Agent, Hotel_Agent, Activities_Agent, and Budget_Agent.
2. WHEN a planning request requires all four specialist agents, THE Supervisor SHALL execute
   Flight_Agent, Hotel_Agent, and Activities_Agent in parallel and await all results before
   invoking Budget_Agent.
3. THE Phase 2 implementation SHALL include at least one HITL_Gate implemented via
   `interrupt_before` that pauses execution and resumes only after a simulated Traveler approval.
4. THE Phase 2 implementation SHALL integrate AgentCore_Memory via AgentCoreMemorySaver so that
   Graph_State is persisted across process restarts.
5. THE Phase 2 implementation SHALL integrate the Amadeus self-service API (free tier) for real
   flight data in place of the Phase 1 mock flight tool.
6. THE Phase 2 implementation SHALL include Pydantic models for all Itinerary components to
   enforce schema validation at agent boundaries.

---

### Requirement 21: Phase 3 — Frontend, Voice, and Disruption Recovery

**User Story:** As a Developer, I want the Phase 3 implementation to deliver the full user-facing
platform including the React frontend, Nova Sonic voice interface, and disruption recovery workflow,
so that the complete end-to-end experience can be demonstrated.

#### Acceptance Criteria

1. THE Phase 3 implementation SHALL include a Next.js frontend with Chat, Itinerary, Map,
   ApprovalGate, and VoiceInterface components as defined in Requirements 13–18.
2. THE Phase 3 implementation SHALL implement the disruption recovery workflow as defined in
   Requirement 7.
3. THE Phase 3 implementation SHALL implement long-term preference learning as defined in
   Requirement 8, persisting Preference_Profile updates across Sessions.
4. THE Phase 3 implementation SHALL be deployable to the AgentCore serverless runtime using the
   configuration defined in Requirement 12.
5. THE Phase 3 frontend SHALL communicate with the AgentCore backend via WebSocket for streaming
   agent responses and via REST for Session management.
6. THE Phase 3 implementation SHALL include a `useNovaSonic` React hook that encapsulates all
   Nova_Sonic streaming state and exposes: `isListening`, `isProcessing`, `isSpeaking`,
   `transcript`, `startListening()`, and `stopListening()`.

---

### Requirement 22: Observability and Logging

**User Story:** As a Developer, I want structured logs and traces for all agent invocations and
tool calls, so that I can debug failures and monitor platform performance.

#### Acceptance Criteria

1. THE Platform SHALL emit a structured log entry for every agent node execution, including:
   agent name, session_id, input state hash, output state hash, and execution duration.
2. THE Platform SHALL emit a structured log entry for every MCP_Server tool call, including:
   tool name, session_id, response status, and latency.
3. WHEN an unhandled exception occurs in any agent node, THE Platform SHALL log the exception
   with stack trace, session_id, and the agent name before returning an error response.
4. THE Platform SHALL not include Traveler PII (names, payment details, passport numbers) in any
   log entry.
5. WHERE distributed tracing is configured, THE Platform SHALL propagate trace context across
   agent node boundaries so that a full Session trace can be reconstructed.


---

### Requirement 23: Weather Integration

**User Story:** As a Traveler, I want weather forecasts for my destination included in the
Itinerary, so that I can pack appropriately and plan indoor/outdoor activities accordingly.

#### Acceptance Criteria

1. WHEN the Activities_Agent generates a day plan, THE Activities_Agent SHALL query the
   OpenWeather MCP_Server for the forecast for each day of the trip and include a weather summary
   on each day card.
2. THE weather summary SHALL include: high and low temperature in the Traveler's preferred unit
   (Celsius or Fahrenheit), precipitation probability, and a condition label (e.g., "Sunny",
   "Rain").
3. WHEN the forecast indicates rain or extreme weather on a day with outdoor activities, THE
   Activities_Agent SHALL flag those activities and suggest indoor alternatives.
4. IF the OpenWeather MCP_Server cannot return a forecast for a date more than 10 days in the
   future, THEN THE Activities_Agent SHALL omit the weather summary for that day and note that
   the forecast is unavailable.

---

### Requirement 24: Error Handling and Resilience

**User Story:** As a Traveler, I want the Platform to handle errors gracefully and keep me
informed, so that a single tool failure doesn't break my entire planning session.

#### Acceptance Criteria

1. IF any specialist agent fails to return a result within its configured timeout, THEN THE
   Supervisor SHALL mark that agent's result as unavailable, continue assembling the Itinerary
   with the available results, and inform the Traveler which component is missing.
2. IF the AgentCore runtime returns a 5xx error on a Session request, THEN THE frontend SHALL
   display a user-friendly error message and offer the Traveler the option to retry.
3. WHEN the Platform encounters a recoverable error (e.g., MCP_Server timeout), THE Platform
   SHALL retry the failed operation once with a 2-second delay before treating it as a failure.
4. THE Platform SHALL distinguish between user errors (invalid input, unsupported destination)
   and system errors (API failures, timeouts) and return appropriately worded messages for each.
5. IF the LangGraph graph enters an unexpected state with no valid outgoing edge, THEN THE
   Supervisor SHALL log the state, return an error message to the Traveler, and reset the
   Session to the initial planning state.

