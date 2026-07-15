import { CheckCircle2, CircleAlert, Download, ShieldCheck } from "lucide-react";
import { holdingsExportUrl } from "../api";
import { percent, shortDate } from "../lib/format";
import type { DashboardData } from "../types";

export function DataPage({ data }: { data: DashboardData }) {
  return (
    <div className="page-enter">
      <section className="page-heading">
        <div><span>Data & Methodology</span><h1>What this analysis can support</h1><p>Source coverage, validation findings, model versions, and explicit limitations.</p></div>
        <a className="secondary-button" href={holdingsExportUrl(data.portfolio.id)}><Download size={17} />Export normalized holdings</a>
      </section>
      <section className="capability-detail-list">
        {data.capabilities.map((capability) => (
          <article key={capability.key}>
            {capability.available ? <CheckCircle2 size={20} /> : <CircleAlert size={20} />}
            <div><span>{capability.label}</span><h2>{capability.status}</h2><p>{capability.detail}</p></div>
          </article>
        ))}
      </section>
      <section className="two-column-section data-grid">
        <article className="section-block">
          <div className="section-heading"><div><span>Source manifest</span><h2>Current snapshot</h2></div></div>
          <dl className="detail-list detail-list--page">
            <div><dt>Source</dt><dd>{data.portfolio.source_label}</dd></div>
            <div><dt>Snapshot</dt><dd>{shortDate(data.portfolio.snapshot_date)}</dd></div>
            <div><dt>Generated</dt><dd>{new Date(data.generated_at).toLocaleString()}</dd></div>
            <div><dt>Risk model</dt><dd>{data.risk.model}</dd></div>
            <div><dt>Risk evidence</dt><dd>{data.risk.evidence.status === "assumption_based_proxy" ? "Assumption-based proxy" : "Unavailable"}{data.risk.evidence.confidence ? ` · ${data.risk.evidence.confidence} confidence` : ""}</dd></div>
            <div><dt>Security return history</dt><dd>{data.risk.evidence.security_return_observations.toLocaleString()} observations</dd></div>
            <div><dt>Risk matrix</dt><dd>{data.risk.matrix ? `${data.risk.matrix.symbols.length} of ${data.risk.matrix.total_modeled_assets} modeled assets · ${percent.format(data.risk.matrix.displayed_modeled_value_share)} of modeled value` : "Unavailable"}</dd></div>
            <div><dt>Snapshot stresses</dt><dd>{data.risk.stress_scenarios.length} deterministic scenarios</dd></div>
            <div><dt>Daily returns</dt><dd>{data.daily_returns.available ? data.daily_returns.methodology : "Not attached"}</dd></div>
            {data.daily_returns.available && <div><dt>Daily coverage</dt><dd>{data.daily_returns.start_date} to {data.daily_returns.end_date}</dd></div>}
            <div><dt>Benchmark</dt><dd>{data.benchmark.available ? `${data.benchmark.name} (${data.benchmark.symbol}) · ${data.benchmark.provider}` : "Not aligned"}</dd></div>
            <div><dt>Storage</dt><dd>SQLite · normalized records</dd></div>
          </dl>
        </article>
        <article className="section-block">
          <div className="section-heading"><div><span>Validation</span><h2>{data.validation_issues.length} findings</h2></div></div>
          <div className="issue-list">
            {data.validation_issues.length ? data.validation_issues.map((issue) => (
              <div className={`issue issue--${issue.severity}`} key={`${issue.code}-${issue.row ?? 0}`}>
                <span>{issue.severity}</span><p>{issue.message}</p>
              </div>
            )) : <div className="clean-state"><ShieldCheck size={22} /><p>No validation issues were recorded.</p></div>}
          </div>
        </article>
      </section>
      <section className="methodology-footer">
        <strong>Methodology boundary</strong>
        <p>Risk is modeled from type-level volatility priors and regularized correlations. The Risk matrix shows those same proxy correlation and annual decimal-return covariance inputs; it does not show historical company-specific co-movement. Holdings of the same type share the same rules, so risk rank is primarily a concentration signal rather than company-specific measured risk. Snapshot shocks are deterministic current-value assumptions, not forecasts, probability estimates, or trade instructions. Performance is a Modified Dietz estimate when supplied. The configured benchmark is a Tiingo adjusted-close ETF total-return proxy and does not change portfolio evidence status. Sharpe-family, alpha, and Treynor metrics use a fixed 4% annual effective risk-free assumption, not sourced market data. Maximum-Sharpe optimization, verified TWR, tax-lot optimization, and trade execution are outside V1.</p>
      </section>
    </div>
  );
}
