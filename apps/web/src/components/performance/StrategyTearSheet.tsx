import { CheckCircle2, CircleAlert } from "lucide-react";
import { formatTearSheetValue, shortDate, shortDateTime } from "../../lib/format";
import { tearSheetStatusLabel } from "../../lib/tearSheet";
import type { DashboardData, TearSheetMetric } from "../../types";
import { MonthlyReturnHeatmap } from "./MonthlyReturnHeatmap";
import { PerformanceMetricCatalog } from "./PerformanceMetricCatalog";
import {
  AnnualReturnChart,
  CumulativeReturnChart,
  MonthlyHistogramChart,
  RollingMetricChart,
  UnderwaterChart,
} from "./TearSheetCharts";
import {
  AnnualReturnsTable,
  DistributionRanges,
  DrawdownPeriodsTable,
  ExtremesTable,
  TrailingReturnsTable,
} from "./TearSheetTables";

const HEADLINE_KEYS = [
  ["cumulative_return", "total_return"],
  ["cagr", "annualized_return"],
  ["annualized_volatility", "volatility"],
  ["max_drawdown", "maximum_drawdown"],
  ["positive_month_rate", "positive_months", "monthly_win_rate"],
];

const SECTION_LINKS = [
  ["tear-sheet-summary", "Summary"],
  ["tear-sheet-drawdowns", "Drawdowns"],
  ["tear-sheet-diagnostics", "Rolling diagnostics"],
  ["tear-sheet-periods", "Period returns"],
  ["tear-sheet-distribution", "Distribution"],
  ["tear-sheet-metrics", "Metrics & gates"],
];

function selectHeadlineMetrics(metrics: TearSheetMetric[]): TearSheetMetric[] {
  const selected: TearSheetMetric[] = [];
  HEADLINE_KEYS.forEach((keys) => {
    const metric = keys.map((key) => metrics.find((item) => item.key === key)).find(Boolean);
    if (metric && !selected.includes(metric)) selected.push(metric);
  });
  metrics.forEach((metric) => {
    if (selected.length < 5 && metric.status === "available" && !selected.includes(metric)) selected.push(metric);
  });
  return selected.slice(0, 5);
}

function evidenceLabel(status: DashboardData["tear_sheet"]["evidence_status"]): string {
  if (status === "modified_dietz_estimate") return "Date-level flow estimates";
  if (status === "cash_flow_reviewed") return "Cash-flow reviewed";
  return "Unavailable";
}

