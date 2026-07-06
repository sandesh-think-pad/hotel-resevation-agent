import os
import tempfile
from pathlib import Path

_TEST_DATA_DIR = tempfile.mkdtemp(prefix="hotel_agent_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DATA_DIR}/test.db"
os.environ["CHROMA_PERSIST_DIR"] = str(Path(_TEST_DATA_DIR) / "chroma")
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-not-used")
os.environ.setdefault("OLLAMA_BASE_URL", "http://localhost:11434")

import pytest  # noqa: E402

from app.db.base import Base, SessionLocal, engine  # noqa: E402
from app.db.seed import seed_if_empty  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _setup_database():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_if_empty(db)
    finally:
        db.close()


@pytest.fixture(scope="session", autouse=True)
def _setup_rag_index():
    from app.rag.ingest import ingest

    ingest()


@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class FakeChatModel:
    """Stands in for a chat model so `prompt | llm.with_structured_output(Schema)`
    or `prompt | llm` (a real Runnable chain), or a direct `llm.invoke(...)` call,
    always resolves to a fixed result without making real (paid, non-deterministic)
    LLM calls. `result` can be a pydantic object (for with_structured_output tests)
    or a string (wrapped in an AIMessage, for plain-chat tests)."""

    def __init__(self, result):
        self._result = result

    def with_structured_output(self, _schema):
        from langchain_core.runnables import RunnableLambda

        return RunnableLambda(lambda _input: self._result)

    def invoke(self, _input, config=None, **kwargs):
        from langchain_core.messages import AIMessage

        return AIMessage(content=self._result) if isinstance(self._result, str) else self._result

    def __call__(self, _input):
        # makes this coercible into a RunnableLambda when used as `prompt | fake_chat_model`
        return self.invoke(_input)


class FakeRouter:
    def __init__(self, result, provider="test-provider", model_name="test-model"):
        self._result = result
        self._provider = provider
        self._model_name = model_name

    def get(self, _task):
        return FakeChatModel(self._result), self._provider, self._model_name


@pytest.fixture
def fake_router(monkeypatch):
    """Usage: fake_router(result) patches app.llm.router.get_router for the
    given module to always return `result` from the (fake) LLM call."""

    def _apply(module, result):
        monkeypatch.setattr(module, "get_router", lambda: FakeRouter(result))

    return _apply
