# Agentic Travel Planner — Project Plan

## Problem Space (McKinsey Research)

McKinsey's research on agentic AI in travel (surveys of 1,002 travelers and 86 travel executives) identifies these key pain points:

1. **Fragmented end-to-end planning** — travelers juggle flights, hotels, activities, dining across dozens of tabs and platforms
2. **Disruption recovery** — rebooking flights, adjusting hotels when things go wrong is manual and stressful
3. **Personalization gap** — recommendations are generic, not tailored to preferences, budget, or travel style
4. **Trust deficit** — only 2% of travelers would give AI full autonomy; human-in-the-loop is essential
5. **Brand relevance erosion** — when AI mediates bookings, loyalty programs and differentiation matter more

**Market signal:** AI-enabled VC funding in travel surged from 10% (2023) to 45% (H1 2025). AI mentions in travel company annual reports rose from 4% (2022) to 35% (2024).

---

## Architecture

**LangGraph** as the orchestration brain, **Bedrock AgentCore** as the production runtime.

```
┌─────────────────────────────────────────────────────────┐
│                    React Frontend                        │
│         (Chat UI + Itinerary Dashboard + Map)            │
└──────────────────────┬──────────────────────────────────┘
                       │ WebSocket / REST
┌──────────────────────▼──────────────────────────────────┐
│              Bedrock AgentCore Runtime                    │
│  ┌────────────────────────────────────────────────────┐  │
│  │           LangGraph Supervisor Agent                │  │
│  │  (state graph, conditional routing, HITL gates)     │  │
│  └───┬──────────┬──────────┬──────────┬───────────────┘  │
│      │          │          │          │                   │
│  ┌───▼───┐ ┌───▼───┐ ┌───▼───┐ ┌───▼────────┐         │
│  │Flight │ │Hotel  │ │Activ- │ │Budget &    │         │
│  │Agent  │ │Agent  │ │ities │ │Optimizer   │         │
│  │       │ │       │ │Agent  │ │Agent       │         │
│  └───┬───┘ └───┬───┘ └───┬───┘ └───┬────────┘         │
│      │          │          │          │                   │
│  ┌───▼──────────▼──────────▼──────────▼───────────────┐  │
│  │              MCP Tool Servers                       │  │
│  │  • Amadeus/Skyscanner API  • Booking.com/Hotels API │  │
│  │  • Google Places/Maps      • Currency/Weather       │  │
│  │  • Stripe (payments)       • Calendar integration   │  │
│  └────────────────────────────────────────────────────┘  │
│                                                          │
│  ┌─────────────────┐  ┌──────────────────────────────┐  │
│  │ AgentCore Memory│  │ AgentCore Identity & Gateway │  │
│  │ (preferences,   │  │ (session isolation, auth)    │  │
│  │  past trips,    │  │                              │  │
│  │  conversation)  │  │                              │  │
│  └─────────────────┘  └──────────────────────────────┘  │
└──────────────────────────────────────────────────────────┘
```

---

## Multi-Agent Design (LangGraph State Graph)

| Agent | Role | Tools | McKinsey Pain Point |
|-------|------|-------|---------------------|
| **Supervisor** | Orchestrates workflow, routes to specialists, enforces HITL gates | All sub-agents | Trust deficit — always confirms before booking |
| **Flight Agent** | Searches flights, compares options, handles rebooking | Amadeus/Skyscanner API | Disruption recovery |
| **Hotel Agent** | Finds accommodation matching preferences, loyalty programs | Booking/Hotels API | Personalization gap |
| **Activities Agent** | Local experiences, restaurants, day plans | Google Places, Yelp, Viator | End-to-end planning |
| **Budget Optimizer** | Tracks spend, suggests trade-offs, currency conversion | Exchange rates, price comparison | Fragmented planning |

---

## Key Workflows

### 1. Plan a Vacation (happy path)

