"""In-memory, session-keyed chat history. Fine for a single-process local demo;
a real deployment would back this with Redis or the database."""

from langchain_core.chat_history import BaseChatMessageHistory, InMemoryChatMessageHistory

_STORE: dict[str, InMemoryChatMessageHistory] = {}


def get_session_history(session_id: str) -> BaseChatMessageHistory:
    if session_id not in _STORE:
        _STORE[session_id] = InMemoryChatMessageHistory()
    return _STORE[session_id]


def has_session(session_id: str) -> bool:
    return session_id in _STORE
