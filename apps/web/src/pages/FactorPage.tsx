import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  Check,
  ChevronDown,
  Circle,
  CircleAlert,
  Clock3,
  FileUp,
  LoaderCircle,
  LockKeyhole,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import {
  fetchDashboard,
  fetchFactorCompilation,
  importFactorModel,
  startFactorCompilation,
} from "../api";
import { HelpTooltip } from "../components/HelpTooltip";
import { percent, shortDate, shortDateTime } from "../lib/format";
import { hideMarketDataVendor, publicSourceVersion } from "../lib/presentationCopy";
import type {
  DashboardData,
  FactorBandStatus,
  FactorCompilation,
  FactorCompilationIssue,
  FactorCompilationStage,
  FactorCoverage,
  FactorEvidenceCoverage,
  FactorEvidenceKind,
  FactorExposure,
  FactorGroupExposure,
  FactorKey,
} from "../types";

const signed = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 2,
  minimumFractionDigits: 2,
  signDisplay: "always",
});

const statusLabel: Record<FactorBandStatus, string> = {
  inside_band: "Inside band",
  above_band: "Above band",
  below_band: "Below band",
};

const evidenceKindLabel: Record<FactorEvidenceKind, string> = {
  direct_characteristic: "Direct",
  returns_based: "Returns-based",
  provided_model: "Provided model",
  unavailable: "Unavailable",
};

const factorLabel: Record<FactorKey, string> = {
  beta: "Beta",
  size: "Size",
  momentum: "Momentum",
  residual_volatility: "Residual volatility",
  liquidity: "Liquidity",
  value: "Value",
  growth: "Growth",
  quality: "Quality",
  leverage: "Leverage",
  dividend_yield: "Dividend yield",
};

interface EvidenceCoverageItem {
  key: "direct" | "returns" | "provided" | "unavailable";
  label: string;
  detail: string;
  weight: number;
  holdings: number;
}

function evidenceCoverageItems(coverage: FactorEvidenceCoverage): EvidenceCoverageItem[] {
  const items: EvidenceCoverageItem[] = [
    {
      key: "direct",
      label: "Direct characteristic",
      detail: "Observed market, filing, distribution, or look-through evidence",
      weight: coverage.direct_weight,
      holdings: coverage.direct_holdings,
    },
    {
      key: "returns",
      label: "Returns-based estimate",
      detail: "Behavioral loading used when a supported direct characteristic is unavailable",
      weight: coverage.returns_based_weight,
      holdings: coverage.returns_based_holdings,
    },
    {
      key: "provided",
      label: "Provided model",
      detail: "Attached evidence whose direct-versus-returns method was not asserted",
      weight: coverage.provided_weight,
      holdings: coverage.provided_holdings,
    },
    {
      key: "unavailable",
      label: "Unavailable",
      detail: "No supported evidence for this factor",
      weight: coverage.unavailable_weight,
      holdings: coverage.unavailable_holdings,
    },
  ];
  const hasProvided = coverage.provided_weight > 0 || coverage.provided_holdings > 0;
  return items.filter((item) => (
    item.key === "unavailable"
    || item.weight > 0
    || item.holdings > 0
    || (!hasProvided && (item.key === "direct" || item.key === "returns"))
  ));
}

function coveredWeight(coverage: FactorEvidenceCoverage): number {
  return coverage.covered_weight;
}

function EvidenceCoverageRail({
  coverage,
  title,
  detail,
}: {
  coverage: FactorEvidenceCoverage;
  title: string;
  detail: string;
}) {
  const items = evidenceCoverageItems(coverage);
  const label = items
    .map((item) => `${item.label} ${percent.format(item.weight)}`)
    .join(", ");
  return (
    <section className="factor-evidence-coverage" aria-label={`${title}: ${label}`}>
      <div className="factor-evidence-heading">
        <div><span>Evidence coverage</span><strong>{title}</strong></div>
        <b>{percent.format(coveredWeight(coverage))} resolved</b>
      </div>
      <p>{detail}</p>
      <div className="factor-evidence-track" aria-hidden="true">
        {items.filter((item) => item.weight > 0).map((item) => (
          <i
            key={item.key}
            className={`factor-evidence-segment factor-evidence-segment--${item.key}`}
            style={{ width: percent.format(item.weight) }}
          />
        ))}
      </div>
      <div className="factor-evidence-legend">
        {items.map((item) => (
          <div key={item.key}>
            <i className={`factor-evidence-key factor-evidence-key--${item.key}`} aria-hidden="true" />
            <span><strong>{item.label}</strong><small>{item.detail}</small></span>
            <b>{percent.format(item.weight)} · {item.holdings} {item.holdings === 1 ? "holding" : "holdings"}</b>
          </div>
        ))}
      </div>
    </section>
  );
}

function CompilationCoverageSummary({ rows }: { rows: FactorCoverage[] }) {
  return (
    <section className="factor-run-coverage" aria-label="Run evidence coverage by factor">
      <div className="factor-run-coverage-heading">
        <strong>Run evidence by factor</strong>
        <span>Share of positive portfolio value</span>
      </div>
      {rows.map((row) => {
        const coverage = row.coverage;
        const resolved = coveredWeight(coverage);
        return (
          <div className="factor-run-coverage-row" key={row.key}>
            <strong>{factorLabel[row.key]}</strong>
            <i className="factor-run-coverage-track" aria-hidden="true">
              {evidenceCoverageItems(coverage).filter((item) => item.weight > 0).map((item) => (
                <b
                  key={item.key}
                  className={`factor-evidence-segment factor-evidence-segment--${item.key}`}
                  style={{ width: percent.format(item.weight) }}
                />
              ))}
            </i>
            <span>
              <b>{percent.format(resolved)} resolved</b>
              <small>{percent.format(coverage.direct_weight)} direct · {percent.format(coverage.returns_based_weight)} returns-based{coverage.provided_weight > 0 ? ` · ${percent.format(coverage.provided_weight)} provided` : ""} · {percent.format(coverage.unavailable_weight)} unavailable</small>
            </span>
          </div>
        );
      })}
    </section>
  );
}

