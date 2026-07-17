import { percent, shortDate } from "../../lib/format";
import { hideMarketDataVendor } from "../../lib/presentationCopy";
import type { RiskSummary } from "../../types";

export function RiskEvidencePanel({
  risk,
  snapshotDate,
}: {
  risk: RiskSummary;
  snapshotDate: string;
}) {
  return (
    <section className="risk-evidence-section" aria-labelledby="risk-evidence-heading">
      <div className="section-heading risk-section-heading">
        <div>
          <span>Evidence & confidence</span>
          <h2 id="risk-evidence-heading">What supports this model</h2>
          <p>Confidence describes input specificity, not a probability score or guarantee.</p>
        </div>
      </div>
      <div className="risk-evidence-summary">
        <dl>
          <div><dt>Model</dt><dd>{risk.model}</dd></div>
          <div><dt>Evidence status</dt><dd>{formatEvidenceStatus(risk.evidence.status)}</dd></div>
          <div><dt>Confidence</dt><dd className={`confidence-text confidence-text--${risk.evidence.confidence ?? "none"}`}>{formatConfidence(risk.evidence.confidence)}</dd></div>
          <div><dt>Snapshot</dt><dd>{shortDate(snapshotDate)}</dd></div>
          <div><dt>Security return observations</dt><dd>{risk.evidence.security_return_observations.toLocaleString()}</dd></div>
          {risk.evidence.provider === "synthetic_demo" && (
            <div><dt>Input source</dt><dd>Synthetic demo</dd></div>
          )}
          {risk.evidence.estimator && <div><dt>Estimator</dt><dd>{risk.evidence.estimator}</dd></div>}
          {risk.evidence.start_date && risk.evidence.end_date && (
            <div><dt>Return window</dt><dd>{shortDate(risk.evidence.start_date)}–{shortDate(risk.evidence.end_date)}</dd></div>
          )}
          {risk.evidence.shrinkage != null && (
            <div><dt>Shrinkage coefficient</dt><dd>{percent.format(risk.evidence.shrinkage)}</dd></div>
          )}
          {risk.available && risk.diversification_benefit != null && (
            <div>
              <dt>Modeled diversification benefit</dt>
              <dd>{percent.format(risk.diversification_benefit)}</dd>
            </div>
          )}
        </dl>
        {risk.available && risk.diversification_benefit != null && (
          <p className="risk-evidence-summary__note">Modeled volatility reduction versus perfect co-movement using the same asset volatilities.</p>
        )}
      </div>
      <div className="risk-evidence-lists">
        <EvidenceList label="Observed inputs" items={risk.evidence.observed_inputs} emptyLabel="No observed inputs recorded." />
        <EvidenceList label="Assumed inputs" items={risk.evidence.assumed_inputs} emptyLabel="No assumptions recorded." />
        <EvidenceList label="Limitations" items={risk.evidence.limitations} emptyLabel="No limitations recorded." />
        <EvidenceList
          label="Historical-model exclusions"
          items={risk.evidence.exclusions.map(({ symbol, reason }) => `${symbol} — ${reason}`)}
          emptyLabel="No supported positive-value asset was excluded by the historical model."
        />
        <EvidenceList
          label="Material history exceptions"
          items={risk.evidence.history_exceptions.map(({ symbol, reason }) => `${symbol} — ${reason}`)}
          emptyLabel="No holding used a shortened-history exception."
        />
      </div>
    </section>
  );
}

function EvidenceList({ label, items, emptyLabel }: { label: string; items: string[]; emptyLabel: string }) {
  return (
    <article>
      <h3>{label}</h3>
      {items.length ? (
        <ul>{items.map((item) => <li key={item}>{hideMarketDataVendor(item)}</li>)}</ul>
      ) : <p>{emptyLabel}</p>}
    </article>
  );
}

function formatEvidenceStatus(status: RiskSummary["evidence"]["status"]): string {
  if (status === "historical_adjusted_returns") return "Historical adjusted returns";
  return status === "assumption_based_proxy" ? "Assumption-based proxy" : "Unavailable";
}

function formatConfidence(confidence: RiskSummary["evidence"]["confidence"]): string {
  if (confidence == null) return "Not rated";
  return `${confidence[0].toUpperCase()}${confidence.slice(1)} confidence`;
}
