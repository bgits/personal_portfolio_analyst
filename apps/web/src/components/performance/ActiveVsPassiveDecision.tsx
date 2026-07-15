import { useId } from "react";
import {
  CalendarDays,
  CheckCircle2,
  CircleAlert,
  LockKeyhole,
  Scale,
  Target,
  Trophy,
} from "lucide-react";
import { formatTearSheetValue, shortDate, shortDateTime } from "../../lib/format";
import type { DashboardData, TearSheetMetric } from "../../types";
import { PerformanceKeyStatistics } from "./PerformanceMetricCatalog";
import { CumulativeReturnChart } from "./TearSheetCharts";

function evidenceLabel(status: DashboardData["tear_sheet"]["evidence_status"]): string {
  if (status === "modified_dietz_estimate") return "Date-level flow estimates";
  if (status === "cash_flow_reviewed") return "Cash-flow reviewed";
  return "Unavailable";
}

function metricByKey(metrics: TearSheetMetric[], key: string): TearSheetMetric | undefined {
  return metrics.find((metric) => metric.key === key);
}

function availableMetric(metrics: TearSheetMetric[], key: string): TearSheetMetric | undefined {
  const metric = metricByKey(metrics, key);
  return metric?.status === "available" && metric.value != null ? metric : undefined;
}

function metricDisplay(metric?: TearSheetMetric): string {
  return metric?.status === "available"
    ? formatTearSheetValue(metric.value, metric.format)
    : "Not available";
}

interface DecisionSignal {
  text: string;
  tone: "positive" | "negative" | "neutral";
}

interface DecisionReadout {
  comparisonTone: "positive" | "negative" | "neutral";
  effortTone: "positive" | "negative" | "neutral";
  headline: string;
  detail: string;
  effortHeadline: string;
  signals: DecisionSignal[];
}

