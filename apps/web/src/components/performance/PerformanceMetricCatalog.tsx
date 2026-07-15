import { Activity, BarChart3, ShieldCheck, TrendingDown, TrendingUp } from "lucide-react";
import { formatTearSheetValue } from "../../lib/format";
import {
  isCoreDecisionMetric,
  orderTearSheetMetrics,
  tearSheetStatusLabel,
} from "../../lib/tearSheet";
import type { TearSheetMetric } from "../../types";

const KEY_STAT_PRESENTATION: Record<string, { label: string; detail: string }> = {
  active_return: {
    label: "Return edge vs benchmark",
    detail: "Full-period geometric return above or below the passive proxy.",
  },
  alpha: {
    label: "Alpha (annualized)",
    detail: "Return above what the strategy's benchmark sensitivity explains.",
  },
  sharpe: {
    label: "Sharpe ratio",
    detail: "Return earned per unit of volatility under the disclosed assumption.",
  },
  max_drawdown: {
    label: "Maximum drawdown",
    detail: "Largest observed peak-to-trough decline.",
  },
  annualized_volatility: {
    label: "Annualized volatility",
    detail: "How widely daily returns fluctuated over the report interval.",
  },
  information_ratio: {
    label: "Information ratio",
    detail: "Consistency of daily active return relative to tracking error.",
  },
  beta: {
    label: "Beta",
    detail: "Sensitivity to moves in the configured benchmark proxy.",
  },
};

const PAIRED_STAT_KEYS = new Set(["sharpe", "max_drawdown", "annualized_volatility"]);

function KeyStatIcon({ metricKey }: { metricKey: string }) {
  if (metricKey === "active_return") return <TrendingUp size={23} />;
  if (metricKey === "alpha") return <span aria-hidden="true">α</span>;
  if (metricKey === "sharpe") return <ShieldCheck size={22} />;
  if (metricKey === "max_drawdown") return <TrendingDown size={23} />;
  if (metricKey === "annualized_volatility") return <Activity size={22} />;
  if (metricKey === "information_ratio") return <BarChart3 size={22} />;
  return <span aria-hidden="true">β</span>;
}

