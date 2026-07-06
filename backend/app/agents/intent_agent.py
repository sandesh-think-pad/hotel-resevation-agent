"""Customer Intent Agent: classifies a message into one routing intent.

Routed to the local Ollama model — cheap, high-volume classification work
doesn't need Claude-grade reasoning, and running it for free demonstrates
real cost-based routing (see docs/architecture.md)."""

import logging
from typing import Literal

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel

from app.llm.callbacks import MetricsCallbackHandler
from app.llm.router import get_router

logger = logging.getLogger(__name__)

AGENT_NAME = "intent_agent"

IntentLabel = Literal["search", "reservation_new", "reservation_manage", "policy_question", "chit_chat"]


class IntentResult(BaseModel):
    intent: IntentLabel
    confidence: float = 0.5
    entities: dict = {}


INTENT_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Classify the user's latest message into exactly one intent:\n"
            "- search: browsing/looking for hotels, no specific room chosen yet\n"
            "- reservation_new: wants to book/hold a specific room\n"
            "- reservation_manage: wants to check, modify, or cancel an existing reservation\n"
            "- policy_question: asking about policies, FAQs, cancellation rules, amenities, etc.\n"
            "- chit_chat: greetings, thanks, or anything unrelated to hotels\n"
            "Extract any relevant entities (dates, room type, reservation id, hotel name, guest email) "
            "into the entities field.",
        ),
        ("human", "Recent conversation:\n{history}\n\nLatest message: {message}"),
    ]
)


def classify(message: str, session_id: str, history_text: str = "") -> IntentResult:
    try:
        llm, provider, model_name = get_router().get("intent")
        chain = INTENT_PROMPT | llm.with_structured_output(IntentResult)
        handler = MetricsCallbackHandler(session_id, AGENT_NAME, provider, model_name)
        return chain.invoke(
            {"message": message, "history": history_text},
            config={"callbacks": [handler]},
        )
    except Exception:
        # Local models can occasionally emit malformed structured output, and the
        # provider/config itself could fail — never hard-fail the request, just
        # fall back to a safe default.
        logger.warning("Intent classification failed, defaulting to chit_chat", exc_info=True)
        return IntentResult(intent="chit_chat", confidence=0.0, entities={})
