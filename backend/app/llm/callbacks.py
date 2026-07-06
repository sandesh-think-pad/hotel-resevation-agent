import time
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult

from app.db.base import SessionLocal
from app.db.crud import record_metrics_event
from app.llm.providers import estimate_cost_usd


class MetricsCallbackHandler(BaseCallbackHandler):
    """Captures token usage/latency/cost for every LLM call in an agent branch
    and persists it to the metrics_events table so the dashboard survives restarts.
    """

    def __init__(self, session_id: str, agent_name: str, provider: str, model_name: str) -> None:
        self.session_id = session_id
        self.agent_name = agent_name
        self.provider = provider
        self.model_name = model_name
        self._start_times: dict[UUID, float] = {}

    def on_llm_start(self, serialized: dict, prompts: list[str], *, run_id: UUID, **kwargs: Any) -> None:
        self._start_times[run_id] = time.perf_counter()

    def on_chat_model_start(self, serialized: dict, messages: list, *, run_id: UUID, **kwargs: Any) -> None:
        self._start_times[run_id] = time.perf_counter()

    def on_llm_end(self, response: LLMResult, *, run_id: UUID, **kwargs: Any) -> None:
        latency_ms = self._elapsed_ms(run_id)
        tokens_in = tokens_out = 0
        try:
            message = response.generations[0][0].message
            usage = getattr(message, "usage_metadata", None) or {}
            tokens_in = usage.get("input_tokens", 0)
            tokens_out = usage.get("output_tokens", 0)
        except (AttributeError, IndexError):
            pass

        self._record(
            latency_ms=latency_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            success=True,
            error_message=None,
        )

    def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        latency_ms = self._elapsed_ms(run_id)
        self._record(
            latency_ms=latency_ms,
            tokens_in=0,
            tokens_out=0,
            success=False,
            error_message=str(error),
        )

    def _elapsed_ms(self, run_id: UUID) -> float:
        start = self._start_times.pop(run_id, None)
        return (time.perf_counter() - start) * 1000 if start is not None else 0.0

    def _record(self, *, latency_ms: float, tokens_in: int, tokens_out: int, success: bool, error_message: str | None) -> None:
        cost = estimate_cost_usd(self.provider, tokens_in, tokens_out)
        db = SessionLocal()
        try:
            record_metrics_event(
                db,
                session_id=self.session_id,
                agent_name=self.agent_name,
                provider=self.provider,
                model_name=self.model_name,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                latency_ms=latency_ms,
                cost_estimate_usd=cost,
                success=success,
                error_message=error_message,
            )
        finally:
            db.close()