export function StrategyTearSheet({ data }: { data: DashboardData }) {
  const report = data.tear_sheet;
  const headlineMetrics = selectHeadlineMetrics(report.metrics);
  const unavailableGates = report.gates.filter((gate) => !gate.available);
  const metricLabels = new Map(report.metrics.map((metric) => [metric.key, metric.label]));
  const affectedMetricLabel = (key: string) => metricLabels.get(key)
    ?? key.replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase());
  const EvidenceIcon = report.evidence_status === "modified_dietz_estimate" ? CircleAlert : CheckCircle2;

  return (
    <div className="strategy-tear-sheet" data-evidence-status={report.evidence_status}>
      <div className="model-callout model-callout--performance tear-sheet-methodology">
        <EvidenceIcon size={20} />
        <div>
          <strong>{report.methodology}</strong>
          <p>{report.detail}</p>
        </div>
      </div>

      <nav className="tear-sheet-nav" aria-label="Tear sheet sections">
        {SECTION_LINKS.map(([id, label]) => <a href={`#${id}`} key={id}>{label}</a>)}
      </nav>

      <section className="tear-sheet-section" id="tear-sheet-summary" aria-labelledby="tear-sheet-summary-heading">
        <div className="section-heading tear-sheet-section-heading">
          <div><span>Summary</span><h2 id="tear-sheet-summary-heading">Return path at a glance</h2><p>All results use the same complete reviewed daily series.</p></div>
        </div>
        {headlineMetrics.length > 0 && (
          <div className="metric-strip metric-strip--tear-sheet" aria-label="Headline performance metrics">
            {headlineMetrics.map((metric) => (
              <div className="metric" key={metric.key}>
                <span>{metric.label}</span>
                <strong>{formatTearSheetValue(metric.value, metric.format)}</strong>
                <small>{metric.status === "available" ? metric.detail : tearSheetStatusLabel(metric.status)}</small>
              </div>
            ))}
          </div>
        )}
        <div className="tear-sheet-summary-grid">
          <article className="tear-sheet-panel">
            <div className="section-heading section-heading--compact"><div><span>Growth</span><h3>Cash-flow-adjusted cumulative return</h3></div></div>
            <CumulativeReturnChart
              points={report.daily_points}
              methodology={report.methodology}
              benchmarkLabel={data.benchmark.available ? `${data.benchmark.name} (${data.benchmark.symbol})` : undefined}
            />
          </article>
          <aside className="tear-sheet-evidence" aria-label="Tear sheet evidence coverage">
            <div><span>Evidence</span><h3>Report coverage</h3></div>
            <dl>
              <div><dt>Coverage</dt><dd>{report.start_date && report.end_date ? `${shortDate(report.start_date)} – ${shortDate(report.end_date)}` : "Unavailable"}</dd></div>
              <div><dt>Observations</dt><dd>{report.observations}</dd></div>
              <div><dt>Return intervals</dt><dd>{data.daily_returns.return_observations}</dd></div>
              <div><dt>Flow-adjusted dates</dt><dd>{data.daily_returns.external_flow_dates}</dd></div>
              <div><dt>Evidence status</dt><dd>{evidenceLabel(report.evidence_status)}</dd></div>
              <div><dt>Benchmark</dt><dd>{data.benchmark.available ? `${data.benchmark.symbol} · ${data.benchmark.provider}` : "Unavailable"}</dd></div>
              <div><dt>Generated</dt><dd>{shortDateTime(data.generated_at)}</dd></div>
            </dl>
            <p>{unavailableGates.length} input gate{unavailableGates.length === 1 ? "" : "s"} keep dependent metrics unavailable.</p>
          </aside>
        </div>
      </section>

      <section className="tear-sheet-section" id="tear-sheet-drawdowns" aria-labelledby="tear-sheet-drawdowns-heading">
        <div className="section-heading tear-sheet-section-heading">
          <div><span>Drawdowns</span><h2 id="tear-sheet-drawdowns-heading">Loss depth and recovery</h2><p>Depth is measured from the prior cumulative-return peak; ongoing episodes are never shown as recovered.</p></div>
        </div>
        <UnderwaterChart points={report.daily_points} methodology={report.methodology} />
        <div className="tear-sheet-table-block">
          <div className="section-heading section-heading--compact"><div><span>Worst periods</span><h3>Largest drawdown episodes</h3></div></div>
          <DrawdownPeriodsTable drawdowns={report.worst_drawdowns} />
        </div>
      </section>

      <section className="tear-sheet-section" id="tear-sheet-diagnostics" aria-labelledby="tear-sheet-diagnostics-heading">
        <div className="section-heading tear-sheet-section-heading">
          <div><span>Rolling diagnostics</span><h2 id="tear-sheet-diagnostics-heading">Return and variability through time</h2><p>These are overlapping observation windows, not independent calendar-year or quarter results.</p></div>
        </div>
        <div className="tear-sheet-two-up">
          <article className="tear-sheet-panel">
            <div className="section-heading section-heading--compact"><div><span>Return</span><h3>Rolling 252-observation return</h3></div></div>
            <RollingMetricChart
              points={report.daily_points}
              field="rolling_return_252"
              title="Rolling 252-observation return"
              description="Compounded return over each overlapping 252-return window."
              methodology={report.methodology}
              id="rolling-return-chart"
            />
          </article>
          <article className="tear-sheet-panel">
            <div className="section-heading section-heading--compact"><div><span>Variability</span><h3>Rolling 63-observation volatility</h3></div></div>
            <RollingMetricChart
              points={report.daily_points}
              field="rolling_volatility_63"
              title="Rolling 63-observation volatility"
              description="Annualized sample volatility over each overlapping 63-return window."
              methodology={report.methodology}
              id="rolling-volatility-chart"
            />
          </article>
        </div>
      </section>

      <section className="tear-sheet-section" id="tear-sheet-periods" aria-labelledby="tear-sheet-periods-heading">
        <div className="section-heading tear-sheet-section-heading">
          <div><span>Period returns</span><h2 id="tear-sheet-periods-heading">Calendar pattern and trailing windows</h2><p>Signed values and partial-period markers remain visible independently of color.</p></div>
        </div>
        <article className="tear-sheet-panel tear-sheet-panel--heatmap">
          <div className="section-heading section-heading--compact"><div><span>Monthly returns</span><h3>Return heatmap</h3></div></div>
          <MonthlyReturnHeatmap returns={report.monthly_returns} />
          <p className="chart-disclosure">{report.methodology}</p>
        </article>
        <div className="tear-sheet-two-up tear-sheet-calendar-grid">
          <article className="tear-sheet-panel">
            <div className="section-heading section-heading--compact"><div><span>Calendar years</span><h3>Annual returns</h3></div></div>
            <AnnualReturnChart returns={report.annual_returns} methodology={report.methodology} />
          </article>
          <article className="tear-sheet-panel">
            <div className="section-heading section-heading--compact"><div><span>Calendar detail</span><h3>Annual return evidence</h3></div></div>
            <AnnualReturnsTable returns={report.annual_returns} />
          </article>
        </div>
        <div className="tear-sheet-table-block">
          <div className="section-heading section-heading--compact"><div><span>Trailing returns</span><h3>Available lookback windows</h3><p>Annualization is shown only where the backend coverage gate supports it.</p></div></div>
          <TrailingReturnsTable returns={report.trailing_returns} />
        </div>
      </section>

      <section className="tear-sheet-section" id="tear-sheet-distribution" aria-labelledby="tear-sheet-distribution-heading">
        <div className="section-heading tear-sheet-section-heading">
          <div><span>Distribution</span><h2 id="tear-sheet-distribution-heading">Return shape across observation horizons</h2><p>These describe return periods, not entries, exits, or completed trades.</p></div>
        </div>
        <div className="tear-sheet-two-up">
          <article className="tear-sheet-panel">
            <div className="section-heading section-heading--compact"><div><span>Monthly distribution</span><h3>Frequency by return range</h3></div></div>
            <MonthlyHistogramChart bins={report.monthly_histogram} methodology={report.methodology} />
          </article>
          <article className="tear-sheet-panel">
            <div className="section-heading section-heading--compact"><div><span>Quantiles</span><h3>Observed horizon ranges</h3><p>Rows with fewer than two observations remain visibly insufficient.</p></div></div>
            <DistributionRanges distributions={report.distributions} />
          </article>
        </div>
        <div className="tear-sheet-table-block">
          <div className="section-heading section-heading--compact"><div><span>Extremes</span><h3>Best and worst observed periods</h3></div></div>
          <ExtremesTable extremes={report.extremes} />
        </div>
      </section>

      <section className="tear-sheet-section" id="tear-sheet-metrics" aria-labelledby="tear-sheet-metrics-heading">
        <div className="section-heading tear-sheet-section-heading">
          <div><span>Metrics & gates</span><h2 id="tear-sheet-metrics-heading">Complete analytical catalog</h2><p>Unavailable values stay in context with the exact input or derivation that is missing.</p></div>
        </div>
        <PerformanceMetricCatalog metrics={report.metrics} />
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
          <p><b>{report.methodology}.</b> {report.detail} Positive-period rates, streaks, payoff ratios, and profit factors describe return observations, not trades. Sharpe-family metrics use the disclosed fixed 4% annual effective risk-free assumption. {data.benchmark.available ? `${data.benchmark.detail} Benchmark-relative metrics use identical aligned intervals.` : "Benchmark-relative metrics remain unavailable until aligned evidence is attached."} Target-return-, trade-, and exposure-dependent results remain unavailable.</p>
        </footer>
      </section>
    </div>
  );
}
