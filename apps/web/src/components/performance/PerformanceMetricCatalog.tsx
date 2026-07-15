import { useId, useRef, useState } from "react";
import { Activity, BarChart3, Plus, Search, ShieldCheck, TrendingDown, TrendingUp, X } from "lucide-react";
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

function normalizeSearchText(value: string): string {
  return value.toLowerCase().replaceAll("_", " ").replace(/[^a-z0-9]+/g, " ").trim();
}

function editDistance(left: string, right: string): number {
  const previous = Array.from({ length: right.length + 1 }, (_, index) => index);
  for (let leftIndex = 1; leftIndex <= left.length; leftIndex += 1) {
    const current = [leftIndex];
    for (let rightIndex = 1; rightIndex <= right.length; rightIndex += 1) {
      const substitution = previous[rightIndex - 1] + (left[leftIndex - 1] === right[rightIndex - 1] ? 0 : 1);
      current[rightIndex] = Math.min(
        previous[rightIndex] + 1,
        current[rightIndex - 1] + 1,
        substitution,
      );
    }
    previous.splice(0, previous.length, ...current);
  }
  return previous[right.length];
}

function subsequencePenalty(needle: string, haystack: string): number | null {
  let matchedAt = -1;
  let gapPenalty = 0;
  for (const character of needle) {
    const next = haystack.indexOf(character, matchedAt + 1);
    if (next === -1) return null;
    if (matchedAt >= 0) gapPenalty += next - matchedAt - 1;
    matchedAt = next;
  }
  return gapPenalty;
}

function fuzzyTokenScore(token: string, field: string): number | null {
  if (field === token) return 0;
  if (field.startsWith(token)) return 2;
  const substringIndex = field.indexOf(token);
  if (substringIndex >= 0) return 4 + substringIndex / 100;

  const words = field.split(" ").filter(Boolean);
  const threshold = token.length <= 4 ? 1 : Math.max(1, Math.floor(token.length * 0.25));
  const closestWordDistance = Math.min(...words.map((word) => editDistance(token, word)));
  if (closestWordDistance <= threshold) return 12 + closestWordDistance;

  if (token.length >= 3) {
    const penalty = subsequencePenalty(token, field);
    if (penalty != null && penalty <= Math.max(3, token.length)) return 20 + penalty;
  }
  return null;
}

