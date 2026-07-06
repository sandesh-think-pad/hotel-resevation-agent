from app.agents import intent_agent
from app.agents.intent_agent import IntentResult


def test_classify_returns_llm_result(fake_router):
    fake_router(intent_agent, IntentResult(intent="search", confidence=0.9, entities={"city": "Austin"}))

    result = intent_agent.classify("find me a hotel in austin", "test-session")

    assert result.intent == "search"
    assert result.entities == {"city": "Austin"}


def test_classify_falls_back_to_chit_chat_on_error(monkeypatch):
    class BrokenRouter:
        def get(self, _task):
            raise RuntimeError("model unavailable")

    monkeypatch.setattr(intent_agent, "get_router", lambda: BrokenRouter())

    result = intent_agent.classify("hello", "test-session")

    assert result.intent == "chit_chat"
    assert result.confidence == 0.0
