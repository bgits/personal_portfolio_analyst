import { LockKeyhole } from "lucide-react";
import { DailyPerformanceChart, PerformanceChart } from "../components/Charts";
import { percent } from "../lib/format";
import type { DashboardData } from "../types";

export function PerformancePage({ data, onUpload }: { data: DashboardData; onUpload: () => void }) {
  const daily = data.daily_returns;
  const monthly = data.performance;
  const latestDailyPoint = daily.points.at(-1);

  return (
    <div className="page-enter">
      <section className="page-heading">
        <div>
          <span>Performance</span>
          <h1>Return evidence, clearly labeled</h1>
          <p>Daily performance appears only after account values and complete cash-flow review pass validation.</p>
        </div>
      </section>
      {daily.available ? (
        <>
          <div className="model-callout model-callout--performance">
            <div><strong>{daily.methodology}</strong><p>{daily.detail}</p></div>
          </div>
          <section className="metric-strip metric-strip--compact">
            <div className="metric"><span>Cumulative return</span><strong>{percent.format(latestDailyPoint?.cumulative_return ?? 0)}</strong><small>{daily.return_observations} daily returns</small></div>
            <div className="metric"><span>Annualized volatility</span><strong>{daily.annualized_volatility == null ? "—" : percent.format(daily.annualized_volatility)}</strong><small>Validated daily series</small></div>
            <div className="metric"><span>Maximum drawdown</span><strong>{daily.max_drawdown == null ? "—" : percent.format(daily.max_drawdown)}</strong><small>From the derived wealth index</small></div>
            <div className="metric"><span>Flow-adjusted dates</span><strong>{daily.external_flow_dates}</strong><small>{daily.evidence_status === "modified_dietz_estimate" ? "Date-level estimates" : "No affected intervals"}</small></div>
          </section>
          <section className="section-block">
            <div className="section-heading"><div><span>Daily history</span><h2>Cash-flow-adjusted portfolio growth</h2><p>{daily.start_date} through {daily.end_date}</p></div></div>
            <DailyPerformanceChart data={data} />
          </section>
        </>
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
