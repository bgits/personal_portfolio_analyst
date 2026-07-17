import { useEffect, useRef, useState, type ReactNode } from "react";
import { CheckCircle2, CircleAlert } from "lucide-react";
import { shortDate, shortDateTime } from "../../lib/format";
import {
  getPerformanceMetricKeys,
  setPerformanceMetricKeys,
} from "../../lib/workspacePreferences";
import type {
  AnalysisViewMode,
  DashboardData,
  PerformanceRange,
} from "../../types";
import { MonthlyActiveReturnHeatmap, MonthlyReturnHeatmap } from "./MonthlyReturnHeatmap";
import { PassiveReplicaMetricComparison, PerformanceMetricCatalog } from "./PerformanceMetricCatalog";
import { PassiveReplicaComparison } from "./PassiveReplicaComparison";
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
  ["tear-sheet-replica", "Passive replica"],
  ["tear-sheet-growth", "Growth"],
  ["tear-sheet-calendar", "Calendar"],
  ["tear-sheet-diagnostics", "Rolling"],
  ["tear-sheet-drawdowns", "Drawdowns"],
  ["tear-sheet-distribution", "Distribution"],
  ["tear-sheet-methodology", "Methodology"],
];

const BASIC_SECTION_IDS = new Set(["tear-sheet-summary", "tear-sheet-replica", "tear-sheet-growth"]);

const RANGE_YEARS: Record<PerformanceRange, number | null> = {
  all: null,
  "1y": 1,
  "3y": 3,
  "5y": 5,
};

function filterByRange<T>(
  points: T[],
  range: PerformanceRange,
  date: (point: T) => string,
): T[] {
  const years = RANGE_YEARS[range];
  if (years === null || points.length < 2) return points;
  const lastDate = new Date(`${date(points.at(-1)!)}T00:00:00Z`);
  const cutoff = new Date(lastDate);
  cutoff.setUTCFullYear(cutoff.getUTCFullYear() - years);
  const filtered = points.filter((point) => new Date(`${date(point)}T00:00:00Z`) >= cutoff);
  return filtered.length > 1 ? filtered : points;
}