function buildDecisionReadout(
  report: DashboardData["tear_sheet"],
  benchmarkShortLabel: string,
): DecisionReadout {
  if (!report.comparison_available) {
    return {
      comparisonTone: "neutral",
      effortTone: "neutral",
      headline: "Benchmark comparison is not ready.",
      detail: report.comparison_detail,
      effortHeadline: "The active case cannot be assessed yet.",
      signals: [{ text: "A completely aligned benchmark is required for a fair comparison.", tone: "neutral" }],
    };
  }

  const activeReturn = availableMetric(report.metrics, "active_return");
  const strategySharpe = availableMetric(report.metrics, "sharpe")?.value;
  const benchmarkSharpe = availableMetric(report.benchmark_metrics, "sharpe")?.value;
  const strategyDrawdown = availableMetric(report.metrics, "max_drawdown")?.value;
  const benchmarkDrawdown = availableMetric(report.benchmark_metrics, "max_drawdown")?.value;
  const strategyVolatility = availableMetric(report.metrics, "annualized_volatility")?.value;
  const benchmarkVolatility = availableMetric(report.benchmark_metrics, "annualized_volatility")?.value;

  if (!activeReturn || activeReturn.value == null) {
    return {
      comparisonTone: "neutral",
      effortTone: "neutral",
      headline: "Return edge needs more evidence.",
      detail: activeReturn?.detail ?? report.comparison_detail,
      effortHeadline: "The active case cannot be assessed yet.",
      signals: [{ text: "The primary return-edge metric is unavailable for this interval.", tone: "neutral" }],
    };
  }

  const edge = activeReturn.value;
  const sharpeComparable = strategySharpe != null && benchmarkSharpe != null;
  const sharpeAhead = sharpeComparable && strategySharpe > benchmarkSharpe;
  const formattedEdge = formatTearSheetValue(Math.abs(edge), activeReturn.format);
  const headline = edge > 0
    ? `Ahead of ${benchmarkShortLabel} by ${formattedEdge} over this interval.`
    : edge < 0
      ? `Behind ${benchmarkShortLabel} by ${formattedEdge} over this interval.`
      : `Even with ${benchmarkShortLabel} over this interval.`;
  const detail = sharpeComparable
    ? sharpeAhead
      ? "The strategy also produced the higher Sharpe ratio."
      : strategySharpe < benchmarkSharpe
        ? "The strategy produced the lower Sharpe ratio."
        : "Both series produced the same Sharpe ratio."
    : "Risk-adjusted comparison needs more return observations.";
  const comparisonTone = edge > 0 ? "positive" : edge < 0 ? "negative" : "neutral";
  const signals: DecisionSignal[] = [
    {
      text: edge > 0
        ? "Full-period geometric return finished ahead of the benchmark."
        : edge < 0
          ? "Full-period geometric return finished behind the benchmark."
          : "Full-period geometric return matched the benchmark.",
      tone: comparisonTone,
    },
  ];
  let downsideEvidenceAvailable = false;
  let downsideEvidenceIsWorse = false;
  if (sharpeComparable) {
    signals.push({
      text: sharpeAhead
        ? "Risk-adjusted return was stronger on Sharpe."
        : strategySharpe < benchmarkSharpe
          ? "Risk-adjusted return was weaker on Sharpe."
          : "Sharpe was unchanged versus the benchmark.",
      tone: sharpeAhead ? "positive" : strategySharpe < benchmarkSharpe ? "negative" : "neutral",
    });
  }
  if (strategyDrawdown != null && benchmarkDrawdown != null) {
    downsideEvidenceAvailable = true;
    const drawdownTone = strategyDrawdown > benchmarkDrawdown
      ? "positive"
      : strategyDrawdown < benchmarkDrawdown
        ? "negative"
        : "neutral";
    downsideEvidenceIsWorse ||= drawdownTone === "negative";
    signals.push({
      text: drawdownTone === "positive"
        ? "Maximum drawdown was smaller than the benchmark's."
        : drawdownTone === "negative"
          ? "Maximum drawdown was deeper than the benchmark's."
          : "Maximum drawdown matched the benchmark's.",
      tone: drawdownTone,
    });
  }
  if (strategyVolatility != null && benchmarkVolatility != null) {
    downsideEvidenceAvailable = true;
    const volatilityTone = strategyVolatility < benchmarkVolatility
      ? "positive"
      : strategyVolatility > benchmarkVolatility
        ? "negative"
        : "neutral";
    downsideEvidenceIsWorse ||= volatilityTone === "negative";
    signals.push({
      text: volatilityTone === "positive"
        ? "Annualized volatility was lower than the benchmark's."
        : volatilityTone === "negative"
          ? "Annualized volatility was higher than the benchmark's."
          : "Annualized volatility matched the benchmark's.",
      tone: volatilityTone,
    });
  }

  const evidenceFavorsActive = edge > 0
    && sharpeAhead
    && downsideEvidenceAvailable
    && !downsideEvidenceIsWorse;
  const effortTone = evidenceFavorsActive
    ? "positive"
    : edge < 0
      ? "negative"
      : "neutral";

  return {
    comparisonTone,
    effortTone,
    headline,
    detail,
    effortHeadline: evidenceFavorsActive
      ? "Performance evidence favors the active case."
      : edge > 0
        ? "The return edge is positive, but the evidence is mixed."
        : edge < 0
          ? "Performance evidence does not favor the active case."
          : "Performance evidence is neutral.",
    signals,
  };
}

export function ActiveVsPassiveIntro({ data }: { data: DashboardData }) {
  const report = data.tear_sheet;
  return (
    <>
      <section className="performance-goal" aria-label="Product goal">
        <Target size={22} />
        <p><strong>Goal:</strong> Decide whether stock picking is outperforming a comparable passive benchmark after accounting for risk — and whether the evidence justifies the added time and effort.</p>
      </section>
      <section className="page-heading page-heading--performance dashboard-decision-heading">
        <div>
          <span>Active vs passive</span>
          <h1>Are you beating passive?</h1>
          <p>Start with the return edge, then check whether it survived volatility, drawdowns, and benchmark sensitivity.</p>
        </div>
        <div className="page-heading-actions">
          {report.available && report.start_date && report.end_date && (
            <div className="period-chip" aria-label={`Report period ${shortDate(report.start_date)} through ${shortDate(report.end_date)}`}>
              <CalendarDays size={18} />
              <span>{shortDate(report.start_date)} – {shortDate(report.end_date)}</span>
            </div>
          )}
          {data.portfolio.is_demo && <div className="demo-badge">Illustrative data</div>}
        </div>
      </section>
    </>
  );
}

