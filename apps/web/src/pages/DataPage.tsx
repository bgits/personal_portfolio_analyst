import { CheckCircle2, ChevronDown, CircleAlert, Download, LoaderCircle, ShieldCheck } from "lucide-react";
import { useEffect, useState, type MouseEvent, type ReactNode } from "react";
import {
  accountBalancesExportUrl,
  analysisExportUrl,
  dailyPerformanceExportUrl,
  fetchPortfolioRevisions,
  holdingsExportUrl,
} from "../api";
import { downloadExport } from "../lib/download";
import { percent, shortDate } from "../lib/format";
import type { DataSection } from "../lib/navigation";
import { hideMarketDataVendor, presentCapability, riskModelLabel } from "../lib/presentationCopy";
import type { DashboardData, PortfolioRevisionSummary } from "../types";

const DATA_SECTION_LABELS: Array<{ key: DataSection; label: string }> = [
  { key: "capabilities", label: "Availability" },
  { key: "sources", label: "Inputs" },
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
  const [revisions, setRevisions] = useState<PortfolioRevisionSummary[] | null>(null);
  const [revisionsError, setRevisionsError] = useState<string | null>(null);
  const [revisionsAttempt, setRevisionsAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setRevisions(null);
    setRevisionsError(null);
    void fetchPortfolioRevisions(data.portfolio.id, controller.signal)
      .then((items) => {
        if (!controller.signal.aborted) setRevisions(items);
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setRevisions([]);
        setRevisionsError(error instanceof Error ? error.message : "The local analysis server did not answer.");
      });
    return () => controller.abort();
  }, [data.portfolio.id, data.portfolio.revision_number, revisionsAttempt]);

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
        <div><span>Data &amp; assumptions</span><h1>What this analysis can support</h1><p>Inputs, coverage, data checks, calculation details, and explicit limitations.</p></div>
        <div className="page-heading-actions data-export-actions">
          {!data.portfolio.is_demo && data.daily_returns.available && (
            <ExportLink href={accountBalancesExportUrl(data.portfolio.id)} fileName="account-balances.csv">Export balance history</ExportLink>
          )}
          {data.daily_returns.available && (
            <ExportLink href={dailyPerformanceExportUrl(data.portfolio.id)} fileName="daily-performance.csv">Export daily performance</ExportLink>
          )}
          <ExportLink href={holdingsExportUrl(data.portfolio.id)} fileName="holdings.csv">Export holdings data</ExportLink>
          <ExportLink href={analysisExportUrl(data.portfolio.id)} fileName="analysis-export.zip" detail="Packaging the CSV files and methodology · usually a few seconds">Download full analysis</ExportLink>
        </div>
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
        {data.capabilities.map((capability) => {
          const copy = presentCapability(capability);
          return (
            <article key={capability.key}>
              {capability.available ? <CheckCircle2 size={20} /> : <CircleAlert size={20} />}
              <div><span>{copy.label}</span><h2>{copy.status}</h2><p>{copy.detail}</p></div>
            </article>
          );
        })}
      </section>
      <section className="section-block revision-history">
        <div className="section-heading">
          <div><span>Analysis history</span><h2>Portfolio revisions</h2><p>Accepted updates keep this portfolio ID and preserve each earlier analysis.</p></div>
          <small>Current revision · {data.portfolio.revision_number}</small>
        </div>
        {revisions === null && (
          <ol aria-busy="true" aria-label="Revision history loading">
            {[0, 1].map((index) => (
              <li className="is-skeleton" key={index} aria-hidden="true">
                <i className="skeleton" style={{ width: "40%" }} />
                <i className="skeleton" style={{ width: "70%" }} />
                <i className="skeleton" style={{ width: "55%" }} />
              </li>
            ))}
          </ol>
        )}
        {revisions === null && (
          <p className="revision-history__status" role="status"><LoaderCircle className="busy-spin" size={14} aria-hidden="true" />Loading earlier revisions…</p>
        )}
        {revisionsError && (
          <p className="revision-history__status revision-history__status--error" role="alert">
            <CircleAlert size={16} aria-hidden="true" />
            <span>
              <strong>Earlier revisions could not be loaded.</strong> {revisionsError} Only the current revision is shown.{" "}
              <button type="button" onClick={() => setRevisionsAttempt((attempt) => attempt + 1)}>Try again</button>
            </span>
          </p>
        )}
        {revisions !== null && (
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
              <ExportLink
                className="revision-export-link"
                href={analysisExportUrl(data.portfolio.id, revision.revision_number)}
                fileName={`analysis-export-revision-${revision.revision_number}.zip`}
                ariaLabel={`Download revision ${revision.revision_number} analysis package`}
                iconSize={14}
              >
                Download package
              </ExportLink>
            </li>
          ))}
        </ol>
        )}
      </section>
      <section className="two-column-section data-grid">
        <article className="section-block" id="data-sources" tabIndex={-1}>
          <div className="section-heading"><div><span>Source details</span><h2>Current inputs</h2></div></div>
          <dl className="detail-list detail-list--page">
            <div><dt>Source</dt><dd>{data.portfolio.source_label}</dd></div>
            <div><dt>Snapshot</dt><dd>{shortDate(data.portfolio.snapshot_date)}</dd></div>
            <div><dt>Analysis updated</dt><dd>{new Date(data.generated_at).toLocaleString()}</dd></div>
            <div><dt>Risk approach</dt><dd>{riskModelLabel(data.risk.evidence.status)}</dd></div>
            <div><dt>Risk evidence quality</dt><dd>{data.risk.evidence.confidence ? `${data.risk.evidence.confidence[0].toUpperCase()}${data.risk.evidence.confidence.slice(1)}` : "Not rated"}</dd></div>
            <div><dt>Daily market-price history</dt><dd>{data.risk.evidence.security_return_observations.toLocaleString()} observations</dd></div>
            <div><dt>Risk matrix display</dt><dd>{data.risk.matrix ? `Top ${data.risk.matrix.default_display_asset_count} of ${data.risk.matrix.total_modeled_assets} modeled assets · ${percent.format(data.risk.matrix.default_displayed_modeled_value_share)} of modeled capital represented` : "Unavailable"}</dd></div>
            <div><dt>Benchmark stress</dt><dd>{data.risk.benchmark_stress?.available ? `${percent.format(data.risk.benchmark_stress.beta_coverage)} non-cash beta coverage` : "Unavailable"}</dd></div>
            <div><dt>Position shocks</dt><dd>{data.risk.stress_scenarios.length} fixed scenarios</dd></div>
            <div><dt>Daily returns</dt><dd>{data.daily_returns.available ? `Available · ${data.daily_returns.return_observations.toLocaleString()} return observations` : "Not attached"}</dd></div>
            {data.daily_returns.available && <div><dt>Daily coverage</dt><dd>{data.daily_returns.start_date} to {data.daily_returns.end_date}</dd></div>}
            <div><dt>Benchmark</dt><dd>{data.benchmark.available ? `${data.benchmark.name} (${data.benchmark.symbol})` : "Not aligned"}</dd></div>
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
      <section className="methodology-footer methodology-footer--disclosures" id="data-methodology" tabIndex={-1}>
        <div className="methodology-footer__intro">
          <strong>Methodology &amp; assumptions</strong>
          <p>Open a topic for technical construction, inputs, and analytical boundaries.</p>
        </div>
        <div className="data-methodology-sections">
          <details className="methodology-disclosure">
            <summary>
              <span><strong>How risk and rebalancing are calculated</strong><small>Price alignment, covariance, annualization, optimization, and scenario limits</small></span>
              <ChevronDown size={18} aria-hidden="true" />
            </summary>
            <div className="methodology-disclosure__body">
              <p>Risk uses the longest exact common span available from up to five calendar years of adjusted closes after at least two non-cash assets establish the 757-price three-year core. A shorter-history holding may join only when it is at least 10% of portfolio value, has at least 90% of the standard observations, and retains at least 85% of the core&apos;s exact shared dates; every exception is disclosed. The model calculates simple daily returns, estimates Ledoit-Wolf covariance, annualizes by 252 return periods, and derives correlation from that same matrix.</p>
              <p>Rebalancing uses those returns as annualized historical arithmetic means for a capped long-only efficient frontier, deterministic feasible portfolio cloud, ex-post maximum-Sharpe scenario, and equal-risk-contribution risk-parity scenario with the fixed 4% annual risk-free assumption. Maximum Sharpe can combine entered annual return views and per-asset confidence with a neutral 4% prior through Black-Litterman posterior return and covariance. Views and results are not saved.</p>
              <p>Historical returns are not forecasts, user views are not application forecasts, and neither surface is a recommendation. Ineligible assets are excluded and disclosed. If the historical gate fails, the complete asset-type assumption model is shown instead. Security returns are not broker-verified account returns.</p>
              <p>Benchmark stress estimates a one-step current-holdings response from each qualifying holding&apos;s latest 126 to 252 exactly aligned daily price-return intervals with the configured ETF benchmark. At least 90% of positive non-cash value must qualify; missing holdings remain unchanged and disclosed. The entered decline and result are not saved. It is not a forecast, probability, historical drawdown replay, or worst-case bound. Fixed position shocks are current-value assumptions, not forecasts, probability estimates, or trade instructions.</p>
            </div>
          </details>
          <details className="methodology-disclosure">
            <summary>
              <span><strong>How performance is calculated</strong><small>Cash-flow timing, return estimates, and benchmark alignment</small></span>
              <ChevronDown size={18} aria-hidden="true" />
            </summary>
            <div className="methodology-disclosure__body">
              {data.daily_returns.evidence_status === "hypothetical_historical" ? (
                <p>The illustrative performance path is a quarterly-rebalanced model reconstructed from bundled observed adjusted returns. The securities and SPY history are observed, but the portfolio weights and rebalancing are hypothetical—not an investor account, forecast, or recommendation. Data sourced by Tiingo.</p>
              ) : (
                <p>Performance uses flow-adjusted estimates when exact cash-flow timing is unavailable. On affected intervals, cash flows are assumed to occur halfway through the period using the Modified Dietz method. These results are estimates, not exact time-weighted returns.</p>
              )}
              <p>{data.portfolio.is_demo ? "The demo benchmark is a bundled SPY adjusted-return snapshot aligned to the same observed dates." : "The configured benchmark is a separate adjusted-close ETF total-return proxy aligned to the same available dates."} It does not change the portfolio&apos;s evidence status.</p>
            </div>
          </details>
          <details className="methodology-disclosure">
            <summary>
              <span><strong>How style exposures are calculated</strong><small>Coverage, source types, licensing, and model boundaries</small></span>
              <ChevronDown size={18} aria-hidden="true" />
            </summary>
            <div className="methodology-disclosure__body">
              <p>This is a style-factor proxy, not licensed MSCI Barra output. Technical model <b>{data.factor_analysis.model_id}</b> combines clearly labeled direct characteristics, returns-based estimates, and provided evidence when available.</p>
              <p>Scores describe the current covered holdings relative to the model&apos;s stated reference. They are not official z-scores, expected returns, factor returns, or factor-risk shares. Missing weight remains explicit, and partial scores apply only to covered holdings.</p>
            </div>
          </details>
        </div>
      </section>
    </div>
  );
}


