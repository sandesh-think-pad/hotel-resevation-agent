from datetime import datetime

from pydantic import BaseModel


class MetricsEventOut(BaseModel):
    timestamp: datetime
    session_id: str
    agent_name: str
    provider: str
    model_name: str
    tokens_in: int
    tokens_out: int
    latency_ms: float
    cost_estimate_usd: float
    success: bool
    error_message: str | None
    flagged_injection: bool

    model_config = {"from_attributes": True}


class MetricsSummary(BaseModel):
    total_calls: int
    success_rate: float
    avg_latency_ms: float
    total_tokens: int
    total_cost_estimate_usd: float
    by_agent: dict[str, dict]
    by_provider: dict[str, dict]
    injection_flags: int
