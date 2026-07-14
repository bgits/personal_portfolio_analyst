import { formatTearSheetValue } from "../../lib/format";
import { tearSheetStatusLabel } from "../../lib/tearSheet";
import type { TearSheetMetric } from "../../types";

function MetricValue({ metric }: { metric?: TearSheetMetric }) {
  if (!metric) return <span className="metric-comparison-empty">—</span>;
  return (
    <>
      <strong>{formatTearSheetValue(metric.value, metric.format)}</strong>
      {metric.status !== "available" && <span>{tearSheetStatusLabel(metric.status)}</span>}
    </>
  );
}

export function PerformanceMetricCatalog({
  metrics,
  benchmarkMetrics,
  strategyLabel,
  benchmarkLabel,
}: {
  metrics: TearSheetMetric[];
  benchmarkMetrics: TearSheetMetric[];
  strategyLabel: string;
  benchmarkLabel: string;
}) {
  if (!metrics.length) {
    return <div className="section-empty">Detailed performance metrics are unavailable.</div>;
  }
  const benchmarkByKey = new Map(benchmarkMetrics.map((metric) => [metric.key, metric]));
  // The relative benchmark_return metric is retained in the analytics contract for
  // compatibility, but cumulative_return already supplies the like-for-like pair.
  // Rendering both would put the benchmark value in the Strategy column a second time.
  const displayedMetrics = metrics.filter(
    (metric) => metric.key !== "benchmark_return" || !benchmarkByKey.has("cumulative_return"),
  );

  return (
    <div className="metric-comparison-scroll" tabIndex={0} aria-label="Scrollable key performance metric comparison">
      <table className="metric-comparison-table" aria-label={`Key performance metrics comparing ${benchmarkLabel} and ${strategyLabel}`}>
        <caption className="sr-only">Key performance metrics with benchmark and strategy values shown in adjacent columns.</caption>
        <colgroup><col /><col /><col /></colgroup>
        <thead>
          <tr><th scope="col">Metric</th><th scope="col">Benchmark</th><th scope="col">Strategy</th></tr>
          <tr className="metric-comparison-labels"><th aria-hidden="true" /><th scope="col">{benchmarkLabel}</th><th scope="col">{strategyLabel}</th></tr>
        </thead>
        <tbody>
          {displayedMetrics.map((metric) => {
            const benchmarkMetric = benchmarkByKey.get(metric.key);
            const unavailable = metric.status !== "available" && (!benchmarkMetric || benchmarkMetric.status !== "available");
            return (
              <tr className={unavailable ? "metric-comparison-row metric-comparison-row--unavailable" : "metric-comparison-row"} key={metric.key}>
                <th scope="row" title={metric.detail}>{metric.label}<span>{metric.detail}</span></th>
                <td><MetricValue metric={benchmarkMetric} /></td>
                <td><MetricValue metric={metric} /></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