function ExportLink({
  href,
  fileName,
  children,
  detail,
  className = "secondary-button",
  ariaLabel,
  iconSize = 17,
}: {
  href: string;
  fileName: string;
  children: ReactNode;
  detail?: string;
  className?: string;
  ariaLabel?: string;
  iconSize?: number;
}) {
  const [preparing, setPreparing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function handleClick(event: MouseEvent<HTMLAnchorElement>) {
    if (preparing) {
      event.preventDefault();
      return;
    }
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
    event.preventDefault();
    setPreparing(true);
    setError(null);
    downloadExport(href, fileName)
      .catch((reason: unknown) => {
        setError(reason instanceof Error ? reason.message : "The export could not be prepared.");
      })
      .finally(() => setPreparing(false));
  }

  return (
    <span className="export-link">
      <a
        className={preparing ? `${className} is-preparing` : className}
        href={href}
        aria-label={ariaLabel}
        aria-busy={preparing}
        aria-disabled={preparing}
        onClick={handleClick}
      >
        {preparing ? <LoaderCircle className="busy-spin" size={iconSize} aria-hidden="true" /> : <Download size={iconSize} aria-hidden="true" />}
        {preparing ? "Preparing…" : children}
      </a>
      {preparing && detail && <span className="busy-inline export-link__detail" role="status">{detail}</span>}
      {error && <span className="export-error" role="alert"><CircleAlert size={14} aria-hidden="true" />{error}</span>}
    </span>
  );
}
