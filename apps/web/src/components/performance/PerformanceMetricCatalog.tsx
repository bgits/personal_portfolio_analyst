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

const RELATIVE_RESULT_KEYS = new Set([
  "active_return",
  "alpha",
  "beta",
  "correlation",
  "r_squared",
  "information_ratio",
  "rolling_beta",
  "treynor_ratio",
]);

const SHARED_ASSUMPTION_KEYS = new Set(["risk_free_rate_assumption"]);

function isRelativeResultMetric(metric: TearSheetMetric): boolean {
  return metric.group === "relative" || RELATIVE_RESULT_KEYS.has(metric.key);
}

function gateRelativeMetric(
  metric: TearSheetMetric,
  comparisonAvailable: boolean,
): TearSheetMetric {
  if (comparisonAvailable || !isRelativeResultMetric(metric)) return metric;
  return { ...metric, value: null, status: "missing_benchmark" };
}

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
  comparisonAvailable,
}: {
  metrics: TearSheetMetric[];
  benchmarkMetrics: TearSheetMetric[];
  benchmarkLabel: string;
  comparisonAvailable: boolean;
}) {
  const benchmarkByKey = new Map(benchmarkMetrics.map((metric) => [metric.key, metric]));
  const keyMetrics = orderTearSheetMetrics(metrics).filter((metric) => isCoreDecisionMetric(metric.key));

  return (
    <div className="key-stat-list" role="list" aria-label={`Key statistics versus ${benchmarkLabel}`}>
      {keyMetrics.map((metric) => {
        const displayedMetric = gateRelativeMetric(metric, comparisonAvailable);
        const presentation = KEY_STAT_PRESENTATION[metric.key] ?? {
          label: metric.label,
          detail: metric.detail,
        };
        const benchmarkMetric = PAIRED_STAT_KEYS.has(metric.key)
          ? benchmarkByKey.get(metric.key)
          : undefined;
        const directional = ["active_return", "alpha", "information_ratio"].includes(metric.key);
        const valueClass = displayedMetric.status !== "available"
          ? "key-stat-value key-stat-value--unavailable"
          : directional && (displayedMetric.value ?? 0) > 0
            ? "key-stat-value key-stat-value--positive"
            : directional && (displayedMetric.value ?? 0) < 0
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
              <strong>{displayedMetric.status === "available" ? formatTearSheetValue(displayedMetric.value, displayedMetric.format) : "—"}</strong>
              {displayedMetric.status !== "available" && <span>{tearSheetStatusLabel(displayedMetric.status)}</span>}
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
  comparisonAvailable = true,
  comparisonDetail,
  variant = "catalog",
}: {
  metrics: TearSheetMetric[];
  benchmarkMetrics: TearSheetMetric[];
  strategyLabel: string;
  benchmarkLabel: string;
  showCore?: boolean;
  comparisonAvailable?: boolean;
  comparisonDetail?: string;
  variant?: "catalog" | "rail";
}) {
  if (!metrics.length) {
    return <div className="section-empty">Detailed performance metrics are unavailable.</div>;
  }
  const benchmarkByKey = new Map(benchmarkMetrics.map((metric) => [metric.key, metric]));
  // benchmark_return is retained in the analytics contract for compatibility, but
  // benchmark cumulative_return already supplies the like-for-like comparison value.
  const displayedMetrics = orderTearSheetMetrics(metrics.filter(
    (metric) => metric.key !== "benchmark_return",
  ));
  const coreMetrics = displayedMetrics.filter((metric) => isCoreDecisionMetric(metric.key));
  const supportingMetrics = displayedMetrics.filter(
    (metric) => !isCoreDecisionMetric(metric.key),
  );

  function metricRows(items: TearSheetMetric[]) {
    return items.map((metric) => {
      const core = isCoreDecisionMetric(metric.key);
      const displayedMetric = gateRelativeMetric(metric, comparisonAvailable);
      const pairedMetric = comparisonAvailable ? benchmarkByKey.get(metric.key) : undefined;
      const relationResult = comparisonAvailable && isRelativeResultMetric(metric);
      const sharedAssumption = comparisonAvailable && SHARED_ASSUMPTION_KEYS.has(metric.key);
      const unavailable = relationResult || sharedAssumption || !comparisonAvailable
        ? displayedMetric.status !== "available"
        : displayedMetric.status !== "available" && (!pairedMetric || pairedMetric.status !== "available");
      const classNames = [
        "metric-comparison-row",
        core ? "metric-comparison-row--core" : "",
        unavailable ? "metric-comparison-row--unavailable" : "",
      ].filter(Boolean).join(" ");
      return (
        <tr className={classNames} key={metric.key}>
          <th scope="row" title={metric.detail}>{metric.label}<span>{metric.detail}</span></th>
          {!comparisonAvailable ? (
            <td data-label={strategyLabel}><MetricValue metric={displayedMetric} /></td>
          ) : relationResult || sharedAssumption ? (
            <td
              className="metric-comparison-context-value"
              colSpan={2}
              data-label={relationResult ? `Strategy vs ${benchmarkLabel}` : "Shared assumption"}
            >
              <span className="metric-comparison-context-label">
                {relationResult ? `Strategy vs ${benchmarkLabel}` : "Shared assumption"}
              </span>
              <MetricValue metric={displayedMetric} />
            </td>
          ) : (
            <>
              <td data-label={benchmarkLabel}><MetricValue metric={pairedMetric} /></td>
              <td data-label={strategyLabel}><MetricValue metric={displayedMetric} /></td>
            </>
          )}
        </tr>
      );
    });
  }

  function metricTable(
    items: TearSheetMetric[],
    core: boolean,
    ariaLabel: string,
    caption: string,
    includeSupportingGroup = false,
  ) {
    return (
      <div
        className={variant === "rail" ? "metric-comparison-scroll metric-comparison-scroll--rail" : "metric-comparison-scroll"}
        tabIndex={variant === "rail" ? undefined : 0}
        aria-label={variant === "rail" ? undefined : `Scrollable ${ariaLabel.toLowerCase()}`}
      >
        <table className={variant === "rail" ? `metric-comparison-table metric-comparison-table--rail${comparisonAvailable ? "" : " metric-comparison-table--strategy-only"}` : "metric-comparison-table"} aria-label={ariaLabel}>
          <caption className="sr-only">{caption}</caption>
          <colgroup>{comparisonAvailable ? <><col /><col /><col /></> : <><col /><col /></>}</colgroup>
          <thead>
            <tr><th scope="col">Metric</th>{comparisonAvailable && <th scope="col">Benchmark</th>}<th scope="col">Strategy</th></tr>
            <tr className="metric-comparison-labels"><th aria-hidden="true" />{comparisonAvailable && <th scope="col">{benchmarkLabel}</th>}<th scope="col">{strategyLabel}</th></tr>
          </thead>
          <tbody className={core ? "metric-comparison-group metric-comparison-group--core" : "metric-comparison-group"}>
            {metricRows(items)}
          </tbody>
          {includeSupportingGroup && supportingMetrics.length > 0 && (
            <tbody className="metric-comparison-group metric-comparison-group--supporting">
              <tr className="metric-comparison-group-heading"><th colSpan={comparisonAvailable ? 3 : 2} scope="rowgroup">Supporting diagnostics</th></tr>
              {metricRows(supportingMetrics)}
            </tbody>
          )}
        </table>
      </div>
    );
  }

  if (variant === "rail") {
    return (
      <div className="performance-metric-rail">
        {comparisonAvailable ? (
          <p className="metric-priority-note">Core decision metrics lead; every supported diagnostic follows in the same benchmark-to-strategy view.</p>
        ) : (
          <p className="metric-comparison-unavailable"><strong>Benchmark comparison unavailable.</strong> {comparisonDetail}</p>
        )}
        {metricTable(
          coreMetrics,
          true,
          comparisonAvailable
            ? `All performance metrics comparing ${benchmarkLabel} and ${strategyLabel}`
            : `All strategy performance metrics for ${strategyLabel}`,
          comparisonAvailable
            ? "All available strategy and benchmark metrics, with relationship metrics presented as strategy-versus-benchmark results."
            : "Strategy performance metrics shown without a benchmark column because complete alignment is unavailable.",
          true,
        )}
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
