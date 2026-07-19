import { ChevronDown } from "lucide-react";
import { percent, shortDate } from "../../lib/format";
import { investorEvidenceCopy, riskModelLabel } from "../../lib/presentationCopy";
import type { RiskSummary } from "../../types";

export function RiskEvidencePanel({
  risk,
  snapshotDate,
  isDemo = false,
}: {
  risk: RiskSummary;
  snapshotDate: string;
  isDemo?: boolean;
}) {
  return (
    <section className="risk-evidence-section" aria-labelledby="risk-evidence-heading">
      <div className="section-heading risk-section-heading">
        <div>
          <span>Evidence &amp; limits</span>
          <h2 id="risk-evidence-heading">What supports this risk estimate</h2>
          <p>Evidence quality describes the specificity of the inputs, not a probability or guarantee.</p>
        </div>
      </div>
      <div className="risk-evidence-summary">
        <dl>
          <div><dt>Evidence basis</dt><dd>{riskModelLabel(risk.evidence.status)}</dd></div>
          <div><dt>Evidence quality</dt><dd className={`confidence-text confidence-text--${risk.evidence.confidence ?? "none"}`}>{formatEvidenceQuality(risk.evidence.confidence)}</dd></div>
          <div><dt>Snapshot</dt><dd>{shortDate(snapshotDate)}</dd></div>
          {risk.evidence.provider === "synthetic_demo" && (
            <div><dt>Input source</dt><dd>Synthetic demo</dd></div>
          )}
          {isDemo && risk.evidence.provider !== "synthetic_demo" && (
            <div><dt>Input source</dt><dd>Observed prices · hypothetical portfolio</dd></div>
          )}
          {risk.evidence.start_date && risk.evidence.end_date && (
            <div><dt>Market history</dt><dd>{shortDate(risk.evidence.start_date)}–{shortDate(risk.evidence.end_date)}</dd></div>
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
      <div className="risk-evidence-lists risk-evidence-lists--material">
        <EvidenceList label="Limitations" items={risk.evidence.limitations} emptyLabel="No limitations recorded." />
        <EvidenceList
          label="Excluded holdings"
          items={risk.evidence.exclusions.map(({ symbol, reason }) => `${symbol} — ${reason}`)}
          emptyLabel="No supported positive-value holding was excluded from this risk estimate."
        />
        <EvidenceList
          label="Material history exceptions"
          items={risk.evidence.history_exceptions.map(({ symbol, reason }) => `${symbol} — ${reason}`)}
          emptyLabel="No holding used a shortened-history exception."
        />
      </div>
      <details className="methodology-disclosure risk-methodology-disclosure">
        <summary>
          <span><strong>How risk is calculated</strong><small>Technical model, sample, estimator, and input assumptions</small></span>
          <ChevronDown size={18} aria-hidden="true" />
        </summary>
        <div className="methodology-disclosure__body">
          <dl className="risk-methodology-facts">
            <div><dt>Technical model</dt><dd>{risk.model}</dd></div>
            <div><dt>Price-return observations</dt><dd>{risk.evidence.security_return_observations.toLocaleString()}</dd></div>
            {risk.evidence.estimator && <div><dt>Estimator</dt><dd>{risk.evidence.estimator}</dd></div>}
            {risk.evidence.annualization_periods != null && (
              <div><dt>Annualization</dt><dd>{risk.evidence.annualization_periods} return periods</dd></div>
            )}
            {risk.evidence.shrinkage != null && (
              <div><dt>Shrinkage coefficient</dt><dd>{percent.format(risk.evidence.shrinkage)}</dd></div>
            )}
          </dl>
          <div className="risk-methodology-inputs">
            <EvidenceList label="Observed inputs" items={risk.evidence.observed_inputs} emptyLabel="No observed inputs recorded." />
            <EvidenceList label="Assumed inputs" items={risk.evidence.assumed_inputs} emptyLabel="No assumptions recorded." />
          </div>
        </div>
      </details>
    </section>
  );
}

function EvidenceList({ label, items, emptyLabel }: { label: string; items: string[]; emptyLabel: string }) {
  return (
    <article>
      <h3>{label}</h3>
      {items.length ? (
        <ul>{items.map((item) => <li key={item}>{investorEvidenceCopy(item)}</li>)}</ul>
      ) : <p>{emptyLabel}</p>}
    </article>
  );
}

function formatEvidenceQuality(confidence: RiskSummary["evidence"]["confidence"]): string {
  if (confidence == null) return "Not rated";
  return `${confidence[0].toUpperCase()}${confidence.slice(1)}`;
}
