"use client";

import { useEffect, useState } from "react";
import { fetchMetricsEvents, fetchMetricsSummary, type MetricsEvent, type MetricsSummary } from "@/lib/api";
import StatTile from "./components/StatTile";
import BarChart from "./components/BarChart";
import EventsTable from "./components/EventsTable";

const POLL_INTERVAL_MS = 4000;

export default function DashboardPage() {
  const [summary, setSummary] = useState<MetricsSummary | null>(null);
  const [events, setEvents] = useState<MetricsEvent[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function poll() {
      try {
        const [summaryData, eventsData] = await Promise.all([fetchMetricsSummary(), fetchMetricsEvents(20)]);
        if (!cancelled) {
          setSummary(summaryData);
          setEvents(eventsData);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load metrics.");
      }
    }

    poll();
    const id = setInterval(poll, POLL_INTERVAL_MS);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, []);

  const costByAgent = summary
    ? Object.entries(summary.by_agent).map(([label, agg]) => ({
        label,
        value: agg.cost_usd,
        formattedValue: `$${agg.cost_usd.toFixed(3)}`,
      }))
    : [];

  const latencyByAgent = summary
    ? Object.entries(summary.by_agent).map(([label, agg]) => ({
        label,
        value: agg.avg_latency_ms,
        formattedValue: `${agg.avg_latency_ms.toFixed(0)}ms`,
      }))
    : [];

  const callsByProvider = summary
    ? Object.entries(summary.by_provider).map(([label, agg]) => ({
        label,
        value: agg.calls,
        formattedValue: `${agg.calls} calls`,
      }))
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Agent monitoring &amp; cost analytics</h1>
        <p className="text-sm text-neutral-500 dark:text-neutral-400">
          Live view over the metrics_events table — refreshes every {POLL_INTERVAL_MS / 1000}s.
        </p>
      </div>

      {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <StatTile label="Total calls" value={summary ? summary.total_calls.toLocaleString() : "—"} />
        <StatTile
          label="Success rate"
          value={summary ? `${(summary.success_rate * 100).toFixed(0)}%` : "—"}
        />
        <StatTile label="Avg latency" value={summary ? `${summary.avg_latency_ms.toFixed(0)}ms` : "—"} />
        <StatTile label="Total tokens" value={summary ? summary.total_tokens.toLocaleString() : "—"} />
        <StatTile
          label="Total cost"
          value={summary ? `$${summary.total_cost_estimate_usd.toFixed(3)}` : "—"}
          caption="Ollama calls cost $0"
        />
        <StatTile label="Injection flags" value={summary ? summary.injection_flags.toLocaleString() : "—"} />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <BarChart title="Cost by agent ($)" data={costByAgent} />
        <BarChart title="Avg latency by agent (ms)" data={latencyByAgent} seriesVar="--chart-series-2" />
      </div>

      <BarChart title="Calls by provider" data={callsByProvider} seriesVar="--chart-series-3" />

      <EventsTable events={events} />
    </div>
  );
}
