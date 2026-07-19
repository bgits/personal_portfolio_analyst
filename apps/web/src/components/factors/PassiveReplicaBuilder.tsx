import { useCallback, useEffect, useRef, useState } from "react";
import {
  Check,
  Clock3,
  Circle,
  CircleAlert,
  ExternalLink,
  LoaderCircle,
  RefreshCw,
} from "lucide-react";
import {
  fetchDashboard,
  fetchPassiveReplicaCompilation,
  startPassiveReplicaCompilation,
} from "../../api";
import {
  durableJobIsActive,
  isAbortError,
  pollDurableJob,
} from "../../lib/durableJobPolling";
import { shortDateTime } from "../../lib/format";
import { hideMarketDataVendor, investorEvidenceCopy } from "../../lib/presentationCopy";
import type {
  DashboardData,
  PassiveReplicaCompilation,
  PassiveReplicaCompilationStage,
} from "../../types";

const STAGES: Array<[PassiveReplicaCompilationStage, string]> = [
  ["queued", "Queued"],
  ["market_data", "Proxy prices"],
  ["factor_alignment", "Factor alignment"],
  ["replica_fit", "Replica fit"],
  ["holdout_validation", "Holdout check"],
  ["persistence", "Save result"],
  ["complete", "Complete"],
];

const STAGE_INDEX = new Map(STAGES.map(([stage], index) => [stage, index]));

function isActive(compilation: PassiveReplicaCompilation | null): boolean {
  return durableJobIsActive(compilation);
}