const compilationStages: Array<{ key: FactorCompilationStage; label: string }> = [
  { key: "queued", label: "Queued" },
  { key: "provider_preflight", label: "Source check" },
  { key: "provider_request", label: "Evidence compilation" },
  { key: "validation", label: "Coverage validation" },
  { key: "persistence", label: "Model attachment" },
  { key: "complete", label: "Complete" },
];

const compilationStatusLabel: Record<FactorCompilation["status"], string> = {
  queued: "Queued",
  running: "Compiling evidence",
  paused: "Waiting for provider capacity",
  ready: "Analysis ready",
  blocked: "Action required",
  failed: "Compilation failed",
};

const compilationBadgeLabel: Record<FactorCompilation["status"], string> = {
  queued: "Queued",
  running: "Running",
  paused: "Waiting",
  ready: "Ready",
  blocked: "Blocked",
  failed: "Failed",
};

function compilationIsActive(compilation: FactorCompilation): boolean {
  return compilation.status === "queued"
    || compilation.status === "running"
    || compilation.status === "paused";
}

function isAbortError(reason: unknown): boolean {
  return reason instanceof Error && reason.name === "AbortError";
}

function pollDelay(compilation: FactorCompilation): number {
  if (compilation.status !== "paused" || !compilation.next_retry_at) return 900;
  const untilRetry = new Date(compilation.next_retry_at).getTime() - Date.now();
  return Math.min(15_000, Math.max(1_000, untilRetry));
}

function waitForNextPoll(compilation: FactorCompilation, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(new DOMException("Request cancelled", "AbortError"));
      return;
    }
    const handleAbort = () => {
      window.clearTimeout(timer);
      reject(new DOMException("Request cancelled", "AbortError"));
    };
    const timer = window.setTimeout(() => {
      signal.removeEventListener("abort", handleAbort);
      resolve();
    }, pollDelay(compilation));
    signal.addEventListener("abort", handleAbort, { once: true });
  });
}

function stageState(
  compilation: FactorCompilation,
  stage: FactorCompilationStage,
): "complete" | "active" | "paused" | "issue" | "pending" {
  const stageIndex = compilationStages.findIndex((item) => item.key === stage);
  const terminalIssueStage = compilation.issues.find((issue) => issue.stage !== "complete")?.stage;
  const terminalOutcomeWithoutStage = (
    compilation.status === "blocked" || compilation.status === "failed"
  ) && compilation.stage === "complete" && !terminalIssueStage;
  if (terminalOutcomeWithoutStage) return stage === "complete" ? "issue" : "pending";
  const visibleStage = (
    compilation.status === "blocked" || compilation.status === "failed"
  ) && terminalIssueStage ? terminalIssueStage : compilation.stage;
  const currentIndex = compilationStages.findIndex((item) => item.key === visibleStage);
  if (compilation.status === "ready" || stageIndex < currentIndex) return "complete";
  if (stageIndex > currentIndex) return "pending";
  if (compilation.status === "blocked" || compilation.status === "failed") return "issue";
  if (compilation.status === "paused") return "paused";
  if (compilationIsActive(compilation)) return "active";
  return "pending";
}

const issueGroupConfig: Array<{
  scope: FactorCompilationIssue["scope"];
  blockerLabel: string;
  readyLabel: string;
}> = [
  { scope: "analysis", blockerLabel: "Analysis blockers", readyLabel: "Analysis gaps" },
  { scope: "rebalance", blockerLabel: "Rebalance blockers", readyLabel: "Rebalance blockers" },
  { scope: "run", blockerLabel: "Run errors", readyLabel: "Run errors" },
];

function issueResolutionLabel(
  issue: FactorCompilationIssue,
  status: FactorCompilation["status"],
): string {
  if (status === "paused") return "Automatic retry scheduled";
  if (issue.retryable) return "Retry is supported";
  if (status === "ready" && issue.scope === "analysis") return "Current evidence gap";
  if (status === "ready" && issue.scope === "rebalance") return "Rebalance capability required";
  return "Setup change required";
}

function CompilationIssues({
  compilation,
  scenarioConfigurable,
}: {
  compilation: FactorCompilation;
  scenarioConfigurable: boolean;
}) {
  return (
    <div className="factor-compilation-issues">
      {issueGroupConfig.map((group) => {
        const scoped = compilation.issues.filter((issue) => (
          issue.scope === group.scope
          && !(scenarioConfigurable && issue.scope === "rebalance")
        ));
        if (!scoped.length) return null;
        return (
          <section className="factor-issue-group" key={group.scope}>
            <strong>{compilation.status === "ready" ? group.readyLabel : group.blockerLabel}</strong>
            {scoped.map((issue, index) => (
              <div key={`${issue.code}-${issue.symbol ?? "portfolio"}-${index}`}>
                <CircleAlert size={15} aria-hidden="true" />
                <p>
                  <b>{issue.symbol ? `${issue.symbol} · ` : ""}{hideMarketDataVendor(issue.message)}</b>
                  <small>{issue.code.replaceAll("_", " ")} · {issueResolutionLabel(issue, compilation.status)}</small>
                </p>
              </div>
            ))}
          </section>
        );
      })}
    </div>
  );
}

