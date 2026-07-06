"""Supervisor: a plain LCEL-style dispatch (Intent Agent -> branch), not a second
agent-executor layer, so the top-level control flow stays a transparent, easily
traced Python function rather than opaque agent-internal reasoning. LangGraph
would be the natural next evolution of this exact pattern (see docs/architecture.md)."""

import uuid

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents import intent_agent, knowledge_agent, reservation_agent, search_agent
from app.llm.callbacks import MetricsCallbackHandler
from app.llm.router import get_router
from app.orchestration.history import get_session_history

CHIT_CHAT_AGENT_NAME = "chit_chat"
HISTORY_TURNS_FOR_CONTEXT = 6

CHIT_CHAT_SYSTEM_PROMPT = (
    "You are a friendly hotel booking assistant. Keep replies brief and warm. "
    "If the guest wants to search, book, manage a reservation, or ask a policy question, "
    "gently invite them to say what they need."
)


def _history_text(history) -> str:
    lines = []
    for m in history.messages[-HISTORY_TURNS_FOR_CONTEXT:]:
        role = "Guest" if m.type == "human" else "Assistant"
        lines.append(f"{role}: {m.content}")
    return "\n".join(lines)


def _run_chit_chat(message: str, session_id: str, history) -> dict:
    llm, provider, model_name = get_router().get("chit_chat")
    handler = MetricsCallbackHandler(session_id, CHIT_CHAT_AGENT_NAME, provider, model_name)
    messages = [SystemMessage(content=CHIT_CHAT_SYSTEM_PROMPT)] + list(history.messages) + [HumanMessage(content=message)]
    response = llm.invoke(messages, config={"callbacks": [handler]})
    return {"reply": response.content, "trace": [{"agent": CHIT_CHAT_AGENT_NAME, "tool_calls": []}]}


def handle_message(message: str, session_id: str | None) -> dict:
    session_id = session_id or str(uuid.uuid4())
    history = get_session_history(session_id)

    intent_result = intent_agent.classify(message, session_id, _history_text(history))

    if intent_result.intent == "search":
        result = search_agent.run(message, session_id)
    elif intent_result.intent in ("reservation_new", "reservation_manage"):
        result = reservation_agent.run(message, session_id)
    elif intent_result.intent == "policy_question":
        result = knowledge_agent.run(message, session_id)
    else:
        result = _run_chit_chat(message, session_id, history)

    trace = [{"agent": intent_agent.AGENT_NAME, "tool_calls": []}] + result["trace"]

    history.add_user_message(message)
    history.add_ai_message(result["reply"])

    return {"session_id": session_id, "reply": result["reply"], "trace": trace}
