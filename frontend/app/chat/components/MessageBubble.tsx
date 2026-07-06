import type { AgentTraceStep, ChatMetrics } from "@/lib/api";

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
  agentTrace?: AgentTraceStep[];
  metrics?: ChatMetrics;
  flaggedInjection?: boolean;
}

export default function MessageBubble({ turn }: { turn: ChatTurn }) {
  const isUser = turn.role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap ${
          isUser
            ? "bg-brand-600 text-white"
            : "bg-white text-neutral-900 shadow-sm ring-1 ring-neutral-200 dark:bg-neutral-900 dark:text-neutral-50 dark:ring-neutral-800"
        }`}
      >
        <p>{turn.content}</p>
        {!isUser && (turn.agentTrace?.length || turn.metrics) && (
          <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-neutral-100 pt-2 text-xs text-neutral-500 dark:border-neutral-800 dark:text-neutral-400">
            {turn.agentTrace?.map((step, i) => (
              <span
                key={i}
                className="rounded-full bg-neutral-100 px-2 py-0.5 dark:bg-neutral-800"
                title={step.tool_calls.length ? `tools: ${step.tool_calls.join(", ")}` : undefined}
              >
                {step.agent}
                {step.tool_calls.length > 0 ? ` (${step.tool_calls.join(", ")})` : ""}
              </span>
            ))}
            {turn.metrics && (
              <span>
                {turn.metrics.provider || "n/a"} · {turn.metrics.tokens_in + turn.metrics.tokens_out} tokens ·{" "}
                {turn.metrics.latency_ms.toFixed(0)}ms · ${turn.metrics.cost_estimate_usd.toFixed(4)}
              </span>
            )}
            {turn.flaggedInjection && (
              <span className="rounded-full bg-amber-100 px-2 py-0.5 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300">
                flagged: possible prompt injection
              </span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