function CompilationLedger({
  compilation,
  scenarioConfigurable,
}: {
  compilation: FactorCompilation;
  scenarioConfigurable: boolean;
}) {
  const superseded = compilation.status === "ready" && !compilation.current_model;
  const providerFormulaPending = compilation.formula_version === "pending_provider_formula";
  const hasRebalanceIssues = !scenarioConfigurable
    && compilation.issues.some((issue) => issue.scope === "rebalance");
  const hasVisibleIssues = compilation.issues.some(
    (issue) => !scenarioConfigurable || issue.scope !== "rebalance",
  );
  const estimateTotal = compilation.progress.direct_estimates
    + compilation.progress.returns_based_estimates
    + compilation.progress.provided_estimates
    + compilation.progress.unavailable_estimates;
  const paused = compilation.status === "paused";
  const cachedHoldings = compilation.progress.cached_holdings ?? 0;
  const fetchedHoldings = compilation.progress.fetched_holdings ?? 0;
  const hasPriceProgress = paused || cachedHoldings + fetchedHoldings > 0;
  return (
    <div className={`factor-compilation factor-compilation--${compilation.status}`} aria-live="polite">
      <div className="factor-compilation-header">
        <div>
          <span>{superseded ? "Previous run" : "Latest run"}</span>
          <h3>{superseded ? "Ready run · superseded" : compilationStatusLabel[compilation.status]}</h3>
          <p>Requested {shortDateTime(compilation.requested_at)}</p>
        </div>
        <div className={`factor-compilation-status factor-compilation-status--${compilation.status}`}>
          {paused
            ? <Clock3 size={14} aria-hidden="true" />
            : compilationIsActive(compilation) && <LoaderCircle size={14} aria-hidden="true" />}
          {superseded ? "Superseded" : compilationBadgeLabel[compilation.status]}
        </div>
      </div>

      <ol className="factor-stage-rail" aria-label="Factor compilation stages">
        {compilationStages.map((stage) => {
          const state = stageState(compilation, stage.key);
          return (
            <li key={stage.key} className={`factor-stage factor-stage--${state}`}>
              {state === "complete" && <Check size={13} aria-hidden="true" />}
              {state === "active" && <LoaderCircle size={13} aria-hidden="true" />}
              {state === "paused" && <Clock3 size={13} aria-hidden="true" />}
              {state === "issue" && <CircleAlert size={13} aria-hidden="true" />}
              {state === "pending" && <Circle size={11} aria-hidden="true" />}
              <span>{stage.label}</span>
            </li>
          );
        })}
      </ol>

      <div className="factor-compilation-facts">
        <div><span>{hasPriceProgress && compilation.stage === "provider_request" ? "Price histories prepared" : "Holdings processed"}</span><strong>{compilation.progress.completed_holdings} of {compilation.progress.total_holdings}</strong></div>
        <div><span>Holdings with any score</span><strong>{compilation.progress.covered_holdings} of {compilation.progress.total_holdings}</strong></div>
        <div><span>{superseded ? "Run validation" : "Exposure analysis"}</span><strong>{compilation.analysis_ready ? "Ready" : "Waiting"}</strong></div>
        <div><span>Full-model inputs</span><strong>{compilation.rebalance_ready ? "Ready" : "Incomplete"}</strong></div>
      </div>

      {hasPriceProgress && compilation.stage === "provider_request" && (
        <div className="factor-price-progress" role="status">
          <span>{cachedHoldings} reused · {fetchedHoldings} fetched</span>
          {paused && compilation.next_retry_at && (
            <strong>Resumes automatically after {shortDateTime(compilation.next_retry_at)}</strong>
          )}
        </div>
      )}

      {estimateTotal > 0 && (
        <div className="factor-estimate-summary" aria-label="Compiled factor estimates by evidence method">
          <span><i className="factor-evidence-key factor-evidence-key--direct" />Direct <b>{compilation.progress.direct_estimates}</b></span>
          <span><i className="factor-evidence-key factor-evidence-key--returns" />Returns-based <b>{compilation.progress.returns_based_estimates}</b></span>
          {compilation.progress.provided_estimates > 0 && (
            <span><i className="factor-evidence-key factor-evidence-key--provided" />Provided <b>{compilation.progress.provided_estimates}</b></span>
          )}
          <span><i className="factor-evidence-key factor-evidence-key--unavailable" />Unavailable <b>{compilation.progress.unavailable_estimates}</b></span>
        </div>
      )}

      {compilation.progress.factor_coverage.length > 0 && !compilation.current_model && (
        <CompilationCoverageSummary rows={compilation.progress.factor_coverage} />
      )}

      {superseded && (
        <div className="factor-superseded-note">
          <CircleAlert size={16} aria-hidden="true" />
          <p><strong>This ready run is no longer the current model.</strong> Newer factor evidence is attached to this portfolio.</p>
        </div>
      )}

      {compilation.analysis_ready && !compilation.rebalance_ready && !superseded && (
        <div className="factor-readiness-note">
          <CircleAlert size={16} aria-hidden="true" />
          <p><strong>Exposure analysis is ready.</strong> {scenarioConfigurable ? "A fully evidenced subset can be configured in Rebalance Lab; unavailable factors remain omitted." : hasRebalanceIssues ? "Rebalance-specific inputs remain incomplete; see the rebalance blockers below." : "No fully evidenced factor-and-destination combination is currently available."}</p>
        </div>
      )}

      {compilation.previous_model_preserved && (
        <div className="factor-preserved-note">
          <ShieldCheck size={16} aria-hidden="true" />
          <p><strong>Previous analysis preserved.</strong> {paused ? "It remains available while this run waits for provider capacity." : "This run did not replace the last valid model."}</p>
        </div>
      )}

      {hasVisibleIssues && !paused && (
        <CompilationIssues
          compilation={compilation}
          scenarioConfigurable={scenarioConfigurable}
        />
      )}

      <p className="factor-compilation-lineage">
        {providerFormulaPending
          ? compilationIsActive(compilation)
            ? <b>Formula pending provider output</b>
            : <><b>Formula not acquired</b> · Run stopped before validated provider output.</>
          : <>Model <b>{compilation.model_id}</b> · Formula {compilation.formula_version}</>}
      </p>
    </div>
  );
}

