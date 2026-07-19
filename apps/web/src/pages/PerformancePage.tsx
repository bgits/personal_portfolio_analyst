import { CalendarDays, LockKeyhole } from "lucide-react";
import { PerformanceChart } from "../components/Charts";
import { StrategyTearSheet } from "../components/performance/StrategyTearSheet";
import { percent, shortDate } from "../lib/format";
import { investorEvidenceCopy } from "../lib/presentationCopy";
import type {
  DashboardData,
  PerformanceRange,
} from "../types";

const RANGE_LABELS: Record<PerformanceRange, string> = {
  all: "All history",
  "1y": "1 year",
  "3y": "3 years",
  "5y": "5 years",
};

export function PerformancePage({
  data,
  onUpload,
  range = "all",
  onRangeChange = () => undefined,
}: {
  data: DashboardData;
  onUpload: () => void;
  range?: PerformanceRange;
  onRangeChange?: (range: PerformanceRange) => void;
}) {
  const daily = data.daily_returns;
  const monthly = data.performance;
  const fullTearSheet = daily.available && data.tear_sheet.available;

  return (
    <div className="page-enter">
      <section
        className={fullTearSheet ? "page-heading page-heading--performance" : "page-heading"}
        id="performance-overview"
        tabIndex={-1}
      >
        <div>
          <span>{fullTearSheet ? "Performance report" : "Performance"}</span>
          <h1>{fullTearSheet ? "Performance details" : "Return evidence, clearly labeled"}</h1>
          <p>{fullTearSheet ? "Inspect the complete return path and compare every supported risk and return metric with the configured passive proxy." : "Daily performance appears only after account values and complete cash-flow review pass validation."}</p>
        </div>
        <div className="page-heading-actions">
          {fullTearSheet && (
            <label className="performance-range-control">
              <span>Growth chart range</span>
              <select
                aria-label="Performance date range"
                value={range}
                onChange={(event) => onRangeChange(event.target.value as PerformanceRange)}
              >
                {Object.entries(RANGE_LABELS).map(([value, label]) => (
                  <option value={value} key={value}>{label}</option>
                ))}
              </select>
            </label>
          )}
          {fullTearSheet && data.tear_sheet.start_date && data.tear_sheet.end_date && (
            <div className="period-chip" aria-label={`Report period ${shortDate(data.tear_sheet.start_date)} through ${shortDate(data.tear_sheet.end_date)}`}>
              <CalendarDays size={18} />
              <span>{shortDate(data.tear_sheet.start_date)} – {shortDate(data.tear_sheet.end_date)}</span>
            </div>
          )}
          {data.portfolio.is_demo && (
            <div className="demo-badge">
              {daily.evidence_status === "hypothetical_historical" ? "Historical simulation" : "Illustrative data"}
            </div>
          )}
        </div>
      </section>
      {daily.available && !data.tear_sheet.available ? (
        <section className="locked-surface">
          <LockKeyhole size={34} strokeWidth={1.5} />
          <span>Performance report unavailable</span>
          <h2>The attached daily history did not pass the performance checks.</h2>
          <p>{investorEvidenceCopy(data.tear_sheet.detail)} Re-import the daily account history before relying on performance statistics.</p>
          <button className="primary-button" onClick={onUpload}>Re-import daily history</button>
        </section>
      ) : daily.available ? (
        <StrategyTearSheet data={data} range={range} />
      ) : monthly.available ? (
        <>
          <p className="performance-evidence-line">
            <span>{investorEvidenceCopy(monthly.detail)} Add complete daily portfolio values and cash flows for daily results.</span>
          </p>
          <section className="metric-strip metric-strip--compact">
            <div className="metric"><span>Cumulative estimate</span><strong>{percent.format(monthly.cumulative_return ?? 0)}</strong><small>{monthly.periods} monthly periods</small></div>
            <div className="metric"><span>Annualized estimate</span><strong>{percent.format(monthly.annualized_return ?? 0)}</strong><small>Flow-adjusted</small></div>
            <div className="metric"><span>Annualized volatility</span><strong>{percent.format(monthly.annualized_volatility ?? 0)}</strong><small>Monthly observations</small></div>
            <div className="metric"><span>Maximum drawdown</span><strong>{percent.format(monthly.max_drawdown ?? 0)}</strong><small>From estimated series</small></div>
          </section>
          <section className="section-block">
            <div className="section-heading"><div><span>Monthly estimate</span><h2>Estimated portfolio and benchmark growth</h2></div></div>
            <PerformanceChart data={data} />
          </section>
        </>
      ) : (
        <section className="locked-surface">
          <LockKeyhole size={34} strokeWidth={1.5} />
          <span>Daily performance unavailable</span>
          <h2>Use guided import to collect and check the required Fidelity information.</h2>
          <p>{investorEvidenceCopy(daily.detail)} The assistant collects positions, account values, and activity history, then asks you to review any transfers.</p>
          <button className="primary-button" onClick={onUpload}>Set up account</button>
        </section>
      )}
    </div>
  );
}