```
User: "Plan a 5-day trip to Tokyo for 2 adults, mid-October, ~$3000 budget,
       we love food and history"
  → Supervisor decomposes into parallel sub-tasks
  → Flight Agent: finds options, presents top 3
  → Hotel Agent: matches to Shinjuku area (food scene)
  → Activities Agent: builds day-by-day with food tours, temples
  → Budget Optimizer: validates against $3K, suggests swaps
  → HITL gate: presents complete itinerary for approval
  → User approves with tweaks → agents adjust
```

### 2. Disruption Recovery (differentiator)

```
User: "My flight got cancelled"
  → Supervisor retrieves booked itinerary from AgentCore Memory
  → Flight Agent: finds alternative flights
  → Hotel Agent: checks if hotel dates need adjustment
  → Activities Agent: reschedules affected days
  → Presents recovery plan for approval
```

### 3. Preference Learning (long-term memory)

```
  → After Trip 1: learns user prefers boutique hotels, avoids tourist traps
  → Trip 2: proactively adjusts recommendations without being told
  → Uses AgentCore Memory two-stage pattern (short-term + long-term)
```

---

## Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| **Agent Logic** | LangGraph (Python) | State graph with cycles, conditional edges, HITL `interrupt_before` checkpoints, parallel node execution |
| **Runtime** | Bedrock AgentCore | Serverless scaling, session isolation, managed memory, MCP tool integration |
| **LLM** | Claude Sonnet 4.6 via Bedrock | Best cost/performance for multi-agent; Opus for Supervisor if needed |
| **Tools** | MCP Servers | Standardized tool protocol — each API gets its own MCP server |
| **Memory** | AgentCore Memory + `AgentCoreMemorySaver` | Checkpointing for graph state + long-term preference extraction |
| **Frontend** | React + Next.js | Chat interface + itinerary cards + interactive map |
| **Speech I/O** | Amazon Nova Sonic via Bedrock | Bidirectional speech-to-speech; real-time voice interaction with the travel planner agent |
| **APIs (prototype)** | Mock/free tiers | Amadeus self-service, Google Places, OpenWeather — avoid paid APIs for demo |

---

## Prototype Phases

### Phase 1 — Walking Skeleton (1-2 weeks)

- Single LangGraph agent (no multi-agent yet) with Bedrock Claude
- 2 mock tools: flight search + hotel search (hardcoded JSON responses)
- CLI interface — no frontend
- Deploy locally via `agentcore launch --local`
- **Demo:** conversational trip planning with tool calls

**Scaffolding targets:**
```
agentic_travel_planner/
├── pyproject.toml
├── README.md
├── src/
│   ├── agents/
│   │   └── supervisor.py          # Single agent with tool routing
│   ├── tools/
│   │   ├── flights.py             # Mock flight search
│   │   └── hotels.py              # Mock hotel search
│   ├── state.py                   # LangGraph TypedDict state
│   ├── graph.py                   # LangGraph graph definition
│   └── entrypoint.py              # AgentCore @entrypoint wrapper
├── tests/
│   └── test_graph.py
└── agentcore/
    └── agent_config.yaml          # AgentCore deployment config
```

### Phase 2 — Multi-Agent + HITL (1-2 weeks)

- Break into Supervisor + 3 specialist agents as LangGraph subgraphs
- Add `interrupt_before` for booking confirmations
- Wire AgentCore Memory for conversation persistence
- Add Amadeus self-service API (free tier, real flight data)
- **Demo:** parallel agent execution, human approval gates

**Additional scaffolding:**
```
src/
├── agents/
│   ├── supervisor.py              # Routing + HITL logic
│   ├── flight_agent.py            # Specialist subgraph
│   ├── hotel_agent.py             # Specialist subgraph
│   ├── activities_agent.py        # Specialist subgraph
│   └── budget_agent.py            # Specialist subgraph
├── tools/
│   ├── flights.py                 # Amadeus self-service integration
│   ├── hotels.py                  # Mock → real API
│   ├── places.py                  # Google Places
│   └── weather.py                 # OpenWeather
├── memory/
│   └── preferences.py             # AgentCore Memory integration
└── models/
    └── itinerary.py               # Pydantic models for trip state
```

