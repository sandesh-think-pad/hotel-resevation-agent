export interface BarDatum {
  label: string;
  value: number;
  formattedValue: string;
}

/** Horizontal magnitude comparison across named categories. A single hue is used
 * because the categorical axis labels already carry identity — this is one
 * measure ranked across categories, not multiple series overlaid, so no legend
 * is needed (see dataviz skill: "a single series needs no legend box"). */
export default function BarChart({
  title,
  data,
  seriesVar = "--chart-series-1",
}: {
  title: string;
  data: BarDatum[];
  seriesVar?: string;
}) {
  const max = Math.max(...data.map((d) => d.value), 1);
  const sorted = [...data].sort((a, b) => b.value - a.value);

  return (
    <div className="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
      <p className="mb-3 text-sm font-medium text-neutral-700 dark:text-neutral-200">{title}</p>
      <div className="space-y-2.5">
        {sorted.map((d) => (
          <div key={d.label} className="flex items-center gap-3">
            <span
              className="w-28 shrink-0 truncate text-xs text-neutral-500 dark:text-neutral-400"
              title={d.label}
            >
              {d.label}
            </span>
            <div className="h-[18px] flex-1 border-l border-[var(--chart-gridline)]">
              <div
                className="h-[18px] rounded-r-[4px]"
                style={{ width: `${Math.max((d.value / max) * 100, 2)}%`, backgroundColor: `var(${seriesVar})` }}
              />
            </div>
            <span className="w-20 shrink-0 text-right text-xs tabular-nums text-neutral-600 dark:text-neutral-300">
              {d.formattedValue}
            </span>
          </div>
        ))}
        {sorted.length === 0 && <p className="text-xs text-neutral-400">No data yet — send a chat message first.</p>}
      </div>
    </div>
  );
}
