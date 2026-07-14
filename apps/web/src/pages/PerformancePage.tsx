import { LockKeyhole } from "lucide-react";
import { PerformanceChart } from "../components/Charts";
import { StrategyTearSheet } from "../components/performance/StrategyTearSheet";
import { percent } from "../lib/format";
import type { DashboardData } from "../types";

export function PerformancePage({ data, onUpload }: { data: DashboardData; onUpload: () => void }) {
  const daily = data.daily_returns;
  const monthly = data.performance;
  const fullTearSheet = daily.available && data.tear_sheet.available;

  return (
    <div className="page-enter">
      <section className="page-heading">
        <div>
          <span>Performance</span>
          <h1>{fullTearSheet ? "Strategy tear sheet" : "Return evidence, clearly labeled"}</h1>
          <p>{fullTearSheet ? "Growth, drawdowns, period behavior, and analytical limits from the complete reviewed daily series." : "Daily performance appears only after account values and complete cash-flow review pass validation."}</p>
        </div>
        {data.portfolio.is_demo && <div className="demo-badge">Illustrative data</div>}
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
          <div className="model-callout model-callout--performance">
            <div><strong>{monthly.methodology}</strong><p>{monthly.detail} Add Codex-reviewed daily evidence for a higher-frequency series.</p></div>
          </div>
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
