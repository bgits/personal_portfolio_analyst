import { useMemo, useState } from "react";
import { OptimizationChart } from "../components/Charts";
import { currency, percent } from "../lib/format";
import type { DashboardData } from "../types";

export function RebalancePage({ data }: { data: DashboardData }) {
  const [method, setMethod] = useState(data.optimizations[0]?.method ?? "gmv");
  const selected = useMemo(
    () => data.optimizations.find((optimization) => optimization.method === method) ?? data.optimizations[0],
    [data.optimizations, method],
  );
  return (
    <div className="page-enter">
      <section className="page-heading">
        <div><span>Rebalance Lab</span><h1>Risk-first transition paths</h1><p>Compare modeled destinations under a 27% one-way turnover budget. Nothing here is an executable trade instruction.</p></div>
      </section>
      {selected ? (
        <>
          <div className="segmented-control" aria-label="Optimization method">
            {data.optimizations.map((optimization) => (
              <button key={optimization.method} className={method === optimization.method ? "active" : ""} onClick={() => setMethod(optimization.method)}>
                {optimization.method.toUpperCase()}
              </button>
            ))}
          </div>
          <section className="metric-strip metric-strip--compact">
            <div className="metric"><span>Method</span><strong>{selected.method.toUpperCase()}</strong><small>{selected.solver_success ? "Solver completed" : "Review required"}</small></div>
            <div className="metric"><span>Modeled volatility</span><strong>{percent.format(selected.modeled_volatility)}</strong><small>{data.risk.evidence.status === "historical_adjusted_returns" ? "Historical covariance" : "Proxy covariance"}</small></div>
            <div className="metric"><span>One-way turnover</span><strong>{percent.format(selected.turnover)}</strong><small>Transition limit</small></div>
          </section>
          <section className="two-column-section two-column-section--rebalance">
            <article className="section-block section-block--wide">
              <div className="section-heading"><div><span>Capital path</span><h2>{selected.label}</h2></div></div>
              <OptimizationChart optimization={selected} />
            </article>
            <article className="section-block trade-list">
              <div className="section-heading"><div><span>Largest changes</span><h2>Illustrative deltas</h2></div></div>
              {selected.target_weights.slice(0, 8).map((target) => (
                <div className="trade-row" key={target.symbol}>
                  <div><strong>{target.symbol}</strong><span>{percent.format(target.current_weight)} → {percent.format(target.target_weight)}</span></div>
                  <b className={target.change_value < 0 ? "negative" : "positive"}>{target.change_value < 0 ? "−" : "+"}{currency.format(Math.abs(target.change_value))}</b>
                </div>
              ))}
            </article>
          </section>
        </>
      ) : <div className="empty-state">Risk transitions require at least two supported positive-value holdings.</div>}
    </div>
  );
}
