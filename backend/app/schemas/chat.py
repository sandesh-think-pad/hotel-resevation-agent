from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str = Field(min_length=1, max_length=2000)


class AgentTraceStep(BaseModel):
    agent: str
    tool_calls: list[str] = []


class ChatMetrics(BaseModel):
    latency_ms: float
    tokens_in: int
    tokens_out: int
    provider: str
    cost_estimate_usd: float


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    agent_trace: list[AgentTraceStep]
    metrics: ChatMetrics
    flagged_injection: bool = False


class ChatHistoryMessage(BaseModel):
    role: str
    content: str
