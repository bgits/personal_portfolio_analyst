import { CircleAlert } from "lucide-react";
import { RiskContributionChart } from "../components/Charts";
import { percent } from "../lib/format";
import type { DashboardData } from "../types";

export function RiskPage({ data }: { data: DashboardData }) {
  const topRisk = data.holdings
    .filter((holding) => holding.risk_contribution != null)
    .sort((a, b) => (b.risk_contribution ?? 0) - (a.risk_contribution ?? 0));
  return (
    <div className="page-enter">
      <section className="page-heading">
        <div><span>Risk</span><h1>Modeled risk contribution</h1><p>See which positions dominate the proxy covariance model—and where evidence remains thin.</p></div>
        <div className="model-badge">{data.risk.model}</div>
      </section>
      <div className="model-callout">
        <CircleAlert size={19} />
        <div><strong>This is a proxy, not historical covariance.</strong><p>{data.risk.detail} Coverage is {percent.format(data.risk.coverage)} of positive portfolio value.</p></div>
      </div>
      <section className="two-column-section two-column-section--risk">
        <article className="section-block section-block--wide">
          <div className="section-heading"><div><span>Risk concentration</span><h2>Share of modeled portfolio variance</h2></div></div>
          {data.risk.available ? <RiskContributionChart data={data} /> : <div className="empty-state">Risk analysis is unavailable for this snapshot.</div>}
        </article>
        <article className="section-block ranked-list">
          <div className="section-heading"><div><span>Largest contributors</span><h2>Risk rank</h2></div></div>
          {topRisk.slice(0, 8).map((holding, index) => (
            <div className="rank-row" key={holding.symbol}>
              <span>{String(index + 1).padStart(2, "0")}</span>
              <strong>{holding.symbol}</strong>
              <div className="rank-track"><i style={{ width: percent.format(holding.risk_contribution ?? 0) }} /></div>
              <b>{percent.format(holding.risk_contribution ?? 0)}</b>
            </div>
          ))}
        </article>
      </section>
    </div>
  );
}
