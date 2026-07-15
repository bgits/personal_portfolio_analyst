import { CalendarDays, LockKeyhole, Target } from "lucide-react";
import { PerformanceChart } from "../components/Charts";
import { StrategyTearSheet } from "../components/performance/StrategyTearSheet";
import { percent, shortDate } from "../lib/format";
import type { DashboardData } from "../types";

export function PerformancePage({ data, onUpload }: { data: DashboardData; onUpload: () => void }) {
  const daily = data.daily_returns;
  const monthly = data.performance;
  const fullTearSheet = daily.available && data.tear_sheet.available;

  return (
    <div className="page-enter">
      {fullTearSheet && (
        <section className="performance-goal" aria-label="Product goal">
          <Target size={22} />
          <p><strong>Goal:</strong> Decide whether stock picking is outperforming a comparable passive benchmark after accounting for risk — and whether the evidence justifies the added time and effort.</p>
        </section>
      )}
      <section className={fullTearSheet ? "page-heading page-heading--performance" : "page-heading"}>
        <div>
          <span>{fullTearSheet ? "Strategy tear sheet" : "Performance"}</span>
          <h1>{fullTearSheet ? "Are you beating passive?" : "Return evidence, clearly labeled"}</h1>
          <p>{fullTearSheet ? "Compare your strategy with the configured passive proxy, then inspect whether the return edge survived risk and drawdowns." : "Daily performance appears only after account values and complete cash-flow review pass validation."}</p>
        </div>
        <div className="page-heading-actions">
          {fullTearSheet && data.tear_sheet.start_date && data.tear_sheet.end_date && (
            <div className="period-chip" aria-label={`Report period ${shortDate(data.tear_sheet.start_date)} through ${shortDate(data.tear_sheet.end_date)}`}>
              <CalendarDays size={18} />
              <span>{shortDate(data.tear_sheet.start_date)} – {shortDate(data.tear_sheet.end_date)}</span>
            </div>
          )}
          {data.portfolio.is_demo && <div className="demo-badge">Illustrative data</div>}
        </div>
      </section>
      {daily.available && !data.tear_sheet.available ? (
        <section className="locked-surface">
          <LockKeyhole size={34} strokeWidth={1.5} />
          <span>Strategy tear sheet unavailable</span>
          <h2>The attached daily series did not pass tear-sheet validation.</h2>
          <p>{data.tear_sheet.detail} Re-import reviewed evidence before relying on performance statistics.</p>
          <button className="primary-button" onClick={onUpload}>Re-import reviewed evidence</button>
        </section>
      ) : daily.available ? (
        <StrategyTearSheet data={data} />
      ) : monthly.available ? (
        <>
          <p className="performance-evidence-line">
            <strong>{monthly.methodology}</strong>
            <span> · {monthly.detail} Add Codex-reviewed daily evidence for a higher-frequency series.</span>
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
          <h2>Use Codex to collect and reconcile the required Fidelity evidence.</h2>
          <p>{daily.detail} Codex will collect positions, account values, and complete activity coverage, then stop for any transfer that needs your review.</p>
          <button className="primary-button" onClick={onUpload}>Set up with Codex</button>
        </section>
      )}
    </div>
  );
}
