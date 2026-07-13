import { LockKeyhole } from "lucide-react";
import { PerformanceChart } from "../components/Charts";
import { percent } from "../lib/format";
import type { DashboardData } from "../types";

export function PerformancePage({ data, onUpload }: { data: DashboardData; onUpload: () => void }) {
  const performance = data.performance;
  return (
    <div className="page-enter">
      <section className="page-heading">
        <div><span>Performance</span><h1>Return evidence, clearly labeled</h1><p>Performance appears only when the imported history passes continuity and value checks.</p></div>
      </section>
      {!performance.available ? (
        <section className="locked-surface">
          <LockKeyhole size={34} strokeWidth={1.5} />
          <span>Performance unavailable</span>
          <h2>No validated monthly history is attached to this account.</h2>
          <p>{performance.detail}</p>
          <button className="primary-button" onClick={onUpload}>Import account with history</button>
        </section>
      ) : (
        <>
          <div className="model-callout model-callout--performance">
            <div><strong>{performance.methodology}</strong><p>{performance.detail}</p></div>
          </div>
          <section className="metric-strip metric-strip--compact">
            <div className="metric"><span>Cumulative estimate</span><strong>{percent.format(performance.cumulative_return ?? 0)}</strong><small>{performance.periods} monthly periods</small></div>
            <div className="metric"><span>Annualized estimate</span><strong>{percent.format(performance.annualized_return ?? 0)}</strong><small>Flow-adjusted</small></div>
            <div className="metric"><span>Annualized volatility</span><strong>{percent.format(performance.annualized_volatility ?? 0)}</strong><small>Monthly observations</small></div>
            <div className="metric"><span>Maximum drawdown</span><strong>{percent.format(performance.max_drawdown ?? 0)}</strong><small>From estimated series</small></div>
          </section>
          <section className="section-block">
            <div className="section-heading"><div><span>Movement</span><h2>Estimated portfolio and benchmark growth</h2></div></div>
            <PerformanceChart data={data} />
          </section>
        </>
      )}
    </div>
  );
}
