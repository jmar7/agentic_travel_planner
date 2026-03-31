# Agentic Travel Planner

A multi-agent AI platform for end-to-end travel planning, built with **LangGraph** and **Amazon Bedrock AgentCore**.

Travelers describe a trip in natural language. The system decomposes the request across specialist agents (flights, hotels, activities, budget), assembles a complete itinerary, and presents it for human approval before booking anything.

## Architecture

```
Supervisor Agent (LangGraph state graph)
  ├── Flight Agent   — searches and ranks flight options
  ├── Hotel Agent    — finds accommodation matching preferences
  ├── Activities Agent — builds day-by-day activity plans
  └── Budget Agent   — validates costs and proposes trade-offs

Runtime: Amazon Bedrock AgentCore (local or serverless)
Memory:  AgentCore Memory (short-term checkpointing + long-term preference profiles)
Tools:   MCP servers wrapping Amadeus, Google Places, OpenWeather, exchange rates
```

## Prototype Phases

| Phase | Scope |
|-------|-------|
| 1 | Single supervisor agent, mock tools, CLI |
| 2 | Multi-agent parallel execution, HITL approval gates, Amadeus API, memory |
| 3 | React/Next.js frontend, Nova Sonic voice interface, disruption recovery |

## Setup

### Prerequisites

- Python 3.11+
- AWS account with Bedrock access (Claude models enabled)
- [AgentCore CLI](https://aws.amazon.com/bedrock/agentcore/) installed

### Install

```bash
pip install -e ".[dev]"
```

### Configure environment

```bash
cp .env.example .env
# Edit .env and fill in your AWS credentials and API keys
```

### Run tests (no live credentials required for Phase 1)

```bash
pytest tests/ --tb=short
```

### Start local AgentCore runtime

```bash
agentcore launch --local
```

## Project Structure

```
src/
  agents/       — LangGraph agent subgraphs (supervisor, flight, hotel, activities, budget)
  tools/        — MCP tool servers (flights, hotels, places, weather, currency)
  config/       — Model registry and agent configuration
  memory/       — AgentCore Memory integration and preference profiles
  models/       — Pydantic data models (itinerary, preferences, disruption)
  state.py      — LangGraph Graph_State TypedDict
  graph.py      — Compiled LangGraph graph
  entrypoint.py — AgentCore @entrypoint wrapper
tests/          — pytest + hypothesis test suite
agentcore/      — AgentCore deployment config (agent_config.yaml)
```

## Model Configuration

All agents receive their model via dependency injection — no model IDs are hardcoded. Override any agent's model without touching code:

```bash
export SUPERVISOR_MODEL_ID=anthropic.claude-opus-4-5
export FLIGHT_AGENT_MODEL_ID=anthropic.claude-haiku-3-5
agentcore launch --local
```

See `.env.example` for all configurable model IDs and their defaults.

## API Keys

| Service | Free Tier | Link |
|---------|-----------|------|
| Amadeus Self-Service | 500 calls/month | https://developers.amadeus.com/ |
| Google Places | $200/month credit | https://console.cloud.google.com/ |
| OpenWeather | 1,000 calls/day | https://openweathermap.org/api |
| AWS Bedrock | Pay-per-token | AWS Console |
