import { CheckCircle2, CircleAlert, Download, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { fetchPortfolioRevisions, holdingsExportUrl } from "../api";
import { percent, shortDate } from "../lib/format";
import type { DataSection } from "../lib/navigation";
import { hideMarketDataVendor } from "../lib/presentationCopy";
import type { DashboardData, PortfolioRevisionSummary } from "../types";

const DATA_SECTION_LABELS: Array<{ key: DataSection; label: string }> = [
  { key: "capabilities", label: "Capabilities" },
  { key: "sources", label: "Sources" },
  { key: "exclusions", label: "Exclusions" },
  { key: "methodology", label: "Assumptions & methods" },
];

export function DataPage({
  data,
  section,
  onSectionChange,
}: {
  data: DashboardData;
  section?: DataSection;
  onSectionChange: (section: DataSection) => void;
}) {
  const [revisions, setRevisions] = useState<PortfolioRevisionSummary[]>([]);

  useEffect(() => {
    const controller = new AbortController();
    setRevisions([]);
    void fetchPortfolioRevisions(data.portfolio.id, controller.signal)
      .then(setRevisions)
      .catch((error: unknown) => {
        if (!(error instanceof DOMException && error.name === "AbortError")) setRevisions([]);
      });
    return () => controller.abort();
  }, [data.portfolio.id, data.portfolio.revision_number]);

  useEffect(() => {
    if (!section) return;
    const frame = window.requestAnimationFrame(() => {
      const target = document.getElementById(`data-${section}`);
      target?.focus({ preventScroll: true });
      target?.scrollIntoView?.({ block: "start" });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [section]);

  return (
    <div className="page-enter">
      <section className="page-heading">
        <div><span>Data &amp; assumptions</span><h1>What this analysis can support</h1><p>Source coverage, validation findings, model versions, and explicit limitations.</p></div>
        <a className="secondary-button" href={holdingsExportUrl(data.portfolio.id)}><Download size={17} />Export normalized holdings</a>
      </section>
      <nav className="data-section-navigation" aria-label="Data sections">
        {DATA_SECTION_LABELS.map((item) => (
          <button
            type="button"
            className={section === item.key ? "active" : ""}
            aria-current={section === item.key ? "location" : undefined}
            onClick={() => onSectionChange(item.key)}
            key={item.key}
          >
            {item.label}
          </button>
        ))}
      </nav>
      <section className="capability-detail-list" id="data-capabilities" tabIndex={-1}>
        {data.capabilities.map((capability) => (
          <article key={capability.key}>
            {capability.available ? <CheckCircle2 size={20} /> : <CircleAlert size={20} />}
            <div><span>{capability.label}</span><h2>{hideMarketDataVendor(capability.status)}</h2><p>{hideMarketDataVendor(capability.detail)}</p></div>
          </article>
        ))}
      </section>
      <section className="section-block revision-history">
        <div className="section-heading">
          <div><span>Analysis history</span><h2>Portfolio revisions</h2><p>Accepted updates keep this portfolio ID and preserve every superseded normalized dashboard.</p></div>
          <small>Current revision · {data.portfolio.revision_number}</small>
        </div>
        <ol>
          {(revisions.length ? revisions : [{
            revision_number: data.portfolio.revision_number,
            snapshot_date: data.portfolio.snapshot_date,
            accepted_at: data.portfolio.updated_at ?? data.portfolio.created_at,
            current: true,
          }]).map((revision) => (
            <li key={revision.revision_number}>
              <strong>Revision {revision.revision_number}</strong>
              <span>Snapshot {shortDate(revision.snapshot_date)}</span>
              <small>{revision.current ? "Current analysis" : `Superseded · ${new Date(revision.accepted_at).toLocaleString()}`}</small>
            </li>
          ))}
        </ol>
      </section>
      <section className="two-column-section data-grid">
        <article className="section-block" id="data-sources" tabIndex={-1}>
          <div className="section-heading"><div><span>Source manifest</span><h2>Current snapshot</h2></div></div>
          <dl className="detail-list detail-list--page">
            <div><dt>Source</dt><dd>{data.portfolio.source_label}</dd></div>
            <div><dt>Snapshot</dt><dd>{shortDate(data.portfolio.snapshot_date)}</dd></div>
            <div><dt>Generated</dt><dd>{new Date(data.generated_at).toLocaleString()}</dd></div>
            <div><dt>Risk model</dt><dd>{data.risk.model}</dd></div>
            <div><dt>Risk evidence</dt><dd>{data.risk.evidence.status === "historical_adjusted_returns" ? "Historical adjusted returns" : data.risk.evidence.status === "assumption_based_proxy" ? "Assumption-based proxy" : "Unavailable"}{data.risk.evidence.confidence ? ` · ${data.risk.evidence.confidence} confidence` : ""}</dd></div>
            <div><dt>Security return history</dt><dd>{data.risk.evidence.security_return_observations.toLocaleString()} observations</dd></div>
            <div><dt>Risk matrix display</dt><dd>{data.risk.matrix ? `Top ${data.risk.matrix.default_display_asset_count} of ${data.risk.matrix.total_modeled_assets} modeled assets · ${percent.format(data.risk.matrix.default_displayed_modeled_value_share)} of modeled capital represented` : "Unavailable"}</dd></div>
            <div><dt>Benchmark stress</dt><dd>{data.risk.benchmark_stress?.available ? `${percent.format(data.risk.benchmark_stress.beta_coverage)} non-cash beta coverage` : "Unavailable"}</dd></div>
            <div><dt>Position shocks</dt><dd>{data.risk.stress_scenarios.length} deterministic scenarios</dd></div>
            <div><dt>Daily returns</dt><dd>{data.daily_returns.available ? `Available · ${data.daily_returns.return_observations.toLocaleString()} return observations` : "Not attached"}</dd></div>
            {data.daily_returns.available && <div><dt>Daily coverage</dt><dd>{data.daily_returns.start_date} to {data.daily_returns.end_date}</dd></div>}
            <div><dt>Benchmark</dt><dd>{data.benchmark.available ? `${data.benchmark.name} (${data.benchmark.symbol})` : "Not aligned"}</dd></div>
            <div><dt>Storage</dt><dd>SQLite · normalized records</dd></div>
          </dl>
        </article>
        <article className="section-block" id="data-exclusions" tabIndex={-1}>
          <div className="section-heading"><div><span>Validation</span><h2>{data.validation_issues.length} findings</h2></div></div>
          <div className="issue-list">
            {data.validation_issues.length ? data.validation_issues.map((issue) => (
              <div className={`issue issue--${issue.severity}`} key={`${issue.code}-${issue.row ?? 0}`}>
                <span>{issue.severity}</span><p>{hideMarketDataVendor(issue.message)}</p>
              </div>
            )) : <div className="clean-state"><ShieldCheck size={22} /><p>No validation issues were recorded.</p></div>}
          </div>
        </article>
      </section>
      <section className="methodology-footer" id="data-methodology" tabIndex={-1}>
        <strong>Methodology &amp; assumptions</strong>
        <div className="data-methodology-sections">
          <section aria-labelledby="portfolio-risk-methodology-heading">
            <h2 id="portfolio-risk-methodology-heading">Portfolio and risk methodology</h2>
            <p>Risk uses the longest exact common span available from up to five calendar years of adjusted closes after at least two non-cash assets establish the 757-price three-year core. A shorter-history holding may join only when it is at least 10% of portfolio value, has at least 90% of the standard observations, and retains at least 85% of the core's exact shared dates; every exception is disclosed. The model calculates simple daily returns, estimates Ledoit-Wolf covariance, annualizes by 252 return periods, and derives correlation from that same matrix. Rebalance uses those same returns as annualized historical arithmetic means for a capped long-only efficient frontier, deterministic feasible portfolio cloud, ex-post maximum-Sharpe scenario, and equal-risk-contribution risk-parity scenario with the fixed 4% annual risk-free assumption. Selecting Maximum Sharpe opens a user-assumption inspector: entered absolute annual returns and per-asset confidence are combined with a neutral 4% prior through Black-Litterman posterior return and covariance, then used to rebuild a compact capped long-only frontier, feasible cloud, and named portfolio presets beside the dashed historical reference. Views and results are not saved. Historical returns are not forecasts, user views are not application forecasts, and neither surface is a recommendation; proxy covariance never receives an invented return axis or a Black-Litterman allocation. Ineligible assets are excluded and disclosed; if the historical gate fails, the complete type-level proxy model is shown instead. Security returns are not broker-verified account returns. Benchmark stress estimates a one-step current-holdings response from each qualifying holding's latest 126 to 252 exact aligned adjusted-close return intervals with the configured ETF proxy; at least 90% of positive non-cash value must qualify, and missing holdings remain unchanged and disclosed. The entered decline and result are not saved. It is not a forecast, probability, historical drawdown replay, or worst-case bound. Fixed position shocks remain deterministic current-value assumptions, not forecasts, probability estimates, or trade instructions. Performance uses flow-adjusted estimates when only dated external-flow timing is available; affected intervals are not exact time-weighted returns. The configured benchmark is a separate adjusted-close ETF total-return proxy and does not change portfolio evidence status.</p>
          </section>
          <section aria-labelledby="style-exposure-methodology-heading">
            <h2 id="style-exposure-methodology-heading">Style-exposure methodology</h2>
            <h3>Licensing and model boundaries</h3>
            <p>This is a style-factor proxy, not licensed MSCI Barra output. Model <b>{data.factor_analysis.model_id}</b> combines clearly labeled direct characteristics, returns-based estimates, and provided evidence when available. Scores describe the current covered holdings relative to the model&apos;s stated reference; they are not official z-scores, expected returns, factor returns, or factor-risk shares. Missing weight remains explicit, and partial scores apply only to covered holdings.</p>
          </section>
        </div>
      </section>
    </div>
  );
}
