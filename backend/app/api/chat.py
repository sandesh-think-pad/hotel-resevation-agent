import uuid

import structlog
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import crud
from app.db.base import get_db
from app.db.models import MetricsEvent
from app.orchestration.history import get_session_history, has_session
from app.orchestration.supervisor import handle_message
from app.schemas.chat import (
    AgentTraceStep,
    ChatHistoryMessage,
    ChatMetrics,
    ChatRequest,
    ChatResponse,
)
from app.security.prompt_injection import detect_prompt_injection

router = APIRouter(prefix="/api", tags=["chat"])
logger = structlog.get_logger("chat")


def _latest_metrics_for_session(db: Session, session_id: str) -> ChatMetrics:
    event = db.scalar(
        select(MetricsEvent)
        .where(MetricsEvent.session_id == session_id)
        .order_by(MetricsEvent.timestamp.desc(), MetricsEvent.id.desc())
        .limit(1)
    )
    if event is None:
        return ChatMetrics(latency_ms=0, tokens_in=0, tokens_out=0, provider="", cost_estimate_usd=0)
    return ChatMetrics(
        latency_ms=event.latency_ms,
        tokens_in=event.tokens_in,
        tokens_out=event.tokens_out,
        provider=event.provider,
        cost_estimate_usd=event.cost_estimate_usd,
    )


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
    session_id = request.session_id or str(uuid.uuid4())

    flagged = detect_prompt_injection(request.message)
    if flagged:
        logger.warning("prompt_injection_flagged", session_id=session_id, message_preview=request.message[:100])
        crud.record_metrics_event(
            db,
            session_id=session_id,
            agent_name="security_filter",
            provider="",
            model_name="",
            tokens_in=0,
            tokens_out=0,
            latency_ms=0.0,
            cost_estimate_usd=0.0,
            success=True,
            flagged_injection=True,
        )

    result = handle_message(request.message, session_id)
    metrics = _latest_metrics_for_session(db, result["session_id"])
    logger.info("chat_handled", session_id=result["session_id"], trace=[step["agent"] for step in result["trace"]])

    return ChatResponse(
        session_id=result["session_id"],
        reply=result["reply"],
        agent_trace=[AgentTraceStep(**step) for step in result["trace"]],
        metrics=metrics,
        flagged_injection=flagged,
    )


@router.get("/chat/history/{session_id}", response_model=list[ChatHistoryMessage])
def chat_history(session_id: str) -> list[ChatHistoryMessage]:
    if not has_session(session_id):
        return []
    history = get_session_history(session_id)
    return [ChatHistoryMessage(role=m.type, content=m.content) for m in history.messages]
