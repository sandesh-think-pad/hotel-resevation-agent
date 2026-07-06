const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export interface AgentTraceStep {
  agent: string;
  tool_calls: string[];
}

export interface ChatMetrics {
  latency_ms: number;
  tokens_in: number;
  tokens_out: number;
  provider: string;
  cost_estimate_usd: number;
}

export interface ChatResponse {
  session_id: string;
  reply: string;
  agent_trace: AgentTraceStep[];
  metrics: ChatMetrics;
  flagged_injection: boolean;
}

export interface MetricsAgentBreakdown {
  calls: number;
  tokens: number;
  cost_usd: number;
  avg_latency_ms: number;
}

export interface MetricsSummary {
  total_calls: number;
  success_rate: number;
  avg_latency_ms: number;
  total_tokens: number;
  total_cost_estimate_usd: number;
  by_agent: Record<string, MetricsAgentBreakdown>;
  by_provider: Record<string, MetricsAgentBreakdown>;
  injection_flags: number;
}

export interface MetricsEvent {
  timestamp: string;
  session_id: string;
  agent_name: string;
  provider: string;
  model_name: string;
  tokens_in: number;
  tokens_out: number;
  latency_ms: number;
  cost_estimate_usd: number;
  success: boolean;
  error_message: string | null;
  flagged_injection: boolean;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    const body = await response.text();
    throw new Error(`Request to ${path} failed (${response.status}): ${body}`);
  }
  return response.json() as Promise<T>;
}

export function sendChatMessage(message: string, sessionId: string | null): Promise<ChatResponse> {
  return apiFetch<ChatResponse>("/api/chat", {
    method: "POST",
    body: JSON.stringify({ message, session_id: sessionId }),
  });
}

export function fetchMetricsSummary(): Promise<MetricsSummary> {
  return apiFetch<MetricsSummary>("/api/metrics/summary");
}

export function fetchMetricsEvents(limit = 20): Promise<MetricsEvent[]> {
  return apiFetch<MetricsEvent[]>(`/api/metrics/events?limit=${limit}`);
}