function railPosition(value: number, domain: number): string {
  return `${((value + domain) / (domain * 2)) * 100}%`;
}

function exposureStyle(exposure: FactorExposure, domain: number): CSSProperties {
  if (exposure.score === null) return {};
  return {
    "--factor-score": railPosition(exposure.score, domain),
    "--factor-lower": railPosition(exposure.lower_bound, domain),
    "--factor-upper": railPosition(exposure.upper_bound, domain),
  } as CSSProperties;
}

function exposureStatusLabel(exposure: FactorExposure): string {
  if (exposure.score_scope === "unavailable" || exposure.score === null) return "Unavailable";
  if (exposure.score_scope === "covered_holdings_only" || exposure.status === null) {
    return "Covered holdings only";
  }
  return statusLabel[exposure.status];
}

function exposureEvidenceDetail(exposure: FactorExposure): string {
  const resolved = coveredWeight(exposure.coverage);
  if (exposure.score_scope === "unavailable" || exposure.score === null) {
    return `No score is shown because ${percent.format(exposure.coverage.unavailable_weight)} of positive portfolio value lacks supported ${exposure.label.toLocaleLowerCase()} evidence.`;
  }
  if (exposure.score_scope === "covered_holdings_only") {
    return `This score describes the ${percent.format(resolved)} of positive portfolio value with supported evidence. It is not evaluated against policy bands.`;
  }
  if (exposure.coverage.provided_weight > 0) {
    return "The attached model provides this complete score but does not assert whether its inputs are direct characteristics or returns-based estimates.";
  }
  if (exposure.coverage.returns_based_weight > 0) {
    return "Direct characteristics are used where available. Returns-based estimates describe historical factor co-movement and do not directly measure current issuer fundamentals.";
  }
  return "This complete score uses direct observed-market, filing, distribution, or governed look-through evidence.";
}

function ConcentrationList({ title, rows }: { title: string; rows: FactorGroupExposure[] }) {
  return (
    <article className="factor-concentration">
      <div className="section-heading">
        <div><span>Current capital</span><h2>{title}</h2></div>
      </div>
      <div className="factor-concentration-list">
        {rows.slice(0, 8).map((row) => (
          <div key={row.label}>
            <span>{row.label}</span>
            <i><b style={{ width: percent.format(row.weight) }} /></i>
            <strong>{percent.format(row.weight)}</strong>
          </div>
        ))}
      </div>
    </article>
  );
}

function joinNarrativeList(items: string[]): string {
  if (items.length <= 1) return items[0] ?? "";
  if (items.length === 2) return `${items[0]} and ${items[1]}`;
  return `${items.slice(0, -1).join(", ")}, and ${items.at(-1)}`;
}

function factorLean(exposure: FactorExposure): { direction: "toward" | "away"; label: string } {
  if (exposure.key === "size") {
    return exposure.score !== null && exposure.score < 0
      ? { direction: "toward", label: "smaller companies" }
      : { direction: "away", label: "smaller companies" };
  }
  return exposure.score !== null && exposure.score < 0
    ? { direction: "away", label: exposure.label }
    : { direction: "toward", label: exposure.label };
}

function factorNarrative(exposures: FactorExposure[]): string {
  const strongest = exposures
    .filter((exposure) => exposure.score !== null && exposure.score !== 0)
    .sort((left, right) => Math.abs(right.score ?? 0) - Math.abs(left.score ?? 0))
    .slice(0, 5)
    .map(factorLean);
  if (!strongest.length) {
    return "Available evidence does not show a directional style lean yet.";
  }
  const toward = strongest.filter((item) => item.direction === "toward").map((item) => item.label);
  const away = strongest.filter((item) => item.direction === "away").map((item) => item.label);
  const clauses = [
    toward.length ? `toward ${joinNarrativeList(toward)}` : "",
    away.length ? `away from ${joinNarrativeList(away)}` : "",
  ].filter(Boolean);
  return `Your portfolio currently leans ${clauses.join(" and ")}.`;
}

function tiltEvidenceSummary(coverage: FactorEvidenceCoverage): string {
  const parts = [
    coverage.direct_weight > 0 ? `${percent.format(coverage.direct_weight)} direct` : "",
    coverage.returns_based_weight > 0 ? `${percent.format(coverage.returns_based_weight)} returns-based` : "",
    coverage.provided_weight > 0 ? `${percent.format(coverage.provided_weight)} provided` : "",
  ].filter(Boolean);
  return parts.join(" · ") || "No supported evidence";
}

