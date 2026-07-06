import type { MetricsEvent } from "@/lib/api";

export default function EventsTable({ events }: { events: MetricsEvent[] }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
      <p className="mb-3 text-sm font-medium text-neutral-700 dark:text-neutral-200">Recent agent calls</p>
      <table className="w-full min-w-[640px] text-left text-xs">
        <thead>
          <tr className="border-b border-neutral-200 text-neutral-500 dark:border-neutral-800 dark:text-neutral-400">
            <th className="py-2 pr-3 font-medium">Time</th>
            <th className="py-2 pr-3 font-medium">Agent</th>
            <th className="py-2 pr-3 font-medium">Provider</th>
            <th className="py-2 pr-3 text-right font-medium">Tokens</th>
            <th className="py-2 pr-3 text-right font-medium">Latency</th>
            <th className="py-2 pr-3 text-right font-medium">Cost</th>
            <th className="py-2 font-medium">Status</th>
          </tr>
        </thead>
        <tbody>
          {events.map((e, i) => (
            <tr key={i} className="border-b border-neutral-100 last:border-0 dark:border-neutral-800/60">
              <td className="py-2 pr-3 tabular-nums text-neutral-500 dark:text-neutral-400">
                {new Date(e.timestamp + "Z").toLocaleTimeString()}
              </td>
              <td className="py-2 pr-3">{e.agent_name}</td>
              <td className="py-2 pr-3 text-neutral-500 dark:text-neutral-400">{e.provider || "—"}</td>
              <td className="py-2 pr-3 text-right tabular-nums">{e.tokens_in + e.tokens_out}</td>
              <td className="py-2 pr-3 text-right tabular-nums">{e.latency_ms.toFixed(0)}ms</td>
              <td className="py-2 pr-3 text-right tabular-nums">${e.cost_estimate_usd.toFixed(4)}</td>
              <td className="py-2">
                {e.flagged_injection ? (
                  <span className="rounded-full bg-amber-100 px-2 py-0.5 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300">
                    flagged
                  </span>
                ) : e.success ? (
                  <span style={{ color: "var(--chart-status-good)" }}>ok</span>
                ) : (
                  <span style={{ color: "var(--chart-status-critical)" }}>error</span>
                )}
              </td>
            </tr>
          ))}
          {events.length === 0 && (
            <tr>
              <td colSpan={7} className="py-4 text-center text-neutral-400">
                No agent calls yet.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
