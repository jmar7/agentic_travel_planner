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

VALID_AGENT_NAMES = list(MODEL_IDS.keys())


@lru_cache(maxsize=None)
def get_model(agent_name: str) -> ChatBedrockConverse:
    import os
    if agent_name not in MODEL_IDS:
        raise ValueError(
            f"Unknown agent '{agent_name}'. Valid names: {VALID_AGENT_NAMES}"
        )
    model_id = os.getenv(MODEL_IDS[agent_name], DEFAULTS[agent_name])
    return ChatBedrockConverse(model=model_id)
