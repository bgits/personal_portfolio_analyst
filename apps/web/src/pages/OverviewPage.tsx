import { ArrowUpRight } from "lucide-react";
import { CapabilityStrip } from "../components/CapabilityStrip";
import { AllocationChart, ConcentrationChart } from "../components/Charts";
import { HoldingsTable } from "../components/HoldingsTable";
import { MetricStrip } from "../components/MetricStrip";
import {
  ActiveVsPassiveDecisionSummary,
  ActiveVsPassiveEvidenceGate,
  ActiveVsPassiveIntro,
} from "../components/performance/ActiveVsPassiveDecision";
import type { DashboardData, HoldingMetric } from "../types";

export function OverviewPage({
  data,
  onSelect,
  onUpload,
}: {
  data: DashboardData;
  onSelect: (holding: HoldingMetric) => void;
  onUpload: () => void;
}) {
  const decisionEvidenceAvailable = data.daily_returns.available && data.tear_sheet.available;
  return (
    <div className="page-enter">
      <ActiveVsPassiveIntro data={data} />
      {decisionEvidenceAvailable
        ? <ActiveVsPassiveDecisionSummary data={data} />
        : <ActiveVsPassiveEvidenceGate data={data} onUpload={onUpload} />}
      <section className="page-heading page-heading--snapshot">
        <div>
          <span>Current portfolio snapshot</span>
          <h2>{data.portfolio.name}</h2>
          <p>Capital structure, concentration, and modeled risk from the latest normalized snapshot.</p>
        </div>
      </section>
      <CapabilityStrip capabilities={data.capabilities} />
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