export function PerformanceKeyStatistics({
  metrics,
  benchmarkMetrics,
  benchmarkLabel,
}: {
  metrics: TearSheetMetric[];
  benchmarkMetrics: TearSheetMetric[];
  benchmarkLabel: string;
}) {
  const benchmarkByKey = new Map(benchmarkMetrics.map((metric) => [metric.key, metric]));
  const keyMetrics = orderTearSheetMetrics(metrics).filter((metric) => isCoreDecisionMetric(metric.key));

  return (
    <div className="key-stat-list" role="list" aria-label={`Key statistics versus ${benchmarkLabel}`}>
      {keyMetrics.map((metric) => {
        const presentation = KEY_STAT_PRESENTATION[metric.key] ?? {
          label: metric.label,
          detail: metric.detail,
        };
        const benchmarkMetric = PAIRED_STAT_KEYS.has(metric.key)
          ? benchmarkByKey.get(metric.key)
          : undefined;
        const directional = ["active_return", "alpha", "information_ratio"].includes(metric.key);
        const valueClass = metric.status !== "available"
          ? "key-stat-value key-stat-value--unavailable"
          : directional && (metric.value ?? 0) > 0
            ? "key-stat-value key-stat-value--positive"
            : directional && (metric.value ?? 0) < 0
              ? "key-stat-value key-stat-value--negative"
              : "key-stat-value";
        return (
          <div className="key-stat-row" role="listitem" key={metric.key}>
            <div className="key-stat-icon"><KeyStatIcon metricKey={metric.key} /></div>
            <div className="key-stat-copy">
              <strong>{presentation.label}</strong>
              <p>{presentation.detail}</p>
              {benchmarkMetric?.status === "available" && (
                <span>{benchmarkLabel}: {formatTearSheetValue(benchmarkMetric.value, benchmarkMetric.format)}</span>
              )}
            </div>
            <div className={valueClass}>
              <strong>{metric.status === "available" ? formatTearSheetValue(metric.value, metric.format) : "—"}</strong>
              {metric.status !== "available" && <span>{tearSheetStatusLabel(metric.status)}</span>}
            </div>
          </div>
        );
      })}
    </div>
  );
}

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
  showCore = true,
}: {
  metrics: TearSheetMetric[];
  benchmarkMetrics: TearSheetMetric[];
  strategyLabel: string;
  benchmarkLabel: string;
  showCore?: boolean;
}) {
  if (!metrics.length) {
    return <div className="section-empty">Detailed performance metrics are unavailable.</div>;
  }
  const benchmarkByKey = new Map(benchmarkMetrics.map((metric) => [metric.key, metric]));
  // The relative benchmark_return metric is retained in the analytics contract for
  // compatibility, but cumulative_return already supplies the like-for-like pair.
  // Rendering both would put the benchmark value in the Strategy column a second time.
  const displayedMetrics = orderTearSheetMetrics(metrics.filter(
    (metric) => metric.key !== "benchmark_return" || !benchmarkByKey.has("cumulative_return"),
  ));
  const coreMetrics = displayedMetrics.filter((metric) => isCoreDecisionMetric(metric.key));
  const supportingMetrics = displayedMetrics.filter(
    (metric) => !isCoreDecisionMetric(metric.key),
  );

  function metricRows(items: TearSheetMetric[], core: boolean) {
    return items.map((metric) => {
      const benchmarkMetric = benchmarkByKey.get(metric.key);
      const unavailable = metric.status !== "available" && (!benchmarkMetric || benchmarkMetric.status !== "available");
      const classNames = [
        "metric-comparison-row",
        core ? "metric-comparison-row--core" : "",
        unavailable ? "metric-comparison-row--unavailable" : "",
      ].filter(Boolean).join(" ");
      return (
        <tr className={classNames} key={metric.key}>
          <th scope="row" title={metric.detail}>{metric.label}<span>{metric.detail}</span></th>
          <td><MetricValue metric={benchmarkMetric} /></td>
          <td><MetricValue metric={metric} /></td>
        </tr>
      );
    });
  }

  function metricTable(
    items: TearSheetMetric[],
    core: boolean,
    ariaLabel: string,
    caption: string,
  ) {
    return (
      <div className="metric-comparison-scroll" tabIndex={0} aria-label={`Scrollable ${ariaLabel.toLowerCase()}`}>
        <table className="metric-comparison-table" aria-label={ariaLabel}>
          <caption className="sr-only">{caption}</caption>
          <colgroup><col /><col /><col /></colgroup>
          <thead>
            <tr><th scope="col">Metric</th><th scope="col">Benchmark</th><th scope="col">Strategy</th></tr>
            <tr className="metric-comparison-labels"><th aria-hidden="true" /><th scope="col">{benchmarkLabel}</th><th scope="col">{strategyLabel}</th></tr>
          </thead>
          <tbody className={core ? "metric-comparison-group metric-comparison-group--core" : "metric-comparison-group"}>
            {metricRows(items, core)}
          </tbody>
        </table>
      </div>
    );
  }

  return (
    <>
      {showCore && <p className="metric-priority-note">Start with relative edge, then compare risk-adjusted efficiency, drawdown, volatility, consistency, and benchmark sensitivity.</p>}
      {showCore && coreMetrics.length > 0 && metricTable(
        coreMetrics,
        true,
        `Key performance metrics comparing ${benchmarkLabel} and ${strategyLabel}`,
        "Core performance metrics ordered by their relevance to deciding whether active management beat the passive benchmark.",
      )}
      {supportingMetrics.length > 0 && (
        <details className="supporting-metrics">
          <summary>Explore {supportingMetrics.length} supporting statistics</summary>
          {metricTable(
            supportingMetrics,
            false,
            `Supporting performance diagnostics comparing ${benchmarkLabel} and ${strategyLabel}`,
            "Supporting risk, relationship, distribution, period-behavior, assumption, and unavailable metrics.",
          )}
        </details>
      )}
    </>
  );
}