function LargestTilts({
  exposures,
  selectedKey,
  onSelect,
}: {
  exposures: FactorExposure[];
  selectedKey: FactorKey;
  onSelect: (key: FactorKey) => void;
}) {
  const tilts = exposures
    .filter((exposure) => exposure.score !== null && exposure.score !== 0)
    .sort((left, right) => Math.abs(right.score ?? 0) - Math.abs(left.score ?? 0))
    .slice(0, 3);
  if (!tilts.length) return null;

  return (
    <section className="factor-first-look" aria-labelledby="factor-first-look-heading">
      <div className="section-heading factor-first-look__heading">
        <div>
          <span>Current posture</span>
          <h2 id="factor-first-look-heading">
            {tilts.length >= 3 ? "Three largest tilts" : `${tilts.length} available ${tilts.length === 1 ? "tilt" : "tilts"}`}
          </h2>
          <p>{factorNarrative(exposures)}</p>
        </div>
      </div>
      <div className="factor-tilt-list">
        {tilts.map((exposure) => {
          const lean = factorLean(exposure);
          const preferredDrivers = exposure.score !== null && exposure.score < 0
            ? exposure.negative_drivers
            : exposure.positive_drivers;
          const drivers = (preferredDrivers.length
            ? [...preferredDrivers]
            : [...exposure.positive_drivers, ...exposure.negative_drivers]
          )
            .sort((left, right) => Math.abs(right.contribution) - Math.abs(left.contribution))
            .slice(0, 3);
          return (
            <article className={selectedKey === exposure.key ? "is-selected" : ""} key={exposure.key}>
              <button
                type="button"
                aria-label={`Inspect ${exposure.label} exposure`}
                aria-pressed={selectedKey === exposure.key}
                onClick={() => onSelect(exposure.key)}
              >
                <span>{lean.direction === "toward" ? "Leans toward" : "Leans away from"}</span>
                <strong>{lean.label}</strong>
                <b>{exposure.score === null ? "—" : signed.format(exposure.score)}</b>
              </button>
              <div className="factor-tilt-drivers">
                <span>Top holdings driving this tilt</span>
                {drivers.length ? drivers.map((driver) => (
                  <p key={driver.symbol}>
                    <b>{driver.symbol}</b>
                    <span>{percent.format(driver.portfolio_weight)} weight</span>
                    <strong>{signed.format(driver.contribution)}</strong>
                  </p>
                )) : <p className="factor-tilt-drivers__empty">No single holding driver was reported.</p>}
              </div>
              <dl className="factor-tilt-evidence">
                <div><dt>Evidence</dt><dd>{tiltEvidenceSummary(exposure.coverage)}</dd></div>
                <div><dt>Missing coverage</dt><dd>{percent.format(exposure.coverage.unavailable_weight)}</dd></div>
              </dl>
            </article>
          );
        })}
      </div>
    </section>
  );
}

function FactorMetric({
  help,
  label,
  summary,
  value,
}: {
  help: string;
  label: string;
  summary: string;
  value: ReactNode;
}) {
  return (
    <div className="metric">
      <span className="metric-label">
        {label}
        <HelpTooltip
          className="metric-help"
          label={`Explain ${label.toLocaleLowerCase()}`}
          text={help}
        />
      </span>
      <strong>{value}</strong>
      <small>{summary}</small>
    </div>
  );
}

interface FactorPageProps {
  data: DashboardData;
  onData: (data: DashboardData) => void;
}