function evidenceLabel(status: DashboardData["tear_sheet"]["evidence_status"]): string {
  if (status === "modified_dietz_estimate") return "Date-level flow estimates";
  if (status === "cash_flow_reviewed") return "Cash-flow reviewed";
  return "Unavailable";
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

function MetricRailSection({
  report,
  replica,
  strategyLabel,
  benchmarkLabel,
  comparisonAvailable,
  selectionStore,
  portfolioId,
}: {
  report: DashboardData["tear_sheet"];
  replica: DashboardData["passive_replica"];
  strategyLabel: string;
  benchmarkLabel: string;
  comparisonAvailable: boolean;
  selectionStore: { current: string[] };
  portfolioId: string;
}) {
  const metrics = replica.full_period_portfolio_metrics.length > 0
    ? replica.full_period_portfolio_metrics
    : report.metrics;
  const benchmarkMetrics = replica.full_period_benchmark_metrics.length > 0
    ? replica.full_period_benchmark_metrics
    : comparisonAvailable ? report.benchmark_metrics : [];
  const passiveScope = replica.full_start_date && replica.full_end_date && replica.holdout_start_date
    ? `${shortDate(replica.full_start_date)} – ${shortDate(replica.full_end_date)} · ${replica.full_observations} identical return observations · passive replica is an in-sample backcast before ${shortDate(replica.holdout_start_date)} and held out afterward.`
    : undefined;
  const metricComparisonAvailable = comparisonAvailable
    || (replica.available && replica.full_period_benchmark_metrics.length > 0);
  const validMetricKeys = new Set(metrics.map((metric) => metric.key));
  const [selectedMetricKeys, setSelectedMetricKeys] = useState<string[]>(() => {
    const selected = selectionStore.current.filter((key) => validMetricKeys.has(key));
    selectionStore.current = selected;
    return selected;
  });

  useEffect(() => {
    setPerformanceMetricKeys(portfolioId, selectedMetricKeys);
  }, [portfolioId, selectedMetricKeys]);

  function updateSelectedMetricKeys(keys: string[]) {
    selectionStore.current = keys;
    setSelectedMetricKeys(keys);
  }

  return (
    <section className="comparison-rail-section comparison-rail-section--metrics">
      <RailHeading eyebrow="Key statistics" title="Performance metrics" />
      <PerformanceMetricCatalog
        metrics={metrics}
        benchmarkMetrics={benchmarkMetrics}
        passiveMetrics={replica.available ? replica.full_period_metrics : []}
        passiveScope={passiveScope}
        strategyLabel={strategyLabel}
        benchmarkLabel={benchmarkLabel}
        comparisonAvailable={metricComparisonAvailable}
        comparisonDetail={report.comparison_detail}
        variant="rail"
        selectedMetricKeys={selectedMetricKeys}
        onSelectedMetricKeysChange={updateSelectedMetricKeys}
      />
      <PassiveReplicaMetricComparison
        replica={replica}
        strategyLabel={strategyLabel}
        benchmarkLabel={benchmarkLabel}
      />
    </section>
  );
}

function useInterleavedMetricLayout(): boolean {
  const [interleaved, setInterleaved] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return;
    const query = window.matchMedia("(max-width: 1120px), print");
    const update = () => setInterleaved(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);

  return interleaved;
}

export function StrategyTearSheet({
  data,
  range,
  viewMode,
}: {
  data: DashboardData;
  range: PerformanceRange;
  viewMode: AnalysisViewMode;
}) {
  const interleaveMetrics = useInterleavedMetricLayout();
  const selectedMetricKeysRef = useRef<string[]>(getPerformanceMetricKeys(data.portfolio.id));
  const report = data.tear_sheet;
  const comparisonAvailable = report.comparison_available;
  const strategyLabel = data.portfolio.name;
  const benchmarkShortLabel = comparisonAvailable || data.passive_replica.full_period_benchmark_metrics.length > 0
    ? data.benchmark.symbol
    : "Unavailable";
  const benchmarkLabel = comparisonAvailable
    ? `${data.benchmark.name} (${data.benchmark.symbol})`
    : "Benchmark unavailable";
  const replicaPoints = data.passive_replica.available && data.passive_replica.full_points.length > 0
    ? data.passive_replica.full_points
    : undefined;
  const growthPoints = filterByRange(report.daily_points, range, (point) => point.valuation_date);
  const growthReplicaPoints = replicaPoints
    ? filterByRange(replicaPoints, range, (point) => point.observation_date)
    : undefined;
  const growthStart = growthPoints[0]?.valuation_date;
  const growthEnd = growthPoints.at(-1)?.valuation_date;
  const replicaComparisonAvailable = Boolean(replicaPoints);
  const unavailableGates = report.gates.filter((gate) => !gate.available);
  const metricLabels = new Map(report.metrics.map((metric) => [metric.key, metric.label]));
  const affectedMetricLabel = (key: string) => metricLabels.get(key)
    ?? key.replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase());
  const metricRailSection = (
    <MetricRailSection
      report={report}
      replica={data.passive_replica}
      strategyLabel={strategyLabel}
      benchmarkLabel={benchmarkShortLabel}
      comparisonAvailable={comparisonAvailable}
      selectionStore={selectedMetricKeysRef}
      portfolioId={data.portfolio.id}
    />
  );
  return (
    <div className="strategy-tear-sheet" data-evidence-status={report.evidence_status} data-comparison-available={comparisonAvailable}>
      <header className="tear-sheet-report-header" id="tear-sheet-summary">
        <div className="tear-sheet-report-identity">
          <span>Selected strategy</span>
          <strong>{strategyLabel}</strong>
        </div>
        <p className="tear-sheet-report-evidence"><b>{report.methodology}</b><span>{report.observations} observations</span><span>{evidenceLabel(report.evidence_status)}</span><span>{comparisonAvailable ? `${benchmarkLabel} aligned` : "Benchmark comparison unavailable."}</span><span>Updated {shortDateTime(data.generated_at)}</span></p>
      </header>

      <nav className="tear-sheet-nav" aria-label="Tear sheet sections">
        {SECTION_LINKS.filter(([id]) => viewMode === "advanced" || BASIC_SECTION_IDS.has(id))
          .map(([id, label]) => <a href={`#${id}`} key={id}>{label}</a>)}
      </nav>

      <PassiveReplicaComparison data={data} />
      <div className="tear-sheet-report-grid">
        <div className="tear-sheet-chart-rail">
          <section className="tear-sheet-report-section" id="tear-sheet-growth" aria-labelledby="tear-sheet-growth-heading">
            <div className="section-heading tear-sheet-section-heading">
              <div><span>Growth</span><h2 id="tear-sheet-growth-heading">Return paths on comparable scales</h2><p>{replicaComparisonAvailable ? "Joint, SPY, and the continuous Replica index use the same complete comparison interval." : "Each panel uses the same reviewed portfolio intervals; comparison panels appear only after full benchmark alignment."}</p></div>
            </div>
            {range !== "all" && growthStart && growthEnd && (
              <p className="performance-range-disclosure" role="status">
                Growth charts show {shortDate(growthStart)} – {shortDate(growthEnd)}. Key statistics and all precomputed tables remain on the full evidence period.
              </p>
            )}
            <ReportChartBlock eyebrow="Cumulative" title={comparisonAvailable ? "Cumulative returns vs benchmark" : "Cumulative strategy return"}>
              <CumulativeReturnChart points={growthPoints} methodology={report.methodology} strategyLabel={strategyLabel} benchmarkLabel={comparisonAvailable ? benchmarkLabel : undefined} replicaPoints={growthReplicaPoints} />
            </ReportChartBlock>
            {interleaveMetrics && metricRailSection}
            <ReportChartBlock eyebrow="Log wealth" title={comparisonAvailable ? "Cumulative returns vs benchmark · log scaled" : "Cumulative strategy return · log scaled"} detail="A true log axis is applied to wealth, not directly to signed return percentages.">
              <LogWealthChart points={growthPoints} methodology={report.methodology} strategyLabel={strategyLabel} benchmarkLabel={comparisonAvailable ? benchmarkLabel : undefined} replicaPoints={growthReplicaPoints} />
            </ReportChartBlock>
            {comparisonAvailable && (
              <ReportChartBlock eyebrow="Matched risk" title="Cumulative returns vs benchmark · volatility matched" detail={replicaComparisonAvailable ? "Choose whether to match the portfolio to SPY or Replica index realized volatility." : "The strategy is rescaled to the benchmark's realized volatility before compounding."}>
                <VolatilityMatchedReturnChart
                  points={growthPoints}
                  methodology={report.methodology}
                  strategyLabel={strategyLabel}
                  benchmarkLabel={benchmarkLabel}
                  benchmarkTargetLabel={data.benchmark.symbol === "SPY" ? "S&P 500 (SPY)" : data.benchmark.symbol}
                  replicaPoints={growthReplicaPoints}
                />
              </ReportChartBlock>
            )}
          </section>

          {viewMode === "advanced" && <section className="tear-sheet-report-section" id="tear-sheet-calendar" aria-labelledby="tear-sheet-calendar-heading">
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
          </section>}

          {viewMode === "advanced" && <section className="tear-sheet-report-section" id="tear-sheet-diagnostics" aria-labelledby="tear-sheet-diagnostics-heading">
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
          </section>}

          {viewMode === "advanced" && <section className="tear-sheet-report-section" id="tear-sheet-drawdowns" aria-labelledby="tear-sheet-drawdowns-heading">
            <div className="section-heading tear-sheet-section-heading">
              <div><span>Drawdowns</span><h2 id="tear-sheet-drawdowns-heading">Loss depth and recovery</h2><p>Ongoing episodes extend through the final observation and are never shown as recovered.</p></div>
            </div>
            <ReportChartBlock eyebrow="Worst periods" title="Strategy · five deepest drawdown episodes">
              <DrawdownPeriodsChart points={report.daily_points} drawdowns={report.worst_drawdowns} methodology={report.methodology} strategyLabel={strategyLabel} />
            </ReportChartBlock>
            <ReportChartBlock eyebrow="Underwater" title="Drawdown from prior peak">
              <UnderwaterChart points={report.daily_points} methodology={report.methodology} strategyLabel={strategyLabel} />
            </ReportChartBlock>
          </section>}

          {viewMode === "advanced" && <section className="tear-sheet-report-section" id="tear-sheet-distribution" aria-labelledby="tear-sheet-distribution-heading">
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
          </section>}
        </div>

        <aside className="tear-sheet-comparison-rail" aria-label="Benchmark and strategy comparison tables">
          {!interleaveMetrics && metricRailSection}

          {viewMode === "advanced" && <section className="comparison-rail-section comparison-rail-section--calendar">
            <RailHeading eyebrow="Calendar years" title={comparisonAvailable ? "EOY returns vs benchmark" : "Annual return evidence"} />
            {comparisonAvailable
              ? <AnnualComparisonTable comparisons={report.annual_comparisons} strategyLabel={strategyLabel} benchmarkLabel={benchmarkShortLabel} />
              : <AnnualReturnsTable returns={report.annual_returns} />}
          </section>}

          {viewMode === "advanced" && <section className="comparison-rail-section comparison-rail-section--trailing">
            <RailHeading eyebrow="Trailing windows" title="Available lookbacks" />
            <TrailingReturnsTable returns={report.trailing_returns} benchmarkReturns={comparisonAvailable ? report.benchmark_trailing_returns : []} strategyLabel={strategyLabel} benchmarkLabel={benchmarkShortLabel} />
          </section>}

          {viewMode === "advanced" && <section className="comparison-rail-section comparison-rail-section--drawdowns">
            <RailHeading eyebrow="Worst periods" title="Worst 10 strategy drawdowns" />
            <DrawdownPeriodsTable drawdowns={report.worst_drawdowns} />
          </section>}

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

      {viewMode === "advanced" && <section className="tear-sheet-section tear-sheet-methodology-section" id="tear-sheet-methodology" aria-labelledby="tear-sheet-methodology-heading">
        <div className="section-heading tear-sheet-section-heading">
          <div><span>Methodology</span><h2 id="tear-sheet-methodology-heading">Evidence gates and analytical boundaries</h2><p>Unavailable values remain visible in the metric rail; these gates explain the exact input or derivation that is missing.</p></div>
        </div>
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
      </section>}
    </div>
  );
}