export function PassiveReplicaBuilder({
  data,
  onData,
}: {
  data: DashboardData;
  onData: (data: DashboardData) => void;
}) {
  const illustrativeDemo = data.portfolio.is_demo
    && data.daily_returns.evidence_status === "hypothetical_historical";
  const [compilation, setCompilation] = useState(data.passive_replica_compilation);
  const [busy, setBusy] = useState(isActive(data.passive_replica_compilation));
  const [error, setError] = useState<string | null>(null);
  const requestRef = useRef(0);
  const abortRef = useRef<AbortController | null>(null);
  const lockRef = useRef(false);

  const track = useCallback(async (
    initial: PassiveReplicaCompilation,
    portfolioId: string,
    request: number,
    signal: AbortSignal,
  ) => {
    const current = await pollDurableJob(initial, {
      signal,
      defaultDelayMs: 750,
      fetchNext: (compilation, activeSignal) => (
        fetchPassiveReplicaCompilation(compilation.id, activeSignal)
      ),
      accept: (compilation) => (
        request === requestRef.current && compilation.portfolio_id === portfolioId
      ),
      onUpdate: setCompilation,
    });
    if (!current) return;
    const next = await fetchDashboard(portfolioId, signal);
    if (request === requestRef.current && next.portfolio.id === portfolioId) onData(next);
  }, [onData]);

  useEffect(() => {
    requestRef.current += 1;
    abortRef.current?.abort();
    const request = requestRef.current;
    const controller = new AbortController();
    abortRef.current = controller;
    const latest = data.passive_replica_compilation;
    setCompilation(latest);
    setBusy(isActive(latest));
    setError(null);

    if (latest && isActive(latest)) {
      lockRef.current = true;
      void track(latest, data.portfolio.id, request, controller.signal)
        .catch((reason: unknown) => {
          if (request === requestRef.current && !isAbortError(reason)) {
            setError(reason instanceof Error ? reason.message : "Could not refresh replica status");
          }
        })
        .finally(() => {
          if (request === requestRef.current) setBusy(false);
          lockRef.current = false;
        });
    }
    return () => controller.abort();
  }, [data.passive_replica_compilation, data.portfolio.id, track]);

  async function handleBuild() {
    if (lockRef.current) return;
    lockRef.current = true;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const request = ++requestRef.current;
    const portfolioId = data.portfolio.id;
    setBusy(true);
    setError(null);
    try {
      const started = await startPassiveReplicaCompilation(portfolioId, controller.signal);
      if (request !== requestRef.current || started.portfolio_id !== portfolioId) return;
      await track(started, portfolioId, request, controller.signal);
    } catch (reason) {
      if (request === requestRef.current && !isAbortError(reason)) {
        setError(reason instanceof Error ? reason.message : "Passive replica could not start");
      }
    } finally {
      if (request === requestRef.current) setBusy(false);
      lockRef.current = false;
    }
  }

  const currentStage = STAGE_INDEX.get(compilation?.stage ?? "queued") ?? 0;
  const ineligible = compilation?.status === "blocked"
    && ["daily_returns_unavailable", "insufficient_history"].includes(compilation.issue?.code ?? "");
  const unavailable = !data.daily_returns.available || ineligible;
  const paused = compilation?.status === "paused";
  const statusLabel = compilation?.status === "ready"
    ? "Replica ready"
    : paused
      ? "Waiting for quota reset"
    : compilation?.status === "blocked"
      ? "Needs attention"
      : compilation?.status === "failed"
        ? "Run failed"
        : busy
          ? "Building replica"
          : "Not built yet";

  return (
    <section className="passive-replica-builder" aria-labelledby="passive-replica-builder-heading">
      <div className="section-heading passive-replica-builder__heading">
        <div>
          <span>Passive comparison</span>
          <h2 id="passive-replica-builder-heading">{illustrativeDemo ? "Demo passive mix" : "Build a comparable mix of index funds"}</h2>
          <p>{illustrativeDemo ? "This demo automatically fits a small long-only ETF mix to its bundled historical return path and tests the fixed weights on later observed dates." : "After daily account history is set up, the application builds a small long-only ETF mix and tests the fixed weights on later dates."}</p>
        </div>
        <button
          className="primary-button passive-replica-builder__action"
          type="button"
          disabled={busy || unavailable}
          onClick={() => void handleBuild()}
        >
          {paused ? <Clock3 size={16} /> : busy ? <LoaderCircle className="factor-spin" size={16} /> : <RefreshCw size={16} />}
          {paused ? "Waiting for quota reset" : busy ? "Fitting passive replica…" : data.passive_replica.available ? "Refit passive replica" : "Build passive replica"}
        </button>
      </div>

      <div className="passive-replica-boundary">
        <CircleAlert size={17} aria-hidden="true" />
        <p><strong>Historical comparison.</strong> {illustrativeDemo ? "This demo uses a hypothetical portfolio built from bundled observed returns plus bundled public factors, then tests fixed fund weights on later dates." : "This mix uses daily portfolio returns and public factor data, then tests fixed fund weights on later dates."} It is not a custom index, product recommendation, or trade.</p>
      </div>

      {unavailable && (
        <p className="passive-replica-builder__message">{compilation?.issue ? investorEvidenceCopy(compilation.issue.message) : illustrativeDemo ? "The bundled demo inputs did not load correctly. Restart the local application to restore them." : "Daily account values and cash flows are required before the historical comparison can be built."}</p>
      )}
      {error && <p className="factor-automation-error" role="alert">{hideMarketDataVendor(error)}</p>}

      <div className="passive-replica-run" data-status={compilation?.status ?? "empty"}>
        <div className="passive-replica-run__summary">
          <div><span>Replica run</span><strong>{statusLabel}</strong></div>
          <small>{compilation ? `Requested ${shortDateTime(compilation.requested_at)}` : illustrativeDemo ? "Preparation starts automatically with the demo." : "Preparation starts automatically after daily account history is set up."}</small>
        </div>
        {compilation && (
          <ol className="passive-replica-stages" aria-label="Passive replica generation stages">
            {STAGES.map(([stage, label], index) => {
              const complete = compilation.status === "ready" || index < currentStage;
              const active = compilation.status !== "paused" && isActive(compilation) && index === currentStage;
              const waiting = compilation.status === "paused" && index === currentStage;
              return (
                <li className={complete ? "is-complete" : active ? "is-active" : waiting ? "is-paused" : ""} key={stage}>
                  {complete ? <Check size={14} /> : active ? <LoaderCircle className="factor-spin" size={14} /> : waiting ? <Clock3 size={14} /> : <Circle size={10} />}
                  <span>{label}</span>
                </li>
              );
            })}
          </ol>
        )}
        {compilation && compilation.progress.total_symbols > 0 && (
          <div className="passive-replica-run__progress" role="status">
            <span>Proxy prices</span>
            <strong>{compilation.progress.completed_symbols} of {compilation.progress.total_symbols}</strong>
            <small>{illustrativeDemo ? `${compilation.progress.completed_symbols} loaded locally` : `${compilation.progress.cached_symbols} reused · ${compilation.progress.fetched_symbols} fetched`}</small>
            {paused && compilation.next_retry_at && (
              <small>Resumes automatically after {shortDateTime(compilation.next_retry_at)}</small>
            )}
          </div>
        )}
        {compilation?.issue && (
          <div className="passive-replica-run__issue" role="status">
            <CircleAlert size={16} />
            <p><strong>{hideMarketDataVendor(compilation.issue.message)}</strong>{compilation.prior_result_preserved ? " The prior validated replica remains available on Performance." : ""}</p>
          </div>
        )}
        {compilation?.status === "ready" && (
          <p className="passive-replica-run__ready">The full comparison path, frozen weights, factor-loading differences, and holdout validation are ready on Performance.</p>
        )}
      </div>

      <details className="passive-replica-catalog">
        <summary>Eligible proxy catalog · {data.passive_replica_catalog.length} research instruments</summary>
        <div>
          {data.passive_replica_catalog.map((item) => (
            <a href={item.official_url} target="_blank" rel="noreferrer" key={item.symbol}>
              <b>{item.symbol}</b>
              <span>{item.category}<small>{item.sponsor} · {item.tracked_exposure}</small></span>
              <ExternalLink size={14} aria-hidden="true" />
            </a>
          ))}
        </div>
        <p>The available fund list is versioned. Inclusion supports comparison only; it is not approval, a recommendation, or an instruction to transact.</p>
      </details>
    </section>
  );
}