### Phase 3 — Frontend + Disruption (1-2 weeks)

- React chat UI with itinerary visualization
- **Amazon Nova Sonic speech-to-speech** voice interface integrated into the chat UI
- Disruption recovery workflow
- Long-term memory (preference learning across sessions)
- Deploy to AgentCore runtime (serverless)
- **Demo:** full end-to-end vacation planning with rebooking, including hands-free voice interaction

**Additional scaffolding:**
```
frontend/
├── package.json
├── src/
│   ├── components/
│   │   ├── Chat.tsx               # Chat interface (text + voice unified)
│   │   ├── Itinerary.tsx          # Day-by-day cards
│   │   ├── Map.tsx                # Interactive map
│   │   ├── ApprovalGate.tsx       # HITL confirmation UI
│   │   └── VoiceInterface.tsx     # Nova Sonic mic input + audio output + visual feedback
│   ├── hooks/
│   │   ├── useAgent.ts            # WebSocket to AgentCore
│   │   └── useNovaSonic.ts        # Nova Sonic bidirectional streaming hook
│   └── App.tsx
└── next.config.js
```

---

## Design Decisions

### Why LangGraph + AgentCore (not just one or the other)

- **LangGraph alone** lacks production infrastructure: no managed memory, no session isolation, no serverless scaling
- **AgentCore alone** (native Bedrock Agents) has limited orchestration flexibility — no custom graph topologies, no subgraph composition
- **Together:** LangGraph defines the reasoning graph, AgentCore provides the runtime. The `@entrypoint` decorator bridges them cleanly.

### Why HITL is non-negotiable

McKinsey's 2% trust stat means the demo must show explicit approval gates. The `interrupt_before` pattern in LangGraph pauses execution at a checkpoint and resumes after user confirmation. This is the most important UX signal for executive audiences.

### Why disruption recovery is the killer demo

Traditional travel sites can't do this. It requires:
- Persistent state (booked itinerary in memory)
- Multi-agent coordination (flight + hotel + activities must all adjust)
- Real-time tool access (search for alternatives)
- Human approval before rebooking

This single workflow demonstrates why agents > chatbots.

---

## API Keys Needed (free tiers)

| Service | Free Tier | Sign Up |
|---------|-----------|---------|
| Amadeus Self-Service | 500 calls/month | https://developers.amadeus.com/ |
| Google Places | $200/month credit | https://console.cloud.google.com/ |
| OpenWeather | 1,000 calls/day | https://openweathermap.org/api |
| AWS Bedrock | Pay-per-token (Claude) | AWS Console |

---

## References

- [McKinsey: Agentic AI and the Future of Travel](https://www.mckinsey.com/featured-insights/mckinsey-live/webinars/agentic-ai-and-the-future-of-travel-what-executives-need-to-know)
- [McKinsey: Remapping Travel with Agentic AI](https://www.mckinsey.com/industries/travel/our-insights/remapping-travel-with-agentic-ai)
- [McKinsey: How Agentic AI Could Transform Travel](https://www.mckinsey.com/industries/travel/our-insights/how-agentic-ai-could-transform-travel)
- [AWS Blog: Multi-Agent Systems with LangGraph and Bedrock](https://aws.amazon.com/blogs/machine-learning/build-multi-agent-systems-with-langgraph-and-amazon-bedrock/)
- [DEV.to: Production-Ready Agents with LangGraph + AgentCore](https://dev.to/aws/building-production-ready-ai-agents-with-langgraph-and-amazon-bedrock-agentcore-4h5k)
- [Amazon Bedrock AgentCore](https://aws.amazon.com/bedrock/agentcore/)
- [AWS Sample: LangGraph Agents with Bedrock (GitHub)](https://github.com/aws-samples/langgraph-agents-with-amazon-bedrock)