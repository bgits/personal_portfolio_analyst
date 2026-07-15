import { formatTearSheetValue, shortDate } from "../../lib/format";
import { tearSheetStatusLabel } from "../../lib/tearSheet";
import type { PassiveReplicaAnalysis, TearSheetMetric } from "../../types";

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
  passiveMetrics = [],
  passiveScope,
}: {
  metrics: TearSheetMetric[];
  benchmarkMetrics: TearSheetMetric[];
  strategyLabel: string;
  benchmarkLabel: string;
  passiveMetrics?: TearSheetMetric[];
  passiveScope?: string;
}) {
  if (!metrics.length) {
    return <div className="section-empty">Detailed performance metrics are unavailable.</div>;
  }
  const benchmarkByKey = new Map(benchmarkMetrics.map((metric) => [metric.key, metric]));
  const passiveByKey = new Map(passiveMetrics.map((metric) => [metric.key, metric]));
  const hasPassive = passiveMetrics.length > 0;
  // The relative benchmark_return metric is retained in the analytics contract for
  // compatibility, but cumulative_return already supplies the like-for-like pair.
  // Rendering both would put the benchmark value in the Strategy column a second time.
  const displayedMetrics = metrics.filter(
    (metric) => metric.key !== "benchmark_return" || !benchmarkByKey.has("cumulative_return"),
  );

  return (
    <div className="full-metric-comparison">
      {hasPassive && passiveScope && <p className="full-metric-comparison__scope">{passiveScope}</p>}
      <div className="metric-comparison-scroll" tabIndex={0} aria-label="Scrollable key performance metric comparison">
      <table className={`metric-comparison-table${hasPassive ? " metric-comparison-table--four-column" : ""}`} aria-label={hasPassive ? `Full-period key performance metrics comparing ${benchmarkLabel}, passive replica, and ${strategyLabel}` : `Key performance metrics comparing ${benchmarkLabel} and ${strategyLabel}`}>
        <caption className="sr-only">{hasPassive ? "Key performance metrics use one identical complete comparison interval. The passive replica column includes an in-sample backcast before the frozen-weight holdout." : "Key performance metrics with benchmark and strategy values shown in adjacent columns."}</caption>
        <colgroup><col /><col />{hasPassive && <col />}<col /></colgroup>
        <thead>
          <tr><th scope="col">Metric</th><th scope="col">Benchmark</th>{hasPassive && <th scope="col">Passive comparison</th>}<th scope="col">Strategy</th></tr>
          <tr className="metric-comparison-labels"><th aria-hidden="true" /><th scope="col">{benchmarkLabel}</th>{hasPassive && <th scope="col">Passive replica</th>}<th scope="col">{strategyLabel}</th></tr>
        </thead>
        <tbody>
          {displayedMetrics.map((metric) => {
            const benchmarkMetric = benchmarkByKey.get(metric.key);
            const passiveMetric = passiveByKey.get(metric.key);
            const unavailable = metric.status !== "available"
              && (!benchmarkMetric || benchmarkMetric.status !== "available")
              && (!passiveMetric || passiveMetric.status !== "available");
            return (
              <tr className={unavailable ? "metric-comparison-row metric-comparison-row--unavailable" : "metric-comparison-row"} key={metric.key}>
                <th scope="row" title={metric.detail}>{metric.label}<span>{metric.detail}</span></th>
                <td><MetricValue metric={benchmarkMetric} /></td>
                {hasPassive && <td><MetricValue metric={passiveMetric} /></td>}
                <td><MetricValue metric={metric} /></td>
              </tr>
            );
          })}
        </tbody>
      </table>
      </div>
    </div>
  );
}

export function PassiveReplicaMetricComparison({
  replica,
  strategyLabel,
  benchmarkLabel,
}: {
  replica: PassiveReplicaAnalysis;
  strategyLabel: string;
  benchmarkLabel: string;
}) {
  if (!replica.available || replica.comparison_metrics.length === 0) return null;
  const interval = replica.holdout_start_date && replica.holdout_end_date
    ? `${shortDate(replica.holdout_start_date)} – ${shortDate(replica.holdout_end_date)}`
    : "Held-out interval";

  return (
    <section className="passive-key-statistics" aria-labelledby="passive-key-statistics-heading">
      <div className="passive-key-statistics__heading">
        <span>Second benchmark</span>
        <h4 id="passive-key-statistics-heading">Held-out passive comparison</h4>
        <p>{interval} · {replica.holdout_observations} observations</p>
      </div>
      <div className="metric-comparison-scroll" tabIndex={0} aria-label="Scrollable held-out passive benchmark comparison">
        <table
          className="metric-comparison-table metric-comparison-table--four-column"
          aria-label={`Held-out key statistics comparing ${benchmarkLabel}, passive replica, and ${strategyLabel}`}
        >
          <caption className="sr-only">All three series use the same observations after the passive-replica weights were frozen.</caption>
          <colgroup><col /><col /><col /><col /></colgroup>
          <thead>
            <tr><th scope="col">Metric</th><th scope="col">Benchmark</th><th scope="col">Second benchmark</th><th scope="col">Strategy</th></tr>
            <tr className="metric-comparison-labels"><th aria-hidden="true" /><th scope="col">{benchmarkLabel}</th><th scope="col">Passive replica</th><th scope="col">{strategyLabel}</th></tr>
          </thead>
          <tbody>
            {replica.comparison_metrics.map((metric) => (
              <tr className="metric-comparison-row" key={metric.key}>
                <th scope="row" title={metric.detail}>{metric.label}<span>{metric.detail}</span></th>
                <td>{metric.benchmark_value === null ? <span className="metric-comparison-empty">—</span> : <strong>{formatTearSheetValue(metric.benchmark_value, metric.format)}</strong>}</td>
                <td>{metric.replica_value === null ? <span className="metric-comparison-empty">—</span> : <strong>{formatTearSheetValue(metric.replica_value, metric.format)}</strong>}</td>
                <td>{metric.portfolio_value === null ? <span className="metric-comparison-empty">—</span> : <strong>{formatTearSheetValue(metric.portfolio_value, metric.format)}</strong>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="passive-key-statistics__note">Identical held-out dates only. These values are intentionally separate from the full-period statistics above.</p>
    </section>
  );
}
