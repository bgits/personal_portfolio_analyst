import { CircleAlert } from "lucide-react";
import { CapitalVsRiskChart } from "../components/Charts";
import { RiskContributorTable } from "../components/risk/RiskContributorTable";
import { RiskDecisionStrip } from "../components/risk/RiskDecisionStrip";
import { RiskEvidencePanel } from "../components/risk/RiskEvidencePanel";
import { RiskMatrixPanel } from "../components/risk/RiskMatrixPanel";
import { RiskStressPanel } from "../components/risk/RiskStressPanel";
import { percent } from "../lib/format";
import { hideMarketDataVendor } from "../lib/presentationCopy";
import type {
  DashboardData,
  HoldingMetric,
  RiskMatrix,
  SecurityHistorySyncResult,
} from "../types";

export function RiskPage({
  data,
  onSelect,
  onRefreshHistory,
  onLoadFullRiskMatrix,
  historyRefreshBusy = false,
  historyRefreshResult = null,
  historyRefreshError = null,
}: {
  data: DashboardData;
  onSelect: (holding: HoldingMetric) => void;
  onRefreshHistory?: () => void;
  onLoadFullRiskMatrix?: () => Promise<RiskMatrix>;
  historyRefreshBusy?: boolean;
  historyRefreshResult?: SecurityHistorySyncResult | null;
  historyRefreshError?: string | null;
}) {
  const confidence = data.risk.evidence.confidence;
  const isHistorical = data.risk.evidence.status === "historical_adjusted_returns";
  const historyPreparation = data.analysis_preparation?.tasks.find(
    (task) => task.key === "security_history",
  );
  const automaticHistoryActive = historyPreparation
    ? ["queued", "running", "paused"].includes(historyPreparation.status)
    : false;

  return (
    <div className="page-enter risk-page">
      <section className="page-heading">
        <div>
          <span>Risk</span>
          <h1>Modeled risk contribution</h1>
          <p>See what dominates the current covariance model, why it ranks highly, and how much evidence supports the result.</p>
        </div>
        <div className="risk-heading-meta" aria-label="Risk model and confidence">
          <div className="model-badge">{data.risk.model}</div>
          <div className={`confidence-badge confidence-badge--${confidence ?? "none"}`}>
            {confidence ? `${capitalize(confidence)} confidence` : "Confidence unavailable"}
          </div>
        </div>
      </section>

      {!data.risk.available ? (
        <>
          <UnavailableRisk data={data} />
          <RiskEvidencePanel risk={data.risk} snapshotDate={data.portfolio.snapshot_date} />
        </>
      ) : (
        <>
          <div className="model-callout model-callout--risk">
            <CircleAlert size={19} />
            <div>
              <strong>{isHistorical ? "Historical adjusted-return covariance." : "Proxy assumptions; historical gates were not met."}</strong>
              <p>{hideMarketDataVendor(data.risk.detail)} The model covers {percent.format(data.risk.coverage)} of total positive portfolio value. {isHistorical ? "Excluded assets are not filled or assigned proxy rows." : "Type-level rules make the ranking primarily a concentration signal, not company-specific measured risk."}</p>
            </div>
          </div>

          <HistoryRefreshStatus
            result={historyRefreshResult}
            error={historyRefreshError}
          />

          <RiskDecisionStrip data={data} />

          <section className="risk-analysis-section" aria-labelledby="risk-concentration-heading">
            <div className="section-heading risk-section-heading">
              <div>
                <span>Risk concentration</span>
                <h2 id="risk-concentration-heading">Modeled capital vs modeled variance</h2>
                <p>Compare each position within the covered slice. A positive gap means modeled risk exceeds modeled capital.</p>
              </div>
            </div>
            <CapitalVsRiskChart data={data} />
            <div className="risk-table-heading">
              <div>
                <span>All modeled positions</span>
                <h3>Inspect what drives each contribution</h3>
              </div>
              <p>Select a row for a plain-language explanation.</p>
            </div>
            <RiskContributorTable
              holdings={data.holdings}
              onSelect={onSelect}
              risk={data.risk}
              onRefreshHistory={automaticHistoryActive ? undefined : onRefreshHistory}
              historyRefreshBusy={historyRefreshBusy}
            />
          </section>

          <RiskMatrixPanel risk={data.risk} onLoadFullMatrix={onLoadFullRiskMatrix} />
          <RiskStressPanel scenarios={data.risk.stress_scenarios} coverage={data.risk.coverage} />
          <RiskEvidencePanel risk={data.risk} snapshotDate={data.portfolio.snapshot_date} />
        </>
      )}
    </div>
  );
}

function HistoryRefreshStatus({
  result,
  error,
}: {
  result: SecurityHistorySyncResult | null;
  error: string | null;
}) {
  if (error) {
    return <div className="risk-history-status risk-history-status--error" role="alert">History refresh failed · {hideMarketDataVendor(error)}</div>;
  }
  if (!result) return null;
  const hasProblem = result.status === "partial" || result.status === "failed" || result.status === "disabled";
  return (
    <div
      className={hasProblem ? "risk-history-status risk-history-status--warning" : "risk-history-status"}
      role={hasProblem ? "alert" : "status"}
    >
      <strong>{historyRefreshLabel(result)}</strong>
      <span>
        {result.refreshed_assets} fetched · {result.cached_assets} reused · {result.failed_assets} failed · {result.deferred_assets} deferred
      </span>
    </div>
  );
}

function historyRefreshLabel(result: SecurityHistorySyncResult): string {
  if (result.status === "refreshed") return "Security history refresh complete";
  if (result.status === "cached") return "Security history was already complete";
  if (result.status === "partial") return "Security history refresh paused; retry when quota is available";
  if (result.status === "disabled") return "Security history provider is not configured";
  if (result.status === "no_assets") return "No eligible assets need security history";
  return "Security history refresh failed";
}

function UnavailableRisk({ data }: { data: DashboardData }) {
  const exclusions = data.holdings.filter(
    (holding) => !holding.supported || holding.exclusion_reason,
  );

  return (
    <section className="risk-unavailable" aria-labelledby="risk-unavailable-heading">
      <CircleAlert size={22} />
      <div>
        <span>Unavailable</span>
        <h2 id="risk-unavailable-heading">Risk analysis is unavailable for this snapshot</h2>
        <p>{hideMarketDataVendor(data.risk.detail)}</p>
        <p>Current positive-value coverage: {percent.format(data.risk.coverage)}.</p>
        {exclusions.length > 0 && (
          <div className="risk-unavailable__exclusions">
            <h3>Recorded exclusions</h3>
            <ul>
              {exclusions.map((holding) => (
                <li key={holding.symbol}><strong>{holding.symbol}</strong> — {hideMarketDataVendor(holding.exclusion_reason ?? "Not supported by the current proxy.")}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </section>
  );
}

function capitalize(value: string): string {
  return `${value[0]?.toUpperCase() ?? ""}${value.slice(1)}`;
}
