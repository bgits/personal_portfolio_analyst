import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type FormEvent,
} from "react";
import {
  Check,
  ChevronDown,
  Circle,
  CircleAlert,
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
import { percent, shortDate, shortDateTime } from "../lib/format";
import type {
  DashboardData,
  FactorBandStatus,
  FactorCompilation,
  FactorCompilationStage,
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
  ready: "Analysis ready",
  blocked: "Action required",
  failed: "Compilation failed",
};

const compilationBadgeLabel: Record<FactorCompilation["status"], string> = {
  queued: "Queued",
  running: "Running",
  ready: "Ready",
  blocked: "Blocked",
  failed: "Failed",
};

function compilationIsActive(compilation: FactorCompilation): boolean {
  return compilation.status === "queued" || compilation.status === "running";
}

function isAbortError(reason: unknown): boolean {
  return reason instanceof Error && reason.name === "AbortError";
}

function waitForNextPoll(signal: AbortSignal): Promise<void> {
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
    }, 900);
    signal.addEventListener("abort", handleAbort, { once: true });
  });
}

function stageState(
  compilation: FactorCompilation,
  stage: FactorCompilationStage,
): "complete" | "active" | "issue" | "pending" {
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
  if (compilationIsActive(compilation)) return "active";
  return "pending";
}

