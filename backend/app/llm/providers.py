from langchain_anthropic import ChatAnthropic
from langchain_ollama import ChatOllama

from app.config import get_settings

# Static per-provider cost table ($ / 1K tokens). Ollama runs locally, so it's free —
# this is what makes the cost-based routing story in the metrics dashboard real.
COST_PER_1K_TOKENS = {
    "anthropic": {"input": 0.003, "output": 0.015},  # claude-sonnet-4-5 pricing tier
    "ollama": {"input": 0.0, "output": 0.0},
}


def build_claude_chat(temperature: float = 0.2) -> ChatAnthropic:
    settings = get_settings()
    return ChatAnthropic(
        model=settings.claude_model,
        anthropic_api_key=settings.anthropic_api_key,
        temperature=temperature,
        max_tokens=1024,
    )


def build_ollama_chat(temperature: float = 0.0) -> ChatOllama:
    settings = get_settings()
    return ChatOllama(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        temperature=temperature,
    )


def estimate_cost_usd(provider: str, tokens_in: int, tokens_out: int) -> float:
    rates = COST_PER_1K_TOKENS.get(provider, {"input": 0.0, "output": 0.0})
    return (tokens_in / 1000) * rates["input"] + (tokens_out / 1000) * rates["output"]
