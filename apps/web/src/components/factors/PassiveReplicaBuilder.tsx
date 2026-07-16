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
import { shortDateTime } from "../../lib/format";
import type {
  DashboardData,
  PassiveReplicaCompilation,
  PassiveReplicaCompilationStage,
} from "../../types";
import { PassiveReplicaResult } from "./PassiveReplicaResult";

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
  return compilation?.status === "queued"
    || compilation?.status === "running"
    || compilation?.status === "paused";
}

function isAbortError(reason: unknown): boolean {
  return reason instanceof DOMException && reason.name === "AbortError";
}

function waitForPoll(signal: AbortSignal, delay: number): Promise<void> {
  return new Promise((resolve, reject) => {
    const timeout = window.setTimeout(resolve, delay);
    signal.addEventListener("abort", () => {
      window.clearTimeout(timeout);
      reject(new DOMException("Aborted", "AbortError"));
    }, { once: true });
  });
}

function pollDelay(compilation: PassiveReplicaCompilation): number {
  if (compilation.status !== "paused" || !compilation.next_retry_at) return 750;
  const untilRetry = new Date(compilation.next_retry_at).getTime() - Date.now();
  return Math.min(15_000, Math.max(1_000, untilRetry));
}

export function PassiveReplicaBuilder({
  data,
  onData,
}: {
  data: DashboardData;
  onData: (data: DashboardData) => void;
}) {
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
    let current = initial;
    setCompilation(current);
    while (isActive(current)) {
      await waitForPoll(signal, pollDelay(current));
      current = await fetchPassiveReplicaCompilation(current.id, signal);
      if (request !== requestRef.current || current.portfolio_id !== portfolioId) return;
      setCompilation(current);
    }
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
  const unavailable = !data.daily_returns.available;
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
          <h2 id="passive-replica-builder-heading">Approximate the portfolio with standard index proxies</h2>
          <p>Fit a small long-only ETF-proxy mix to the portfolio&apos;s historical public-factor loadings, then test the frozen mix on later observations.</p>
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
        <p><strong>Different evidence, different question.</strong> Current Factors scores describe today&apos;s covered holdings. This replica uses historical daily returns and public factor returns; it is not a custom index, licensed Barra model, product recommendation, or trade.</p>
      </div>

      {unavailable && (
        <p className="passive-replica-builder__message">Reviewed daily account values and cash flows are required before the historical replica can be built.</p>
      )}
      {error && <p className="factor-automation-error" role="alert">{error}</p>}

      <div className="passive-replica-run" data-status={compilation?.status ?? "empty"}>
        <div className="passive-replica-run__summary">
          <div><span>Replica run</span><strong>{statusLabel}</strong></div>
          <small>{compilation ? `${compilation.provider.replaceAll("_", " ")} · Requested ${shortDateTime(compilation.requested_at)}` : "No provider work starts until you ask for it."}</small>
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
            <small>{compilation.progress.cached_symbols} reused · {compilation.progress.fetched_symbols} fetched</small>
            {paused && compilation.next_retry_at && (
              <small>Resumes automatically after {shortDateTime(compilation.next_retry_at)}</small>
            )}
          </div>
        )}
        {compilation?.issue && (
          <div className="passive-replica-run__issue" role="status">
            <CircleAlert size={16} />
            <p><strong>{compilation.issue.message}</strong>{compilation.prior_result_preserved ? " The prior validated replica remains available on Performance." : ""}</p>
          </div>
        )}
        {compilation?.status === "ready" && (
          <p className="passive-replica-run__ready">The full comparison path, frozen weights, factor-loading differences, and holdout validation are ready on Performance.</p>
        )}
      </div>

      <PassiveReplicaResult replica={data.passive_replica} />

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
        <p>Catalog membership is governed and versioned. Inclusion supports comparison only; it is not approval, a recommendation, or an instruction to transact.</p>
      </details>
    </section>
  );
}