export function FactorPage({ data, onData }: FactorPageProps) {
  const analysis = data.factor_analysis;
  const canAttachEvidence = !["long_only_scope", "invalid_portfolio"].includes(analysis.gate);
  const [selectedKey, setSelectedKey] = useState<FactorKey>(
    analysis.exposures[0]?.key ?? "beta",
  );
  const [profile, setProfile] = useState<File | null>(null);
  const [sourceLabel, setSourceLabel] = useState("Analyst-provided factor profile");
  const [asOfDate, setAsOfDate] = useState(data.portfolio.snapshot_date);
  const [benchmark, setBenchmark] = useState("Broad equity policy benchmark");
  const [centering, setCentering] = useState(
    "Approximately benchmark-centered exposure units",
  );
  const [importBusy, setImportBusy] = useState(false);
  const [importError, setImportError] = useState<string | null>(null);
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [compilation, setCompilation] = useState<FactorCompilation | null>(
    data.factor_compilation,
  );
  const [automationBusy, setAutomationBusy] = useState(
    Boolean(data.factor_compilation && compilationIsActive(data.factor_compilation)),
  );
  const [automationError, setAutomationError] = useState<string | null>(null);
  const importRequest = useRef(0);
  const automationRequest = useRef(0);
  const automationAbort = useRef<AbortController | null>(null);
  const replacementLock = useRef<object | null>(null);
  const selected = useMemo(
    () => analysis.exposures.find((exposure) => exposure.key === selectedKey)
      ?? analysis.exposures[0],
    [analysis.exposures, selectedKey],
  );
  const railDomain = useMemo(() => {
    const largest = analysis.exposures.reduce(
      (current, exposure) => exposure.score === null
        ? current
        : Math.max(
          current,
          Math.abs(exposure.score),
          Math.abs(exposure.lower_bound),
          Math.abs(exposure.upper_bound),
        ),
      2,
    );
    return Math.ceil(largest * 2) / 2;
  }, [analysis.exposures]);

  useEffect(() => {
    importRequest.current += 1;
    setSelectedKey(analysis.exposures[0]?.key ?? "beta");
    setProfile(null);
    setSourceLabel(analysis.available ? analysis.source_label : "Analyst-provided factor profile");
    setAsOfDate(data.portfolio.snapshot_date);
    setBenchmark(analysis.available ? analysis.benchmark : "Broad equity policy benchmark");
    setCentering(
      analysis.available
        ? analysis.centering
        : "Approximately benchmark-centered exposure units",
    );
    setImportBusy(false);
    setImportError(null);
    setAdvancedOpen(false);
  }, [
    analysis.available,
    analysis.benchmark,
    analysis.centering,
    analysis.exposures,
    analysis.source_label,
    canAttachEvidence,
    data.portfolio.id,
    data.portfolio.snapshot_date,
  ]);

  const trackCompilation = useCallback(async (
    initial: FactorCompilation,
    portfolioId: string,
    request: number,
    signal: AbortSignal,
  ) => {
    let current = initial;
    setCompilation(current);
    while (compilationIsActive(current)) {
      await waitForNextPoll(current, signal);
      current = await fetchFactorCompilation(current.id, signal);
      if (request !== automationRequest.current || current.portfolio_id !== portfolioId) return;
      setCompilation(current);
    }
    const next = await fetchDashboard(portfolioId, signal);
    if (request === automationRequest.current && next.portfolio.id === portfolioId) onData(next);
  }, [onData]);

  useEffect(() => {
    automationRequest.current += 1;
    automationAbort.current?.abort();
    const request = automationRequest.current;
    const controller = new AbortController();
    const lock = {};
    automationAbort.current = controller;
    const latest = data.factor_compilation;
    setCompilation(latest);
    setAutomationError(null);
    setAutomationBusy(Boolean(latest && compilationIsActive(latest)));
    replacementLock.current = latest && compilationIsActive(latest) ? lock : null;

    if (latest && compilationIsActive(latest)) {
      void trackCompilation(latest, data.portfolio.id, request, controller.signal)
        .catch((reason: unknown) => {
          if (request === automationRequest.current && !isAbortError(reason)) {
            setAutomationError(reason instanceof Error ? reason.message : "Could not refresh factor compilation");
          }
        })
        .finally(() => {
          if (request === automationRequest.current) setAutomationBusy(false);
          if (replacementLock.current === lock) replacementLock.current = null;
        });
    }

    return () => controller.abort();
  }, [data.factor_compilation, data.portfolio.id, trackCompilation]);

  async function handleGenerate() {
    if (replacementLock.current) return;
    const lock = {};
    replacementLock.current = lock;
    automationAbort.current?.abort();
    const controller = new AbortController();
    automationAbort.current = controller;
    const request = ++automationRequest.current;
    const portfolioId = data.portfolio.id;
    setAutomationBusy(true);
    setAutomationError(null);
    try {
      const started = await startFactorCompilation(portfolioId, controller.signal);
      if (request !== automationRequest.current || started.portfolio_id !== portfolioId) return;
      await trackCompilation(started, portfolioId, request, controller.signal);
    } catch (reason) {
      if (request === automationRequest.current && !isAbortError(reason)) {
        setAutomationError(reason instanceof Error ? reason.message : "Factor compilation could not start");
      }
    } finally {
      if (request === automationRequest.current) setAutomationBusy(false);
      if (replacementLock.current === lock) replacementLock.current = null;
    }
  }

  async function handleImport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!profile || replacementLock.current) return;
    const lock = {};
    replacementLock.current = lock;
    const request = ++importRequest.current;
    const portfolioId = data.portfolio.id;
    setImportBusy(true);
    setImportError(null);
    try {
      const next = await importFactorModel(portfolioId, profile, {
        sourceLabel,
        asOfDate,
        benchmark,
        centering,
      });
      if (request === importRequest.current && next.portfolio.id === portfolioId) {
        onData(next);
        setProfile(null);
        setAdvancedOpen(false);
      }
    } catch (reason) {
      if (request === importRequest.current) {
        setImportError(reason instanceof Error ? reason.message : "Factor profile import failed");
      }
    } finally {
      if (request === importRequest.current) setImportBusy(false);
      if (replacementLock.current === lock) replacementLock.current = null;
    }
  }

  const outsideBands = analysis.exposures.filter(
    (exposure) => exposure.status === "above_band" || exposure.status === "below_band",
  ).length;
  const scoredFactors = analysis.exposures.filter((exposure) => exposure.score !== null).length;
  const minimumFactorCoverage = analysis.exposures.length
    ? Math.min(...analysis.exposures.map((exposure) => coveredWeight(exposure.coverage)))
    : analysis.coverage;
  const hasFactorResults = analysis.exposures.length > 0;
  const hasReturnsBasedEvidence = analysis.exposures.some(
    (exposure) => exposure.coverage.returns_based_weight > 0,
  );
  const hasProvidedEvidence = analysis.exposures.some(
    (exposure) => exposure.coverage.provided_weight > 0,
  );
  const automationInProgress = automationBusy || Boolean(
    compilation && compilationIsActive(compilation),
  );
  const retryableFailure = compilation?.status === "failed"
    && compilation.issues.some((issue) => issue.retryable);
  const manualEvidenceLocked = importBusy || automationInProgress;

  return (
    <div className="page-enter factor-page">
      <section className="page-heading">
        <div>
          <span>Factors</span>
          <h1>Style &amp; exposures</h1>
          <p>Understand the characteristics your portfolio currently leans toward.</p>
        </div>
      </section>

      <div className="model-callout">
        <ShieldCheck size={19} />
        <div>
          <strong>Some exposures are estimated from available market data. They are clearly labeled below.</strong>
          <p>Evidence type and missing portfolio-value coverage are shown separately for every factor.</p>
        </div>
      </div>

      {hasFactorResults && (
        <LargestTilts
          exposures={analysis.exposures}
          selectedKey={selected?.key ?? selectedKey}
          onSelect={setSelectedKey}
        />
      )}

      {!analysis.available && !canAttachEvidence && (
        <div className="locked-surface factor-scope-lock">
          <CircleAlert size={28} />
          <span>Factor capability unavailable</span>
          <h2>Resolve the portfolio scope before attaching evidence.</h2>
          <p>{hideMarketDataVendor(analysis.detail)}</p>
        </div>
      )}

      {canAttachEvidence && (
        <>
          <section className="factor-automation" aria-labelledby="factor-automation-title">
            <div className="factor-automation-intro">
              <div>
                <span>{analysis.available ? "Automated refresh" : "Automated evidence"}</span>
                <h2 id="factor-automation-title">{analysis.available ? "Refresh style exposures" : "Analyze style exposures"}</h2>
                <p>Direct characteristics are used first. Supported gaps use labeled returns-based estimates; unresolved holdings remain visible instead of being filled with invented values.</p>
              </div>
              <button className="primary-button factor-generate-button" type="button" disabled={automationInProgress || importBusy} onClick={() => void handleGenerate()}>
                {compilation?.status === "paused" ? <Clock3 size={16} /> : automationInProgress || importBusy ? <LoaderCircle className="factor-spin" size={16} /> : <RefreshCw size={16} />}
                {importBusy ? "Attaching external evidence…" : compilation?.status === "paused" ? "Waiting for provider capacity" : automationInProgress ? "Analyzing style exposures…" : retryableFailure ? analysis.available ? "Retry style exposure refresh" : "Retry style analysis" : analysis.available ? "Refresh style exposures" : "Analyze style exposures"}
              </button>
            </div>

            <div className="factor-privacy-boundary">
              <LockKeyhole size={17} aria-hidden="true" />
              <p><strong>Private by design.</strong> Public market-data requests contain only a symbol and requested date range; the factor library receives no portfolio data. A configured normalized provider may receive symbol, display name, security type, and snapshot date. Position values, weights, quantities, and cost basis stay local.</p>
            </div>

            {automationError && <p className="factor-automation-error" role="alert">{automationError}</p>}
            {compilation ? (
              <CompilationLedger
                compilation={compilation}
                scenarioConfigurable={analysis.scenario_configurable}
              />
            ) : (
              <div className="factor-automation-empty">
                <span>No automated run yet</span>
                <p>Start a run to resolve direct evidence, apply supported returns-based fallbacks, and report factor-specific gaps against this portfolio snapshot.</p>
              </div>
            )}
          </section>

          <details
            className="factor-advanced-evidence"
            open={advancedOpen}
            onToggle={(event) => setAdvancedOpen(event.currentTarget.open)}
          >
            <summary>
              <span><b>Advanced · Attach external factor evidence</b><small>For governed providers or analyst-built models that already match the normalized schema.</small></span>
              <ChevronDown size={17} aria-hidden="true" />
            </summary>
            <section className="factor-evidence-setup" aria-labelledby="factor-evidence-title">
              <div className="factor-evidence-copy">
                <span>External evidence</span>
                <h2 id="factor-evidence-title">Attach versioned security exposures</h2>
                <p>A normalized CSV can be prepared by Codex, an analyst, or a governed provider. The raw file is parsed in memory; only normalized profiles and model lineage are stored.</p>
                <code>symbol, name, profile_kind, sector, theme, country, beta … dividend_yield</code>
                <a className="factor-template-link" href="/factor-profile-template.csv" download>Download synthetic CSV template</a>
                {analysis.exclusions.length > 0 && (
                  <div className="factor-exclusions">
                    <strong>Current model gaps</strong>
                    {analysis.exclusions.map((item) => (
                      <p key={item.symbol}>{item.symbol} · {percent.format(item.weight)} · {hideMarketDataVendor(item.reason)}</p>
                    ))}
                  </div>
                )}
              </div>
              <form className="factor-import-form" onSubmit={handleImport}>
                {automationInProgress && (
                  <p className="factor-form-lock" role="status">Automated factor compilation is in progress. Manual evidence attachment unlocks when this run finishes.</p>
                )}
                <label className={`factor-file-input ${manualEvidenceLocked ? "factor-file-input--disabled" : ""}`}>
                  <FileUp size={20} />
                  <span><strong>{profile?.name ?? "Choose factor profile CSV"}</strong><small>Holding rows plus any covered completion sleeves</small></span>
                  <input disabled={manualEvidenceLocked} type="file" accept=".csv,text/csv" onChange={(event) => setProfile(event.target.files?.[0] ?? null)} />
                </label>
                <div className="factor-metadata-grid">
                  <label><span>Source label</span><input disabled={manualEvidenceLocked} required value={sourceLabel} onChange={(event) => setSourceLabel(event.target.value)} /></label>
                  <label><span>Exposure date</span><input disabled={manualEvidenceLocked} required type="date" value={asOfDate} onChange={(event) => setAsOfDate(event.target.value)} /></label>
                  <label><span>Centering benchmark</span><input disabled={manualEvidenceLocked} required value={benchmark} onChange={(event) => setBenchmark(event.target.value)} /></label>
                  <label><span>Score convention</span><input disabled={manualEvidenceLocked} required value={centering} onChange={(event) => setCentering(event.target.value)} /></label>
                </div>
                {importError && <p className="factor-form-error" role="alert">{importError}</p>}
                <button className="primary-button" type="submit" disabled={!profile || manualEvidenceLocked}>{automationInProgress ? "Automated compilation in progress" : importBusy ? "Validating profile…" : "Attach factor evidence"}</button>
              </form>
            </section>
          </details>
        </>
      )}

      {hasFactorResults && (
        <>
          <section className="metric-strip metric-strip--compact" aria-label="Factor analysis summary">
            <FactorMetric
              label="Lowest factor coverage"
              value={percent.format(minimumFactorCoverage)}
              summary="Exact coverage is shown by factor"
              help="The smallest share of positive portfolio value with usable evidence among the ten factors. A 0% result means at least one factor has no supported estimate; it does not mean the portfolio has no factor analysis."
            />
            <FactorMetric
              label="Factors with scores"
              value={`${scoredFactors} of ${analysis.exposures.length}`}
              summary="Partial scores are labeled below"
              help="How many of the ten style factors have enough evidence to calculate a score. Partial scores count here, but they are labeled below and are not evaluated against review bands."
            />
            <FactorMetric
              label="Outside review bands"
              value={outsideBands}
              summary="Illustrative directional flags"
              help="The number of fully covered factor scores above or below their illustrative review range. These flags are prompts for review, not prescribed targets or investment recommendations."
            />
            <FactorMetric
              label="Scenario destinations"
              value={analysis.completion_candidates.length}
              summary="Eligible; user approval is still required"
              help="Current fund or cash holdings and reviewed completion profiles that have factor evidence and may be approved in Rebalance Lab. Eligibility is not a recommendation, and current holdings are never approved automatically."
            />
          </section>

          <section className="factor-workspace">
            <article className="factor-exposure-panel">
              <div className="section-heading">
                <div><span>Normalized proxy scores</span><h2>Current factor posture</h2><p>Zero is a reference point, not the optimization objective. Only full-portfolio scores receive illustrative review-band states; partial scores describe covered holdings only.</p></div>
              </div>
              <div className="factor-axis" aria-hidden="true"><span>−{railDomain}</span><span>0</span><span>+{railDomain}</span></div>
              <div className="factor-exposure-list">
                {analysis.exposures.map((exposure) => (
                  <button
                    key={exposure.key}
                    className={`factor-row ${exposure.status ? `factor-row--${exposure.status}` : exposure.score === null ? "factor-row--unavailable" : "factor-row--partial"} ${selected?.key === exposure.key ? "factor-row--selected" : ""}`}
                    style={exposureStyle(exposure, railDomain)}
                    aria-pressed={selected?.key === exposure.key}
                    onClick={() => setSelectedKey(exposure.key)}
                  >
                    <span><strong>{exposure.label}</strong><small>{exposure.direction}</small></span>
                    <i className="factor-track"><b /><em /></i>
                    <span className="factor-row-value"><strong>{exposure.score === null ? "—" : signed.format(exposure.score)}</strong><small>{exposureStatusLabel(exposure)}</small></span>
                  </button>
                ))}
              </div>
            </article>

            <aside className="factor-driver-rail">
              <div className="section-heading"><div><span>Selected factor</span><h2>{selected?.label ?? "Drivers"}</h2><p>{selected?.direction}</p></div></div>
              {selected && (
                <>
                  <EvidenceCoverageRail
                    coverage={selected.coverage}
                    title={`${selected.label} evidence`}
                    detail={exposureEvidenceDetail(selected)}
                  />
                  <div className="factor-driver-group">
                    <strong>Positive contributors</strong>
                    {selected.positive_drivers.length ? selected.positive_drivers.map((driver) => (
                      <div key={driver.symbol}><span><b>{driver.symbol}</b><small>{percent.format(driver.portfolio_weight)} weight · {evidenceKindLabel[driver.evidence_kind]}</small></span><strong>{signed.format(driver.contribution)}</strong></div>
                    )) : <p>No positive contribution.</p>}
                  </div>
                  <div className="factor-driver-group">
                    <strong>Negative contributors</strong>
                    {selected.negative_drivers.length ? selected.negative_drivers.map((driver) => (
                      <div key={driver.symbol}><span><b>{driver.symbol}</b><small>{percent.format(driver.portfolio_weight)} weight · {evidenceKindLabel[driver.evidence_kind]}</small></span><strong>{signed.format(driver.contribution)}</strong></div>
                    )) : <p>No negative contribution.</p>}
                  </div>
                </>
              )}
            </aside>
          </section>

          <section className="factor-concentration-grid">
            <ConcentrationList title="Portfolio sectors" rows={analysis.sectors} />
            <ConcentrationList title="Economic themes" rows={analysis.themes} />
            <ConcentrationList title="Countries" rows={analysis.countries} />
          </section>

          <section className="methodology-footer factor-methodology">
            <strong><ShieldCheck size={16} /> Model boundary</strong>
            <div>
              <p>Model <b>{analysis.model_id}</b> · <b>{hideMarketDataVendor(analysis.source_label)}</b> · As of {analysis.as_of_date ? shortDate(analysis.as_of_date) : "unavailable"} · {analysis.benchmark}.</p>
              <p>{analysis.centering}. Sector, theme, and country weights use attached security-level classifications, not implied fund look-through. {hasReturnsBasedEvidence ? "Returns-based estimates describe historical factor co-movement and do not directly measure current issuer fundamentals. " : ""}{hasProvidedEvidence ? "Provided-model evidence preserves attached lineage without asserting a direct or returns-based method. " : ""}{analysis.risk_attribution_detail}</p>
              {analysis.source_manifest.length > 0 && (
                <div className="factor-source-lineage" role="region" aria-label="Factor source lineage">
                  <span>Source lineage</span>
                  {analysis.source_manifest.map((source) => (
                    <p key={`${source.source_label}-${source.source_version}`}>
                      <b>{hideMarketDataVendor(source.source_label)}</b>
                      <small>{publicSourceVersion(source.source_version)} · Evidence through {source.as_of_date ? shortDate(source.as_of_date) : "unavailable"}{source.retrieved_at ? ` · Retrieved ${shortDateTime(source.retrieved_at)}` : ""}</small>
                    </p>
                  ))}
                </div>
              )}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
