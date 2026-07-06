"""Routes each agent task to a provider based on cost/latency/complexity trade-offs.

Cheap, high-volume, low-stakes work (intent classification, chit-chat) is routed to
the local Ollama model — zero cost, acceptable latency. Tasks that need stronger
reasoning over messy natural language (search param extraction, multi-step tool-using
reservation flows, RAG answer synthesis) are routed to Claude.
"""

from functools import lru_cache

from langchain_core.language_models.chat_models import BaseChatModel

from app.config import get_settings
from app.llm.providers import build_claude_chat, build_ollama_chat

TASK_PROVIDER = {
    "intent": "ollama",
    "chit_chat": "ollama",
    "search": "anthropic",
    "reservation": "anthropic",
    "rag": "anthropic",
}


class LLMRouter:
    def __init__(self) -> None:
        self._claude: BaseChatModel | None = None
        self._ollama: BaseChatModel | None = None
        self._settings = get_settings()

    def _claude_model(self) -> BaseChatModel:
        if self._claude is None:
            self._claude = build_claude_chat()
        return self._claude

    def _ollama_model(self) -> BaseChatModel:
        if self._ollama is None:
            self._ollama = build_ollama_chat()
        return self._ollama

    def get(self, task: str) -> tuple[BaseChatModel, str, str]:
        """Returns (chat_model, provider_name, model_name) for the given task."""
        provider = TASK_PROVIDER.get(task, "anthropic")
        if provider == "ollama":
            return self._ollama_model(), "ollama", self._settings.ollama_model
        return self._claude_model(), "anthropic", self._settings.claude_model


@lru_cache
def get_router() -> LLMRouter:
    return LLMRouter()