export function ActiveVsPassiveEvidenceGate({
  data,
  onUpload,
}: {
  data: DashboardData;
  onUpload: () => void;
}) {
  const rejectedDailySeries = data.daily_returns.available && !data.tear_sheet.available;
  return (
    <section className="dashboard-decision-gate" aria-label="Active versus passive evidence status">
      <LockKeyhole size={30} strokeWidth={1.6} />
      <div>
        <span>Decision evidence unavailable</span>
        <h2>{rejectedDailySeries ? "The daily series did not pass tear-sheet validation." : "Reviewed daily evidence is required before comparing with passive."}</h2>
        <p>{rejectedDailySeries ? data.tear_sheet.detail : data.daily_returns.detail} Current holdings and cost basis are not used to infer historical performance.</p>
      </div>
      <button className="primary-button" onClick={onUpload}>{rejectedDailySeries ? "Re-import reviewed evidence" : "Set up with Codex"}</button>
    </section>
  );
}

export function ActiveVsPassiveDecisionSummary({
  data,
  sectionId,
}: {
  data: DashboardData;
  sectionId?: string;
}) {
  const report = data.tear_sheet;
  const comparisonAvailable = report.comparison_available;
  const strategyLabel = data.portfolio.name;
  const benchmarkShortLabel = comparisonAvailable ? data.benchmark.symbol : "Unavailable";
  const benchmarkLabel = comparisonAvailable
    ? `${data.benchmark.name} (${data.benchmark.symbol})`
    : "Benchmark unavailable";
  const pairedCagrAvailable = comparisonAvailable
    && availableMetric(report.metrics, "cagr")
    && availableMetric(report.benchmark_metrics, "cagr");
  const returnMetricKey = pairedCagrAvailable ? "cagr" : "cumulative_return";
  const strategyReturnMetric = metricByKey(report.metrics, returnMetricKey);
  const benchmarkReturnMetric = comparisonAvailable
    ? metricByKey(report.benchmark_metrics, returnMetricKey)
    : undefined;
  const returnMetricLabel = returnMetricKey === "cagr" ? "Annualized return" : "Cumulative return";
  const decision = buildDecisionReadout(report, benchmarkShortLabel);
  const id = useId();
  const comparisonHeadingId = `${id}-comparison`;
  const statisticsHeadingId = `${id}-statistics`;
  const performanceHeadingId = `${id}-performance`;
  const effortHeadingId = `${id}-effort`;
  const contextHeadingId = `${id}-context`;

  return (
    <div className="dashboard-decision-surface" data-evidence-status={report.evidence_status} data-comparison-available={comparisonAvailable}>
      <header className="tear-sheet-report-header" id={sectionId}>
        <div className="tear-sheet-report-identity">
          <span>Selected strategy</span>
          <strong>{strategyLabel}</strong>
        </div>
        <p className="tear-sheet-report-evidence"><b>{report.methodology}</b><span>{report.observations} observations</span><span>{evidenceLabel(report.evidence_status)}</span><span>{comparisonAvailable ? `${benchmarkLabel} aligned` : "Benchmark comparison unavailable."}</span><span>Updated {shortDateTime(data.generated_at)}</span></p>
      </header>

      <section className="tear-sheet-decision-summary" aria-label="Active versus passive decision summary">
        <section className="strategy-comparison-card" aria-labelledby={comparisonHeadingId}>
          <h2 className="sr-only" id={comparisonHeadingId}>Strategy and benchmark return comparison</h2>
          <div className="return-comparison-panels">
            <article className={strategyReturnMetric?.value != null && strategyReturnMetric.value < 0 ? "return-comparison-panel return-comparison-panel--strategy return-comparison-panel--negative" : "return-comparison-panel return-comparison-panel--strategy"}>
              <span>Your strategy</span>
              <strong>{metricDisplay(strategyReturnMetric)}</strong>
              <small>{returnMetricLabel}</small>
              <p>{strategyLabel}</p>
            </article>
            <div className="return-versus" aria-hidden="true">vs</div>
            <article className={benchmarkReturnMetric?.value != null && benchmarkReturnMetric.value < 0 ? "return-comparison-panel return-comparison-panel--benchmark return-comparison-panel--negative" : "return-comparison-panel return-comparison-panel--benchmark"}>
              <span>Benchmark · {comparisonAvailable ? benchmarkShortLabel : "Unavailable"}</span>
              <strong>{metricDisplay(benchmarkReturnMetric)}</strong>
              <small>{returnMetricLabel}</small>
              <p>{comparisonAvailable ? data.benchmark.name : report.comparison_detail}</p>
            </article>
          </div>
          <div className={`comparison-verdict comparison-verdict--${decision.comparisonTone}`}>
            <div className="comparison-verdict-icon">
              {decision.comparisonTone === "positive" ? <Trophy size={23} /> : <CircleAlert size={23} />}
            </div>
            <div><strong>{decision.headline}</strong><p>{decision.detail}</p></div>
          </div>
          <p className="comparison-methodology-note">{report.methodology}. {comparisonAvailable ? "Both return paths use identical aligned intervals." : report.comparison_detail}</p>
        </section>

        <section className="key-statistics-card" aria-labelledby={statisticsHeadingId}>
          <div className="decision-card-heading">
            <div><span>Decision metrics</span><h2 id={statisticsHeadingId}>Key statistics</h2></div>
            <p>{comparisonAvailable ? `vs ${benchmarkShortLabel}` : "Comparison unavailable"}</p>
          </div>
          <PerformanceKeyStatistics
            metrics={report.metrics}
            benchmarkMetrics={comparisonAvailable ? report.benchmark_metrics : []}
            benchmarkLabel={benchmarkShortLabel}
            comparisonAvailable={comparisonAvailable}
          />
          <p className="key-statistics-footnote">Values use the full report interval. Relative measures remain unavailable until benchmark evidence passes every alignment gate.</p>
        </section>

        <section className="primary-performance-card" aria-labelledby={performanceHeadingId}>
          <div className="decision-card-heading">
            <div><span>Primary evidence</span><h2 id={performanceHeadingId}>Cumulative performance</h2></div>
            <p>{report.start_date && report.end_date ? `${shortDate(report.start_date)} – ${shortDate(report.end_date)}` : "Coverage unavailable"}</p>
          </div>
          <CumulativeReturnChart points={report.daily_points} methodology={report.methodology} strategyLabel={strategyLabel} benchmarkLabel={comparisonAvailable ? benchmarkLabel : undefined} />
        </section>

        <section className={`effort-readout effort-readout--${decision.effortTone}`} aria-labelledby={effortHeadingId}>
          <div className="effort-readout-icon"><Scale size={26} /></div>
          <div className="effort-readout-copy">
            <span>Active-case readout</span>
            <h2 id={effortHeadingId}>{decision.effortHeadline}</h2>
            <p>This performance evidence does not measure your time, taxes, concentration, or effort.</p>
          </div>
          <ul>
            {decision.signals.map((signal) => (
              <li className={`decision-signal decision-signal--${signal.tone}`} key={signal.text}>
                {signal.tone === "positive" ? <CheckCircle2 size={17} /> : <CircleAlert size={17} />}
                <span>{signal.text}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="benchmark-context-card" aria-labelledby={contextHeadingId}>
          <div className="decision-card-heading">
            <div><span>Comparison proxy</span><h2 id={contextHeadingId}>Benchmark context</h2></div>
          </div>
          <dl>
            <div><dt>Benchmark</dt><dd>{comparisonAvailable ? `${data.benchmark.name} (${data.benchmark.symbol})` : `${data.benchmark.symbol} · unavailable`}</dd></div>
            <div><dt>Provider</dt><dd>{data.benchmark.provider || "Unavailable"}</dd></div>
            <div><dt>Coverage</dt><dd>{data.benchmark.start_date && data.benchmark.end_date ? `${shortDate(data.benchmark.start_date)} – ${shortDate(data.benchmark.end_date)}` : "Unavailable"}</dd></div>
            <div><dt>Alignment</dt><dd>{comparisonAvailable ? "Complete" : "Not ready"}</dd></div>
          </dl>
          <p>{data.benchmark.detail}</p>
        </section>
      </section>
    </div>
  );
}