function CompilationLedger({ compilation }: { compilation: FactorCompilation }) {
  const providerLabel = compilation.provider.replaceAll("_", " ");
  const superseded = compilation.status === "ready" && !compilation.current_model;
  const providerFormulaPending = compilation.formula_version === "pending_provider_formula";
  return (
    <div className={`factor-compilation factor-compilation--${compilation.status}`} aria-live="polite">
      <div className="factor-compilation-header">
        <div>
          <span>{superseded ? "Previous run" : "Latest run"}</span>
          <h3>{superseded ? "Ready run · superseded" : compilationStatusLabel[compilation.status]}</h3>
          <p>{providerLabel} · Requested {shortDateTime(compilation.requested_at)}</p>
        </div>
        <div className={`factor-compilation-status factor-compilation-status--${compilation.status}`}>
          {compilationIsActive(compilation) && <LoaderCircle size={14} aria-hidden="true" />}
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
              {state === "issue" && <CircleAlert size={13} aria-hidden="true" />}
              {state === "pending" && <Circle size={11} aria-hidden="true" />}
              <span>{stage.label}</span>
            </li>
          );
        })}
      </ol>

      <div className="factor-compilation-facts">
        <div><span>Holdings processed</span><strong>{compilation.progress.completed_holdings} of {compilation.progress.total_holdings}</strong></div>
        <div><span>Profiles covered</span><strong>{compilation.progress.covered_holdings} of {compilation.progress.total_holdings}</strong></div>
        <div><span>{superseded ? "Run validation" : "Exposure analysis"}</span><strong>{compilation.analysis_ready ? "Ready" : "Waiting"}</strong></div>
        <div><span>Rebalance inputs</span><strong>{compilation.rebalance_ready ? "Ready" : "Incomplete"}</strong></div>
      </div>

      {superseded && (
        <div className="factor-superseded-note">
          <CircleAlert size={16} aria-hidden="true" />
          <p><strong>This ready run is no longer the current model.</strong> Newer factor evidence is attached to this portfolio.</p>
        </div>
      )}

      {compilation.analysis_ready && !compilation.rebalance_ready && !superseded && (
        <div className="factor-readiness-note">
          <CircleAlert size={16} aria-hidden="true" />
          <p><strong>Exposure analysis is ready.</strong> Factor guardrail rebalancing needs at least one governed completion-sleeve profile.</p>
        </div>
      )}

      {compilation.previous_model_preserved && (
        <div className="factor-preserved-note">
          <ShieldCheck size={16} aria-hidden="true" />
          <p><strong>Previous analysis preserved.</strong> This run did not replace the last valid model.</p>
        </div>
      )}

      {compilation.issues.length > 0 && (
        <div className="factor-compilation-issues">
          <strong>{compilation.status === "failed" ? "Run errors" : "What needs attention"}</strong>
          {compilation.issues.map((issue, index) => (
            <div key={`${issue.code}-${issue.symbol ?? "portfolio"}-${index}`}>
              <CircleAlert size={15} aria-hidden="true" />
              <p><b>{issue.symbol ? `${issue.symbol} · ` : ""}{issue.message}</b><small>{issue.code.replaceAll("_", " ")}{issue.retryable ? " · Retry is supported" : " · Setup change required"}</small></p>
            </div>
          ))}
        </div>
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
  return {
    "--factor-score": railPosition(exposure.score, domain),
    "--factor-lower": railPosition(exposure.lower_bound, domain),
    "--factor-upper": railPosition(exposure.upper_bound, domain),
  } as CSSProperties;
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
      (current, exposure) => Math.max(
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
      await waitForNextPoll(signal);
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
    (exposure) => exposure.status !== "inside_band",
  ).length;
  const largestTheme = analysis.themes[0];
  const automationInProgress = automationBusy || Boolean(
    compilation && compilationIsActive(compilation),
  );
  const manualEvidenceLocked = importBusy || automationInProgress;

  return (
    <div className="page-enter factor-page">
      <section className="page-heading">
        <div>
          <span>Factors</span>
          <h1>Style-factor exposure</h1>
          <p>Separate security characteristics, direct sectors, and economic themes before setting portfolio guardrails.</p>
        </div>
        <div className="factor-heading-actions">
          <div className="model-badge">{analysis.model_id}</div>
        </div>
      </section>

      <div className="model-callout">
        <CircleAlert size={19} />
        <div>
          <strong>This is a style-factor proxy, not licensed MSCI Barra output.</strong>
          <p>{analysis.detail}{analysis.available ? ` Coverage is ${percent.format(analysis.coverage)} of positive portfolio value.` : ""}</p>
        </div>
      </div>

      {!analysis.available && !canAttachEvidence && (
        <div className="locked-surface factor-scope-lock">
          <CircleAlert size={28} />
          <span>Factor capability unavailable</span>
          <h2>Resolve the portfolio scope before attaching evidence.</h2>
          <p>{analysis.detail}</p>
        </div>
      )}

      {canAttachEvidence && (
        <>
          <section className="factor-automation" aria-labelledby="factor-automation-title">
            <div className="factor-automation-intro">
              <div>
                <span>{analysis.available ? "Automated refresh" : "Automated evidence"}</span>
                <h2 id="factor-automation-title">{analysis.available ? "Refresh factor analysis" : "Generate factor analysis"}</h2>
                <p>The configured evidence service resolves classifications and benchmark-centered style profiles. The portfolio service validates complete coverage before attaching a new model.</p>
              </div>
              <button className="primary-button factor-generate-button" type="button" disabled={automationInProgress || importBusy} onClick={() => void handleGenerate()}>
                {automationInProgress || importBusy ? <LoaderCircle className="factor-spin" size={16} /> : <RefreshCw size={16} />}
                {importBusy ? "Attaching external evidence…" : automationInProgress ? "Compiling factor evidence…" : analysis.available ? "Refresh factor analysis" : "Generate factor analysis"}
              </button>
            </div>

            <div className="factor-privacy-boundary">
              <LockKeyhole size={17} aria-hidden="true" />
              <p><strong>Private by design.</strong> Symbol, display name, current brokerage security type, and snapshot date may be sent to the configured provider. Position values, weights, quantities, and cost basis stay local.</p>
            </div>

            {automationError && <p className="factor-automation-error" role="alert">{automationError}</p>}
            {compilation ? (
              <CompilationLedger compilation={compilation} />
            ) : (
              <div className="factor-automation-empty">
                <span>No automated run yet</span>
                <p>Start a run to check provider access, compile the portfolio snapshot, and attach evidence only after the complete model passes validation.</p>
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
                      <p key={item.symbol}>{item.symbol} · {percent.format(item.weight)} · {item.reason}</p>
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

      {analysis.available && (
        <>
          <section className="metric-strip metric-strip--compact">
            <div className="metric"><span>Exposure coverage</span><strong>{percent.format(analysis.coverage)}</strong><small>{analysis.profile_count} normalized profiles</small></div>
            <div className="metric"><span>Outside review bands</span><strong>{outsideBands}</strong><small>Illustrative directional flags</small></div>
            <div className="metric"><span>Largest theme</span><strong>{largestTheme ? percent.format(largestTheme.weight) : "—"}</strong><small>{largestTheme?.label ?? "No classified themes"}</small></div>
            <div className="metric"><span>Completion sleeves</span><strong>{analysis.completion_sleeves}</strong><small>Covered scenario destinations</small></div>
          </section>

          <section className="factor-workspace">
            <article className="factor-exposure-panel">
              <div className="section-heading">
                <div><span>Benchmark-centered scores</span><h2>Current factor posture</h2><p>Zero is a reference point, not the optimization objective. Shaded intervals are illustrative review bands; edit scenario bands in Rebalance Lab.</p></div>
              </div>
              <div className="factor-axis" aria-hidden="true"><span>−{railDomain}</span><span>0</span><span>+{railDomain}</span></div>
              <div className="factor-exposure-list">
                {analysis.exposures.map((exposure) => (
                  <button
                    key={exposure.key}
                    className={`factor-row factor-row--${exposure.status} ${selected?.key === exposure.key ? "factor-row--selected" : ""}`}
                    style={exposureStyle(exposure, railDomain)}
                    aria-pressed={selected?.key === exposure.key}
                    onClick={() => setSelectedKey(exposure.key)}
                  >
                    <span><strong>{exposure.label}</strong><small>{exposure.direction}</small></span>
                    <i className="factor-track"><b /><em /></i>
                    <span className="factor-row-value"><strong>{signed.format(exposure.score)}</strong><small>{statusLabel[exposure.status]}</small></span>
                  </button>
                ))}
              </div>
            </article>

            <aside className="factor-driver-rail">
              <div className="section-heading"><div><span>Selected factor</span><h2>{selected?.label ?? "Drivers"}</h2><p>{selected?.direction}</p></div></div>
              {selected && (
                <>
                  <div className="factor-driver-group">
                    <strong>Positive contributors</strong>
                    {selected.positive_drivers.length ? selected.positive_drivers.map((driver) => (
                      <div key={driver.symbol}><span><b>{driver.symbol}</b><small>{percent.format(driver.portfolio_weight)} weight</small></span><strong>{signed.format(driver.contribution)}</strong></div>
                    )) : <p>No positive contribution.</p>}
                  </div>
                  <div className="factor-driver-group">
                    <strong>Negative contributors</strong>
                    {selected.negative_drivers.length ? selected.negative_drivers.map((driver) => (
                      <div key={driver.symbol}><span><b>{driver.symbol}</b><small>{percent.format(driver.portfolio_weight)} weight</small></span><strong>{signed.format(driver.contribution)}</strong></div>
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
              <p><b>{analysis.source_label}</b> · As of {analysis.as_of_date ? shortDate(analysis.as_of_date) : "unavailable"} · {analysis.benchmark}.</p>
              <p>{analysis.centering}. Sector, theme, and country weights use attached security-level classifications, not look-through fund exposures. {analysis.risk_attribution_detail}</p>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
