"""Knowledge Agent: thin adapter over app.rag.query_engine so the Supervisor can
call it the same way as every other agent. The actual RAG retrieval + synthesis
logic lives in rag/query_engine.py (also exposed there as the ask_policy_question
tool bound into the Reservation Agent's toolset)."""

from app.rag.query_engine import AGENT_NAME, query_hotel_policy


def run(message: str, session_id: str) -> dict:
    result = query_hotel_policy(message, session_id=session_id)
    return {"reply": result["answer"], "trace": [{"agent": AGENT_NAME, "tool_calls": []}], "sources": result["sources"]}
