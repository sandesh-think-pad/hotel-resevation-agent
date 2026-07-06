from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import get_db
from app.db.models import MetricsEvent
from app.schemas.metrics import MetricsEventOut, MetricsSummary

router = APIRouter(prefix="/api/metrics", tags=["metrics"])

EMPTY_SUMMARY = MetricsSummary(
    total_calls=0,
    success_rate=1.0,
    avg_latency_ms=0.0,
    total_tokens=0,
    total_cost_estimate_usd=0.0,
    by_agent={},
    by_provider={},
    injection_flags=0,
)


def _aggregate(events: list[MetricsEvent], key: str) -> dict[str, dict]:
    groups: dict[str, dict] = {}
    for event in events:
        group_key = getattr(event, key)
        agg = groups.setdefault(group_key, {"calls": 0, "tokens": 0, "cost_usd": 0.0, "_latency_sum": 0.0})
        agg["calls"] += 1
        agg["tokens"] += event.tokens_in + event.tokens_out
        agg["cost_usd"] += event.cost_estimate_usd
        agg["_latency_sum"] += event.latency_ms
    for agg in groups.values():
        agg["avg_latency_ms"] = agg.pop("_latency_sum") / agg["calls"]
    return groups


@router.get("/summary", response_model=MetricsSummary)
def summary(db: Session = Depends(get_db)) -> MetricsSummary:
    # Fine at demo scale (hundreds-thousands of rows); a production deployment
    # would push this aggregation into SQL instead of loading rows into Python.
    events = list(db.scalars(select(MetricsEvent)))
    if not events:
        return EMPTY_SUMMARY

    total_calls = len(events)
    return MetricsSummary(
        total_calls=total_calls,
        success_rate=sum(1 for e in events if e.success) / total_calls,
        avg_latency_ms=sum(e.latency_ms for e in events) / total_calls,
        total_tokens=sum(e.tokens_in + e.tokens_out for e in events),
        total_cost_estimate_usd=sum(e.cost_estimate_usd for e in events),
        by_agent=_aggregate(events, "agent_name"),
        by_provider=_aggregate(events, "provider"),
        injection_flags=sum(1 for e in events if e.flagged_injection),
    )


@router.get("/events", response_model=list[MetricsEventOut])
def events(
    limit: int = 100,
    agent: str | None = None,
    provider: str | None = None,
    db: Session = Depends(get_db),
) -> list[MetricsEvent]:
    stmt = select(MetricsEvent).order_by(MetricsEvent.timestamp.desc()).limit(limit)
    if agent:
        stmt = stmt.where(MetricsEvent.agent_name == agent)
    if provider:
        stmt = stmt.where(MetricsEvent.provider == provider)
    return list(db.scalars(stmt))