function fuzzyMetricScore(metric: TearSheetMetric, rawQuery: string): number | null {
  const query = normalizeSearchText(rawQuery);
  if (!query) return null;
  const fields = [metric.label, metric.key, metric.group, metric.detail].map(normalizeSearchText);
  const tokens = query.split(" ").filter(Boolean);
  let total = 0;
  for (const token of tokens) {
    const fieldScores = fields.map((field, fieldIndex) => {
      const score = fuzzyTokenScore(token, field);
      return score == null ? null : score + fieldIndex * 3;
    }).filter((score): score is number => score != null);
    if (!fieldScores.length) return null;
    total += Math.min(...fieldScores);
  }
  return total;
}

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
  selectedMetricKeys,
  onSelectedMetricKeysChange,
}: {
  metrics: TearSheetMetric[];
  benchmarkMetrics: TearSheetMetric[];
  strategyLabel: string;
  benchmarkLabel: string;
  showCore?: boolean;
  comparisonAvailable?: boolean;
  comparisonDetail?: string;
  variant?: "catalog" | "rail";
  selectedMetricKeys?: string[];
  onSelectedMetricKeysChange?: (keys: string[]) => void;
}) {
  const searchInputId = useId();
  const searchHelpId = useId();
  const searchListboxId = useId();
  const searchControlRef = useRef<HTMLDivElement>(null);
  const [internalSelectedMetricKeys, setInternalSelectedMetricKeys] = useState<string[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const [activeSearchIndex, setActiveSearchIndex] = useState(0);
  const selectedKeys = selectedMetricKeys ?? internalSelectedMetricKeys;
  const updateSelectedKeys = onSelectedMetricKeysChange ?? setInternalSelectedMetricKeys;

  if (!metrics.length) {
    return <div className="section-empty">Detailed performance metrics are unavailable.</div>;
  }
  const benchmarkByKey = new Map(benchmarkMetrics.map((metric) => [metric.key, metric]));
  // benchmark_return is retained in the analytics contract for compatibility, but
  // benchmark cumulative_return already supplies the like-for-like comparison value.
  const displayedMetrics = orderTearSheetMetrics(metrics.filter(
    (metric) => metric.key !== "benchmark_return",
  ));
  const displayedMetricByKey = new Map(displayedMetrics.map((metric) => [metric.key, metric]));
  const coreMetrics = displayedMetrics.filter((metric) => isCoreDecisionMetric(metric.key));
  const supportingMetrics = displayedMetrics.filter(
    (metric) => !isCoreDecisionMetric(metric.key),
  );
  const displayedMetricKeys = new Set(displayedMetrics.map((metric) => metric.key));
  const activeSelectedKeys = selectedKeys.filter((key) => displayedMetricKeys.has(key));
  const selectedKeySet = new Set(activeSelectedKeys);
  const filteredMetrics = activeSelectedKeys.length
    ? displayedMetrics.filter((metric) => selectedKeySet.has(metric.key))
    : displayedMetrics;
  const filteredCoreMetrics = filteredMetrics.filter((metric) => isCoreDecisionMetric(metric.key));
  const filteredSupportingMetrics = filteredMetrics.filter((metric) => !isCoreDecisionMetric(metric.key));
  const matchingMetrics = searchQuery.trim()
    ? displayedMetrics
      .map((metric, sourceIndex) => ({ metric, sourceIndex, score: fuzzyMetricScore(metric, searchQuery) }))
      .filter((result): result is { metric: TearSheetMetric; sourceIndex: number; score: number } => result.score != null)
      .sort((left, right) => left.score - right.score || left.sourceIndex - right.sourceIndex)
    : [];
  const availableSearchResults = matchingMetrics
    .filter(({ metric }) => !selectedKeySet.has(metric.key))
    .slice(0, 8);
  const activeResult = availableSearchResults[activeSearchIndex];

  function pinMetric(metricKey: string) {
    if (!selectedKeySet.has(metricKey)) updateSelectedKeys([...activeSelectedKeys, metricKey]);
    setSearchQuery("");
    setSearchOpen(false);
    setActiveSearchIndex(0);
  }

  function removeMetric(metricKey: string) {
    updateSelectedKeys(activeSelectedKeys.filter((key) => key !== metricKey));
  }

  function clearAllMetrics() {
    updateSelectedKeys([]);
    setSearchQuery("");
    setSearchOpen(false);
    setActiveSearchIndex(0);
  }

  function handleSearchKeyDown(event: React.KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Escape") {
      setSearchOpen(false);
      return;
    }
    if (!availableSearchResults.length) return;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setSearchOpen(true);
      setActiveSearchIndex((index) => (index + 1) % availableSearchResults.length);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setSearchOpen(true);
      setActiveSearchIndex((index) => (index - 1 + availableSearchResults.length) % availableSearchResults.length);
    } else if (event.key === "Enter" && searchOpen && activeResult) {
      event.preventDefault();
      pinMetric(activeResult.metric.key);
    }
  }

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
    supportingItems: TearSheetMetric[] = [],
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
          {supportingItems.length > 0 && (
            <tbody className="metric-comparison-group metric-comparison-group--supporting">
              <tr className="metric-comparison-group-heading"><th colSpan={comparisonAvailable ? 3 : 2} scope="rowgroup">Supporting diagnostics</th></tr>
              {metricRows(supportingItems)}
            </tbody>
          )}
        </table>
      </div>
    );
  }

  if (variant === "rail") {
    const resultsVisible = searchOpen && Boolean(searchQuery.trim());
    const activeOptionId = resultsVisible && activeResult
      ? `${searchListboxId}-option-${activeResult.metric.key}`
      : undefined;
    return (
      <div className="performance-metric-rail">
        {comparisonAvailable ? (
          <p className="metric-priority-note">Core decision metrics lead; every supported diagnostic follows in the same benchmark-to-strategy view.</p>
        ) : (
          <p className="metric-comparison-unavailable"><strong>Benchmark comparison unavailable.</strong> {comparisonDetail}</p>
        )}
        <div className="metric-view-controls">
          <div
            className="metric-search-control"
            ref={searchControlRef}
            onBlur={(event) => {
              if (!searchControlRef.current?.contains(event.relatedTarget as Node | null)) setSearchOpen(false);
            }}
          >
            <label htmlFor={searchInputId}>Find metrics</label>
            <div className="metric-search-input-shell">
              <Search size={17} aria-hidden="true" />
              <input
                id={searchInputId}
                type="search"
                role="combobox"
                aria-autocomplete="list"
                aria-expanded={resultsVisible}
                aria-controls={resultsVisible && availableSearchResults.length ? searchListboxId : undefined}
                aria-activedescendant={activeOptionId}
                aria-describedby={searchHelpId}
                autoComplete="off"
                placeholder="Search by name or concept…"
                value={searchQuery}
                onChange={(event) => {
                  setSearchQuery(event.target.value);
                  setSearchOpen(Boolean(event.target.value.trim()));
                  setActiveSearchIndex(0);
                }}
                onFocus={() => setSearchOpen(Boolean(searchQuery.trim()))}
                onKeyDown={handleSearchKeyDown}
              />
              {searchQuery && (
                <button
                  className="metric-search-clear"
                  type="button"
                  aria-label="Clear metric search"
                  onClick={() => {
                    setSearchQuery("");
                    setSearchOpen(false);
                    setActiveSearchIndex(0);
                  }}
                >
                  <X size={15} />
                </button>
              )}
            </div>
            <p id={searchHelpId}>Type to find a metric, then pin it to build a custom view.</p>
            {resultsVisible && availableSearchResults.length > 0 && (
              <div className="metric-search-results" id={searchListboxId} role="listbox" aria-label="Matching performance metrics">
                {availableSearchResults.map(({ metric }, index) => (
                  <button
                    className={index === activeSearchIndex ? "metric-search-result metric-search-result--active" : "metric-search-result"}
                    id={`${searchListboxId}-option-${metric.key}`}
                    key={metric.key}
                    type="button"
                    role="option"
                    aria-selected="false"
                    tabIndex={-1}
                    onMouseDown={(event) => event.preventDefault()}
                    onClick={() => pinMetric(metric.key)}
                  >
                    <span><strong>{metric.label}</strong><small>{metric.group} · {metric.detail}</small></span>
                    <Plus size={16} aria-hidden="true" />
                  </button>
                ))}
              </div>
            )}
            {resultsVisible && availableSearchResults.length === 0 && (
              <div className="metric-search-empty" role="status">
                {matchingMetrics.length ? "All matching metrics are already pinned." : "No metrics match that search."}
              </div>
            )}
          </div>

          <div className="metric-filter-summary">
            <span aria-live="polite">
              {activeSelectedKeys.length
                ? `Showing ${activeSelectedKeys.length} of ${displayedMetrics.length} metrics`
                : `Showing all ${displayedMetrics.length} metrics`}
            </span>
            {activeSelectedKeys.length > 0 && <button type="button" onClick={clearAllMetrics}>Clear all</button>}
          </div>

          {activeSelectedKeys.length > 0 && (
            <div className="metric-filter-chips" aria-label="Pinned performance metrics">
              {activeSelectedKeys.map((key) => {
                const metric = displayedMetricByKey.get(key);
                if (!metric) return null;
                return (
                  <span className="metric-filter-chip" key={key}>
                    <span>{metric.label}</span>
                    <button type="button" aria-label={`Remove ${metric.label} from view`} onClick={() => removeMetric(key)}><X size={13} /></button>
                  </span>
                );
              })}
            </div>
          )}
        </div>
        {metricTable(
          filteredCoreMetrics,
          true,
          comparisonAvailable
            ? `All performance metrics comparing ${benchmarkLabel} and ${strategyLabel}`
            : `All strategy performance metrics for ${strategyLabel}`,
          comparisonAvailable
            ? "All available strategy and benchmark metrics, with relationship metrics presented as strategy-versus-benchmark results."
            : "Strategy performance metrics shown without a benchmark column because complete alignment is unavailable.",
          filteredSupportingMetrics,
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
