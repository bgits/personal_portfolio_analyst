import { ArrowUpRight, Check, X } from "lucide-react";
import { CapabilityStrip } from "../components/CapabilityStrip";
import { AllocationChart, ConcentrationChart } from "../components/Charts";
import { HoldingsTable } from "../components/HoldingsTable";
import { MetricStrip } from "../components/MetricStrip";
import {
  ActiveVsPassiveDecisionSummary,
  ActiveVsPassiveEvidenceGate,
  ActiveVsPassiveIntro,
} from "../components/performance/ActiveVsPassiveDecision";
import type { DashboardData, HoldingMetric, PortfolioUpdatePreview } from "../types";

export function OverviewPage({
  data,
  onSelect,
  onUpload,
  updateSummary,
  onDismissUpdateSummary,
}: {
  data: DashboardData;
  onSelect: (holding: HoldingMetric) => void;
  onUpload: () => void;
  updateSummary?: PortfolioUpdatePreview | null;
  onDismissUpdateSummary?: () => void;
}) {
  const decisionEvidenceAvailable = data.daily_returns.available && data.tear_sheet.available;
  return (
    <div className="page-enter">
      {updateSummary && (
        <section className="update-result" aria-label="What changed in this portfolio update">
          <div className="update-result__icon"><Check size={19} /></div>
          <div>
            <span>Revision {updateSummary.next_revision_number} accepted</span>
            <h2>What changed?</h2>
            <p>
              {updateSummary.added_valuation_dates} new valuation days · {updateSummary.holdings_added.length} holdings added · {updateSummary.holdings_removed.length} removed · {updateSummary.holdings_changed.length} changed
            </p>
            {updateSummary.reused_cash_flow_decisions > 0 && (
              <small>{updateSummary.reused_cash_flow_decisions} exact prior cash-flow {updateSummary.reused_cash_flow_decisions === 1 ? "decision was" : "decisions were"} safely reused.</small>
            )}
          </div>
          <button className="icon-button" onClick={onDismissUpdateSummary} aria-label="Dismiss update summary"><X size={17} /></button>
        </section>
      )}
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
        <HoldingsTable holdings={data.holdings} onSelect={onSelect} portfolioId={data.portfolio.id} />
      </section>
    </div>
  );
}
