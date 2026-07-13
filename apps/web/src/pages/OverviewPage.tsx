import { ArrowUpRight } from "lucide-react";
import { AllocationChart, ConcentrationChart } from "../components/Charts";
import { HoldingsTable } from "../components/HoldingsTable";
import { MetricStrip } from "../components/MetricStrip";
import type { DashboardData, HoldingMetric } from "../types";

export function OverviewPage({ data, onSelect }: { data: DashboardData; onSelect: (holding: HoldingMetric) => void }) {
  return (
    <div className="page-enter">
      <section className="page-heading">
        <div>
          <span>Portfolio overview</span>
          <h1>{data.portfolio.name}</h1>
          <p>Capital structure, concentration, and modeled risk from the latest normalized snapshot.</p>
        </div>
        {data.portfolio.is_demo && <div className="demo-badge">Illustrative data</div>}
      </section>
      <MetricStrip data={data} />
      <section className="two-column-section">
        <article className="section-block section-block--wide">
          <div className="section-heading">
            <div><span>Capital concentration</span><h2>Where the portfolio is actually concentrated</h2></div>
            <small>Top five · {(data.concentration.top_five_weight * 100).toFixed(1)}%</small>
          </div>
          <ConcentrationChart data={data} />
        </article>
        <article className="section-block">
          <div className="section-heading">
            <div><span>Allocation</span><h2>Current composition</h2></div>
          </div>
          <AllocationChart data={data} />
        </article>
      </section>
      <section className="section-block holdings-section">
        <div className="section-heading">
          <div><span>Holdings</span><h2>Position detail</h2><p>Select a holding to inspect its modeled contribution.</p></div>
          <button className="text-button" onClick={() => window.print()}>Full report <ArrowUpRight size={15} /></button>
        </div>
        <HoldingsTable holdings={data.holdings} onSelect={onSelect} />
      </section>
    </div>
  );
}
