import type { ReactNode } from "react";
import { CheckCircle2, CircleAlert, Scale, Trophy } from "lucide-react";
import { formatTearSheetValue, shortDate, shortDateTime } from "../../lib/format";
import type { DashboardData, TearSheetMetric } from "../../types";
import { MonthlyActiveReturnHeatmap, MonthlyReturnHeatmap } from "./MonthlyReturnHeatmap";
import { PerformanceKeyStatistics, PerformanceMetricCatalog } from "./PerformanceMetricCatalog";
import {
  ActiveReturnChart,
  AnnualComparisonChart,
  AnnualReturnChart,
  ComparisonMonthlyHistogramChart,
  CumulativeReturnChart,
  DrawdownPeriodsChart,
  LogWealthChart,
  MonthlyHistogramChart,
  RollingBetaChart,
  RollingReturnChart,
  RollingSharpeChart,
  RollingVolatilityChart,
  UnderwaterChart,
  VolatilityMatchedReturnChart,
} from "./TearSheetCharts";
import {
  AnnualComparisonTable,
  AnnualReturnsTable,
  DistributionRanges,
  DrawdownPeriodsTable,
  ExtremesTable,
  TrailingReturnsTable,
} from "./TearSheetTables";

const SECTION_LINKS = [
  ["tear-sheet-summary", "Summary"],
  ["tear-sheet-growth", "Growth"],
  ["tear-sheet-calendar", "Calendar"],
  ["tear-sheet-diagnostics", "Rolling"],
  ["tear-sheet-drawdowns", "Drawdowns"],
  ["tear-sheet-distribution", "Distribution"],
  ["tear-sheet-methodology", "Methodology"],
];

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
      text: edge > 0 ? "Full-period geometric return finished ahead of the benchmark." : edge < 0 ? "Full-period geometric return finished behind the benchmark." : "Full-period geometric return matched the benchmark.",
      tone: comparisonTone,
    },
  ];
  let downsideEvidenceAvailable = false;
  let downsideEvidenceIsWorse = false;
  if (sharpeComparable) {
    signals.push({
      text: sharpeAhead ? "Risk-adjusted return was stronger on Sharpe." : strategySharpe < benchmarkSharpe ? "Risk-adjusted return was weaker on Sharpe." : "Sharpe was unchanged versus the benchmark.",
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

function ReportChartBlock({
  eyebrow,
  title,
  detail,
  children,
}: {
  eyebrow: string;
  title: string;
  detail?: string;
  children: ReactNode;
}) {
  return (
    <article className="tear-sheet-chart-block">
      <div className="section-heading section-heading--compact">
        <div><span>{eyebrow}</span><h3>{title}</h3>{detail && <p>{detail}</p>}</div>
      </div>
      {children}
    </article>
  );
}

function RailHeading({ eyebrow, title }: { eyebrow: string; title: string }) {
  return <div className="section-heading section-heading--compact comparison-rail-heading"><div><span>{eyebrow}</span><h3>{title}</h3></div></div>;
}

export function StrategyTearSheet({ data }: { data: DashboardData }) {
  const report = data.tear_sheet;
  const comparisonAvailable = report.comparison_available;
  const strategyLabel = data.portfolio.name;
  const benchmarkShortLabel = comparisonAvailable ? data.benchmark.symbol : "Unavailable";
  const benchmarkLabel = comparisonAvailable
    ? `${data.benchmark.name} (${data.benchmark.symbol})`
    : "Benchmark unavailable";
  const unavailableGates = report.gates.filter((gate) => !gate.available);
  const metricLabels = new Map(report.metrics.map((metric) => [metric.key, metric.label]));
  const affectedMetricLabel = (key: string) => metricLabels.get(key)
    ?? key.replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase());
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
  return (
    <div className="strategy-tear-sheet" data-evidence-status={report.evidence_status} data-comparison-available={comparisonAvailable}>
      <header className="tear-sheet-report-header" id="tear-sheet-summary">
        <div className="tear-sheet-report-identity">
          <span>Selected strategy</span>
          <strong>{strategyLabel}</strong>
        </div>
        <p className="tear-sheet-report-evidence"><b>{report.methodology}</b><span>{report.observations} observations</span><span>{evidenceLabel(report.evidence_status)}</span><span>{comparisonAvailable ? `${benchmarkLabel} aligned` : "Benchmark comparison unavailable."}</span><span>Updated {shortDateTime(data.generated_at)}</span></p>
      </header>

      <section className="tear-sheet-decision-summary" aria-label="Active versus passive decision summary">
          <section className="strategy-comparison-card" aria-labelledby="strategy-comparison-heading">
            <h2 className="sr-only" id="strategy-comparison-heading">Strategy and benchmark return comparison</h2>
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

          <section className="key-statistics-card" aria-labelledby="tear-sheet-decision-heading">
            <div className="decision-card-heading">
              <div><span>Decision metrics</span><h2 id="tear-sheet-decision-heading">Key statistics</h2></div>
              <p>{comparisonAvailable ? `vs ${benchmarkShortLabel}` : "Comparison unavailable"}</p>
            </div>
            <PerformanceKeyStatistics metrics={report.metrics} benchmarkMetrics={comparisonAvailable ? report.benchmark_metrics : []} benchmarkLabel={benchmarkShortLabel} />
            <p className="key-statistics-footnote">Values use the full report interval. Relative measures remain unavailable until benchmark evidence passes every alignment gate.</p>
          </section>

          <section className="primary-performance-card" aria-labelledby="primary-performance-heading">
            <div className="decision-card-heading">
              <div><span>Primary evidence</span><h2 id="primary-performance-heading">Cumulative performance</h2></div>
              <p>{report.start_date && report.end_date ? `${shortDate(report.start_date)} – ${shortDate(report.end_date)}` : "Coverage unavailable"}</p>
            </div>
            <CumulativeReturnChart points={report.daily_points} methodology={report.methodology} strategyLabel={strategyLabel} benchmarkLabel={comparisonAvailable ? benchmarkLabel : undefined} />
          </section>

          <section className={`effort-readout effort-readout--${decision.effortTone}`} aria-labelledby="effort-readout-heading">
            <div className="effort-readout-icon"><Scale size={26} /></div>
            <div className="effort-readout-copy">
              <span>Active-case readout</span>
              <h2 id="effort-readout-heading">{decision.effortHeadline}</h2>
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

          <section className="benchmark-context-card" aria-labelledby="benchmark-context-heading">
            <div className="decision-card-heading">
              <div><span>Comparison proxy</span><h2 id="benchmark-context-heading">Benchmark context</h2></div>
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

      <nav className="tear-sheet-nav" aria-label="Tear sheet sections">
        {SECTION_LINKS.map(([id, label]) => <a href={`#${id}`} key={id}>{label}</a>)}
      </nav>

      <div className="tear-sheet-report-grid">
        <div className="tear-sheet-chart-rail">
          <section className="tear-sheet-report-section" id="tear-sheet-growth" aria-labelledby="tear-sheet-growth-heading">
            <div className="section-heading tear-sheet-section-heading">
              <div><span>Growth</span><h2 id="tear-sheet-growth-heading">Return paths on comparable scales</h2><p>The primary cumulative path appears above; these diagnostics change scale or normalize realized risk without changing the evidence window.</p></div>
            </div>
            <ReportChartBlock eyebrow="Log wealth" title={comparisonAvailable ? "Cumulative returns vs benchmark · log scaled" : "Cumulative strategy return · log scaled"} detail="A true log axis is applied to wealth, not directly to signed return percentages.">
              <LogWealthChart points={report.daily_points} methodology={report.methodology} strategyLabel={strategyLabel} benchmarkLabel={comparisonAvailable ? benchmarkLabel : undefined} />
            </ReportChartBlock>
            {comparisonAvailable && (
              <ReportChartBlock eyebrow="Matched risk" title="Cumulative returns vs benchmark · volatility matched" detail="The strategy is rescaled to the benchmark's realized volatility before compounding.">
                <VolatilityMatchedReturnChart points={report.daily_points} methodology={report.methodology} strategyLabel={strategyLabel} benchmarkLabel={benchmarkLabel} />
              </ReportChartBlock>
            )}
          </section>

          <section className="tear-sheet-report-section" id="tear-sheet-calendar" aria-labelledby="tear-sheet-calendar-heading">
            <div className="section-heading tear-sheet-section-heading">
              <div><span>Calendar behavior</span><h2 id="tear-sheet-calendar-heading">Period returns and active outcomes</h2><p>Partial periods remain marked and are excluded from complete-period averages.</p></div>
            </div>
            <ReportChartBlock eyebrow="Calendar years" title={comparisonAvailable ? "End-of-year returns vs benchmark" : "Calendar-year strategy returns"}>
              {comparisonAvailable
                ? <AnnualComparisonChart comparisons={report.annual_comparisons} methodology={report.methodology} strategyLabel={strategyLabel} benchmarkLabel={benchmarkLabel} />
                : <AnnualReturnChart returns={report.annual_returns} methodology={report.methodology} />}
            </ReportChartBlock>
            <ReportChartBlock eyebrow="Monthly distribution" title={comparisonAvailable ? "Distribution of monthly returns" : "Strategy monthly return distribution"} detail={comparisonAvailable ? "Both series use identical backend-defined bins." : undefined}>
              {comparisonAvailable
                ? <ComparisonMonthlyHistogramChart bins={report.comparison_monthly_histogram} methodology={report.methodology} strategyLabel={strategyLabel} benchmarkLabel={benchmarkLabel} />
                : <MonthlyHistogramChart bins={report.monthly_histogram} methodology={report.methodology} />}
            </ReportChartBlock>
            {comparisonAvailable && (
              <ReportChartBlock eyebrow="Active path" title="Cumulative arithmetic active-return differences" detail="This diagnostic sums daily strategy-minus-benchmark differences and is not the geometric active-return metric.">
                <ActiveReturnChart points={report.daily_points} methodology={report.methodology} />
              </ReportChartBlock>
            )}
          </section>

          <section className="tear-sheet-report-section" id="tear-sheet-diagnostics" aria-labelledby="tear-sheet-diagnostics-heading">
            <div className="section-heading tear-sheet-section-heading">
              <div><span>Rolling diagnostics</span><h2 id="tear-sheet-diagnostics-heading">Risk and efficiency through time</h2><p>Overlapping windows describe changing conditions; they are not independent observations.</p></div>
            </div>
            {comparisonAvailable && (
              <ReportChartBlock eyebrow="Market sensitivity" title="Rolling beta to benchmark" detail="Short and long windows make regime changes visible without collapsing them into one latest value.">
                <RollingBetaChart points={report.daily_points} methodology={report.methodology} />
              </ReportChartBlock>
            )}
            <ReportChartBlock eyebrow="Variability" title={comparisonAvailable ? "Rolling volatility vs benchmark · 126 observations" : "Rolling strategy volatility · 126 observations"}>
              <RollingVolatilityChart points={report.daily_points} methodology={report.methodology} strategyLabel={strategyLabel} benchmarkLabel={comparisonAvailable ? benchmarkLabel : undefined} />
            </ReportChartBlock>
            <ReportChartBlock eyebrow="Risk-adjusted return" title={comparisonAvailable ? "Rolling Sharpe vs benchmark · 126 observations" : "Rolling strategy Sharpe · 126 observations"} detail="Both series use the disclosed fixed 4% annual effective risk-free assumption.">
              <RollingSharpeChart points={report.daily_points} methodology={report.methodology} strategyLabel={strategyLabel} benchmarkLabel={comparisonAvailable ? benchmarkLabel : undefined} />
            </ReportChartBlock>
            <ReportChartBlock eyebrow="Long window" title="Rolling 252-observation strategy return" detail="Retained as a strategy-path diagnostic alongside the new comparison panels.">
              <RollingReturnChart points={report.daily_points} methodology={report.methodology} strategyLabel={strategyLabel} />
            </ReportChartBlock>
          </section>

          <section className="tear-sheet-report-section" id="tear-sheet-drawdowns" aria-labelledby="tear-sheet-drawdowns-heading">
            <div className="section-heading tear-sheet-section-heading">
              <div><span>Drawdowns</span><h2 id="tear-sheet-drawdowns-heading">Loss depth and recovery</h2><p>Ongoing episodes extend through the final observation and are never shown as recovered.</p></div>
            </div>
            <ReportChartBlock eyebrow="Worst periods" title="Strategy · five deepest drawdown episodes">
              <DrawdownPeriodsChart points={report.daily_points} drawdowns={report.worst_drawdowns} methodology={report.methodology} strategyLabel={strategyLabel} />
            </ReportChartBlock>
            <ReportChartBlock eyebrow="Underwater" title="Drawdown from prior peak">
              <UnderwaterChart points={report.daily_points} methodology={report.methodology} strategyLabel={strategyLabel} />
            </ReportChartBlock>
          </section>

          <section className="tear-sheet-report-section" id="tear-sheet-distribution" aria-labelledby="tear-sheet-distribution-heading">
            <div className="section-heading tear-sheet-section-heading">
              <div><span>Distribution</span><h2 id="tear-sheet-distribution-heading">Calendar pattern and return ranges</h2><p>Signed values and partial-period markers remain visible independently of color.</p></div>
            </div>
            <ReportChartBlock eyebrow={comparisonAvailable ? "Geometric active return" : "Monthly returns"} title={comparisonAvailable ? "Strategy · geometric active monthly returns" : "Strategy · monthly returns"} detail={comparisonAvailable ? "Each cell is strategy monthly wealth divided by benchmark monthly wealth minus one." : undefined}>
              {comparisonAvailable
                ? <MonthlyActiveReturnHeatmap comparisons={report.monthly_comparisons} />
                : <MonthlyReturnHeatmap returns={report.monthly_returns} />}
              <p className="chart-disclosure">{report.methodology}</p>
            </ReportChartBlock>
            <ReportChartBlock eyebrow="Return quantiles" title="Observed ranges by horizon" detail="Whiskers show observed minima and maxima; the teal band shows the interquartile range.">
              <DistributionRanges distributions={report.distributions} />
            </ReportChartBlock>
            <ReportChartBlock eyebrow="Extremes" title="Best and worst observed strategy periods">
              <ExtremesTable extremes={report.extremes} />
            </ReportChartBlock>
          </section>
        </div>

        <aside className="tear-sheet-comparison-rail" aria-label="Benchmark and strategy comparison tables">
          <section className="comparison-rail-section">
            <RailHeading eyebrow="Calendar years" title={comparisonAvailable ? "EOY returns vs benchmark" : "Annual return evidence"} />
            {comparisonAvailable
              ? <AnnualComparisonTable comparisons={report.annual_comparisons} strategyLabel={strategyLabel} benchmarkLabel={benchmarkShortLabel} />
              : <AnnualReturnsTable returns={report.annual_returns} />}
          </section>

          <section className="comparison-rail-section">
            <RailHeading eyebrow="Trailing windows" title="Available lookbacks" />
            <TrailingReturnsTable returns={report.trailing_returns} benchmarkReturns={comparisonAvailable ? report.benchmark_trailing_returns : []} strategyLabel={strategyLabel} benchmarkLabel={benchmarkShortLabel} />
          </section>

          <section className="comparison-rail-section">
            <RailHeading eyebrow="Worst periods" title="Worst 10 strategy drawdowns" />
            <DrawdownPeriodsTable drawdowns={report.worst_drawdowns} />
          </section>

          <section className="comparison-rail-section comparison-rail-evidence" aria-label="Tear sheet evidence coverage">
            <RailHeading eyebrow="Evidence" title="Report coverage" />
            <dl>
              <div><dt>Coverage</dt><dd>{report.start_date && report.end_date ? `${shortDate(report.start_date)} – ${shortDate(report.end_date)}` : "Unavailable"}</dd></div>
              <div><dt>Return intervals</dt><dd>{data.daily_returns.return_observations}</dd></div>
              <div><dt>Flow-adjusted dates</dt><dd>{data.daily_returns.external_flow_dates}</dd></div>
              <div><dt>Benchmark</dt><dd>{comparisonAvailable ? `${data.benchmark.symbol} · ${data.benchmark.provider}` : "Unavailable"}</dd></div>
              <div><dt>Unavailable gates</dt><dd>{unavailableGates.length}</dd></div>
            </dl>
          </section>
        </aside>
      </div>

      <section className="tear-sheet-section tear-sheet-methodology-section" id="tear-sheet-methodology" aria-labelledby="tear-sheet-methodology-heading">
        <div className="section-heading tear-sheet-section-heading">
          <div><span>Methodology</span><h2 id="tear-sheet-methodology-heading">Analytical catalog and input gates</h2><p>Unavailable values stay in context with the exact input or derivation that is missing.</p></div>
        </div>
        <section className="tear-sheet-supporting-catalog" aria-labelledby="supporting-statistics-heading">
          <div className="section-heading section-heading--compact"><div><span>Supporting detail</span><h3 id="supporting-statistics-heading">All supporting statistics</h3><p>Return, relationship, distribution, period-behavior, assumption, and unsupported measures remain available for inspection.</p></div></div>
          <PerformanceMetricCatalog
            metrics={report.metrics}
            benchmarkMetrics={comparisonAvailable ? report.benchmark_metrics : []}
            strategyLabel={strategyLabel}
            benchmarkLabel={benchmarkShortLabel}
            showCore={false}
          />
        </section>
        <section className="tear-sheet-gates" aria-labelledby="tear-sheet-gates-heading">
          <div className="section-heading section-heading--compact"><div><span>Input gates</span><h3 id="tear-sheet-gates-heading">What this report can support</h3></div></div>
          <div className="gate-list">
            {report.gates.map((gate) => {
              const Icon = gate.available ? CheckCircle2 : CircleAlert;
              return (
                <article className={gate.available ? "gate-row gate-row--available" : "gate-row"} key={gate.key}>
                  <Icon size={18} />
                  <div>
                    <strong>{gate.label}</strong>
                    <p>{gate.detail}</p>
                    {!gate.available && gate.affected_metrics.length > 0 && (
                      <small>Affects: {gate.affected_metrics.map(affectedMetricLabel).join(", ")}</small>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </section>
        <footer className="methodology-footer tear-sheet-footer">
          <strong>Methodology boundary</strong>
          <p><b>{report.methodology}.</b> {report.detail} Positive-period rates, streaks, payoff ratios, and profit factors describe return observations, not trades. Sharpe-family metrics use the disclosed fixed 4% annual effective risk-free assumption. {comparisonAvailable ? `${data.benchmark.detail} Benchmark-relative metrics use identical aligned intervals.` : report.comparison_detail} Target-return-, trade-, and exposure-dependent results remain unavailable.</p>
        </footer>
      </section>
    </div>
  );
}
