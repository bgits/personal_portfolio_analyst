import { CircleAlert, Gauge, LoaderCircle, Scale } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { percent, shortDate, signedPercent } from "../../lib/format";
import {
  buildPassiveLeveragePreview,
  type PassiveLeveragePreview,
} from "../../lib/passiveLeveragePreview";
import type {
  PassiveLeverageAnalysis,
  PassiveLeverageRequest,
  PassiveLeverageSource,
} from "../../types";
import { PassiveLeveragePathChart } from "./PassiveLeveragePathChart";

const DEFAULT_MARGIN_PERCENT = 6;
const DEFAULT_EXPOSURE = 1;
const INPUT_DEBOUNCE_MS = 250;

type PassiveLeverageRunner = (
  request: PassiveLeverageRequest,
  signal: AbortSignal,
) => Promise<PassiveLeverageAnalysis>;

export function PassiveLeverageLab({
  portfolioId,
  benchmarkSymbol,
  benchmarkName,
  replicaFundCount,
  onRun,
}: {
  portfolioId: string;
  benchmarkSymbol: string;
  benchmarkName: string;
  replicaFundCount: number;
  onRun?: PassiveLeverageRunner;
}) {
  const [source, setSource] = useState<PassiveLeverageSource>("replica");
  const [exposure, setExposure] = useState(DEFAULT_EXPOSURE);
  const [marginDraft, setMarginDraft] = useState(String(DEFAULT_MARGIN_PERCENT));
  const [result, setResult] = useState<PassiveLeverageAnalysis | null>(null);
  const [preview, setPreview] = useState<PassiveLeveragePreview | null>(null);
  const [busy, setBusy] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const runnerRef = useRef(onRun);
  const resultRef = useRef(result);
  const requestId = useRef(0);
  const controllerRef = useRef<AbortController | null>(null);
  const timerRef = useRef<number | null>(null);
  const previewFrameRef = useRef<number | null>(null);
  const previewDraftRef = useRef<PassiveLeverageRequest | null>(null);

  runnerRef.current = onRun;
  resultRef.current = result;

  useEffect(() => {
    const controller = new AbortController();
    controllerRef.current = controller;
    const currentRequest = ++requestId.current;
    setSource("replica");
    setExposure(DEFAULT_EXPOSURE);
    setMarginDraft(String(DEFAULT_MARGIN_PERCENT));
    setResult(null);
    setPreview(null);
    setError(null);
    if (runnerRef.current) {
      setBusy(true);
      setVerifying(true);
      void runnerRef.current(
        {
          source: "replica",
          exposure: DEFAULT_EXPOSURE,
          annual_margin_rate: DEFAULT_MARGIN_PERCENT / 100,
        },
        controller.signal,
      ).then((next) => {
        if (currentRequest === requestId.current) {
          setResult(next);
          setPreview(null);
          previewDraftRef.current = null;
        }
      }).catch((reason: unknown) => {
        if (
          currentRequest === requestId.current
          && !(reason instanceof DOMException && reason.name === "AbortError")
        ) {
          setPreview(null);
          setError(reason instanceof Error ? reason.message : "Passive scenario failed");
        }
      }).finally(() => {
        if (currentRequest === requestId.current) {
          setBusy(false);
          setVerifying(false);
        }
      });
    }
    return () => {
      controller.abort();
      if (timerRef.current !== null) window.clearTimeout(timerRef.current);
      if (previewFrameRef.current !== null) {
        window.cancelAnimationFrame(previewFrameRef.current);
      }
    };
  }, [portfolioId]);

  useEffect(() => {
    function settlePreviewForPrint() {
      previewDraftRef.current = null;
      if (previewFrameRef.current !== null) {
        window.cancelAnimationFrame(previewFrameRef.current);
        previewFrameRef.current = null;
      }
      setPreview(null);
    }

    window.addEventListener("beforeprint", settlePreviewForPrint);
    return () => window.removeEventListener("beforeprint", settlePreviewForPrint);
  }, []);

  function clearPreview() {
    previewDraftRef.current = null;
    if (previewFrameRef.current !== null) {
      window.cancelAnimationFrame(previewFrameRef.current);
      previewFrameRef.current = null;
    }
    setPreview(null);
  }

  function schedulePreview(next: PassiveLeverageRequest) {
    previewDraftRef.current = next;
    if (previewFrameRef.current !== null) return;
    previewFrameRef.current = window.requestAnimationFrame(() => {
      previewFrameRef.current = null;
      const basis = resultRef.current;
      const draft = previewDraftRef.current;
      setPreview(basis && draft ? buildPassiveLeveragePreview(basis, draft) : null);
    });
  }

  async function run(next: PassiveLeverageRequest) {
    if (!runnerRef.current) return;
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    const currentRequest = ++requestId.current;
    setBusy(true);
    setVerifying(true);
    setError(null);
    try {
      const nextResult = await runnerRef.current(next, controller.signal);
      if (currentRequest === requestId.current) {
        setResult(nextResult);
        setPreview(null);
        previewDraftRef.current = null;
      }
    } catch (reason) {
      if (
        currentRequest === requestId.current
        && !(reason instanceof DOMException && reason.name === "AbortError")
      ) {
        clearPreview();
        setError(reason instanceof Error ? reason.message : "Passive scenario failed");
      }
    } finally {
      if (currentRequest === requestId.current) {
        setBusy(false);
        setVerifying(false);
      }
    }
  }

  function schedule(nextSource: PassiveLeverageSource, nextExposure: number, margin: number) {
    if (!runnerRef.current) return;
    if (timerRef.current !== null) window.clearTimeout(timerRef.current);
    controllerRef.current?.abort();
    requestId.current += 1;
    setBusy(true);
    setVerifying(false);
    setError(null);
    timerRef.current = window.setTimeout(() => {
      timerRef.current = null;
      void run({
        source: nextSource,
        exposure: nextExposure,
        annual_margin_rate: margin / 100,
      });
    }, INPUT_DEBOUNCE_MS);
  }

  function selectSource(nextSource: PassiveLeverageSource) {
    const margin = Number(marginDraft);
    clearPreview();
    setSource(nextSource);
    if (Number.isFinite(margin) && margin >= 0 && margin <= 30) {
      void run({
        source: nextSource,
        exposure,
        annual_margin_rate: margin / 100,
      });
    }
  }

  function updateExposure(nextExposure: number) {
    const margin = Number(marginDraft);
    setExposure(nextExposure);
    if (Number.isFinite(margin) && margin >= 0 && margin <= 30) {
      schedulePreview({
        source,
        exposure: nextExposure,
        annual_margin_rate: margin / 100,
      });
      schedule(source, nextExposure, margin);
    }
  }

  function updateMargin(raw: string) {
    setMarginDraft(raw);
    const margin = Number(raw);
    if (!Number.isFinite(margin) || margin < 0 || margin > 30) {
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current);
        timerRef.current = null;
      }
      controllerRef.current?.abort();
      requestId.current += 1;
      clearPreview();
      setBusy(false);
      setVerifying(false);
      setError(null);
      return;
    }
    schedulePreview({ source, exposure, annual_margin_rate: margin / 100 });
    schedule(source, exposure, margin);
  }

  function matchPortfolioVolatility() {
    if (!result) return;
    const matchedExposure = result.volatility_match_exposure;
    const margin = Number(marginDraft);
    setExposure(matchedExposure);
    if (Number.isFinite(margin)) {
      schedulePreview({
        source,
        exposure: matchedExposure,
        annual_margin_rate: margin / 100,
      });
      void run({
        source,
        exposure: matchedExposure,
        annual_margin_rate: margin / 100,
      });
    }
  }

  const numericMargin = Number(marginDraft);
  const marginInvalid = marginDraft.trim() === ""
    || !Number.isFinite(numericMargin)
    || numericMargin < 0
    || numericMargin > 30;
  const borrowedShare = Math.max(exposure - 1, 0);
  const gap = result?.portfolio_minus_scenario_return ?? 0;
  const resultMatchesDraft = result !== null
    && result.source === source
    && Math.abs(result.exposure - exposure) < 1e-8
    && !marginInvalid
    && Math.abs(result.annual_margin_rate - numericMargin / 100) < 1e-8;
  const previewActive = preview !== null
    && preview.source === source
    && !marginInvalid
    && !resultMatchesDraft;
  const status = previewActive
    ? verifying ? "Checking preview" : "Previewing chart"
    : verifying
      ? result ? "Checking scenario" : "Building scenario"
      : busy
        ? "Preparing preview"
        : resultMatchesDraft
          ? "Scenario current"
          : "Adjust an assumption";

  return (
    <section className="passive-leverage-lab" aria-labelledby="passive-leverage-heading">
      <div className="passive-leverage-lab__heading">
        <div>
          <span>Risk-scaled passive test</span>
          <h3 id="passive-leverage-heading">How close does passive get at the risk you choose?</h3>
          <p>Choose a passive path, set its daily-reset exposure, and include your borrowing cost above 100%.</p>
        </div>
        <div className="passive-leverage-lab__status" aria-live="polite">
          {verifying && <LoaderCircle className="factor-spin" size={15} aria-label="Checking passive scenario" />}
          <span>{status}</span>
        </div>
      </div>

      <div className="passive-leverage-workspace">
        <div className="passive-leverage-controls">
          <fieldset className="passive-leverage-source">
            <legend>Passive source</legend>
            <button
              type="button"
              aria-pressed={source === "benchmark"}
              onClick={() => selectSource("benchmark")}
            >
              <Gauge size={17} aria-hidden="true" />
              <span><strong>{benchmarkSymbol} ETF proxy</strong><small>{benchmarkName}</small></span>
            </button>
            <button
              type="button"
              aria-pressed={source === "replica"}
              onClick={() => selectSource("replica")}
            >
              <Scale size={17} aria-hidden="true" />
              <span><strong>Replica index</strong><small>{replicaFundCount}-fund frozen mix</small></span>
            </button>
          </fieldset>

          <div className="passive-leverage-exposure">
            <div className="passive-leverage-control-label">
              <label htmlFor="passive-leverage-exposure">Passive exposure</label>
              <output htmlFor="passive-leverage-exposure">{percent.format(exposure)}</output>
            </div>
            <input
              id="passive-leverage-exposure"
              type="range"
              min="0.25"
              max="3"
              step="0.01"
              value={exposure}
              onChange={(event) => updateExposure(Number(event.target.value))}
            />
            <div className="passive-leverage-range-scale" aria-hidden="true">
              <span>25%</span><span>100%</span><span>200%</span><span>300%</span>
            </div>
            <p>
              {borrowedShare > 0
                ? `${percent.format(borrowedShare)} modeled as borrowed capital.`
                : exposure < 1
                  ? `${percent.format(1 - exposure)} held as non-interest-bearing cash.`
                  : "Fully invested with no modeled borrowing."}
            </p>
          </div>

          <button
            className="passive-leverage-match"
            type="button"
            disabled={!result || busy}
            onClick={matchPortfolioVolatility}
          >
            <span><Gauge size={16} aria-hidden="true" /> Match portfolio volatility</span>
            <strong>{result ? percent.format(result.volatility_match_exposure) : "—"} exposure</strong>
            {result?.volatility_match_limited && <small>Nearest allowed exposure</small>}
          </button>

          <label className="passive-leverage-margin" htmlFor="passive-leverage-margin">
            <span>Annual margin rate</span>
            <span className="passive-leverage-margin__field">
              <input
                id="passive-leverage-margin"
                type="number"
                inputMode="decimal"
                min="0"
                max="30"
                step="0.25"
                value={marginDraft}
                aria-label="Annual margin rate"
                aria-invalid={marginInvalid}
                aria-describedby="passive-leverage-margin-note"
                onChange={(event) => updateMargin(event.target.value)}
                onBlur={() => {
                  if (!marginInvalid) {
                    void run({ source, exposure, annual_margin_rate: numericMargin / 100 });
                  }
                }}
              />
              <strong>%</strong>
            </span>
            <small id="passive-leverage-margin-note">
              {marginInvalid
                ? "Enter an annual rate from 0% to 30%."
                : "Editable assumption · charged only above 100% exposure"}
            </small>
          </label>
        </div>

        <div
          className={previewActive ? "passive-leverage-result is-previewing" : "passive-leverage-result"}
          aria-live="polite"
          aria-busy={busy}
        >
          {result ? (
            <>
              <div className="passive-leverage-result__summary" key={`${result.source}-${result.exposure}-${result.annual_margin_rate}`}>
                <div>
                  <span>{result.source_symbol} scenario return</span>
                  <strong>{signedPercent.format(result.scenario_cumulative_return)}</strong>
                  <small>{shortDate(result.start_date)} – {shortDate(result.end_date)}</small>
                </div>
                <div className={gap > 0 ? "is-portfolio-ahead" : gap < 0 ? "is-passive-ahead" : ""}>
                  <span>{gap >= 0 ? "Portfolio finished ahead by" : "Passive scenario finished ahead by"}</span>
                  <strong>{percent.format(Math.abs(gap))}</strong>
                  <small>Historical return gap · not alpha</small>
                </div>
              </div>

              <PassiveLeveragePathChart
                result={result}
                points={previewActive ? preview.points : result.points}
                preview={previewActive}
              />

              <dl className="passive-leverage-metrics" aria-label="Leveraged passive scenario metrics">
                <div><dt>Modeled volatility</dt><dd>{percent.format(result.scenario_volatility)}</dd><small>Portfolio {percent.format(result.portfolio_volatility)}</small></div>
                <div><dt>Financing drag</dt><dd>{percent.format(result.financing_drag)}</dd><small>Return reduction over the path</small></div>
                <div><dt>Tracking error</dt><dd>{percent.format(result.annualized_tracking_error)}</dd><small>Annualized versus portfolio</small></div>
                <div><dt>Maximum drawdown</dt><dd>{signedPercent.format(result.maximum_drawdown)}</dd><small>Financed scenario path</small></div>
              </dl>

              <p className="passive-leverage-result__method">
                <strong>{percent.format(result.exposure)} exposure</strong>
                <span>{percent.format(result.borrowed_share)} borrowed</span>
                <span>{percent.format(result.annual_margin_rate)} annual margin</span>
                <span>{result.observations} aligned returns</span>
              </p>
            </>
          ) : (
            <div className="passive-leverage-result__empty">
              <LoaderCircle className={busy ? "factor-spin" : ""} size={22} aria-hidden="true" />
              <h4>{busy ? "Building the first scenario…" : "Scenario unavailable"}</h4>
              <p>{error ?? "A complete comparable passive path is required."}</p>
            </div>
          )}
          {error && result && <p className="passive-leverage-error" role="alert">{error}</p>}
        </div>
      </div>

      <div className="passive-leverage-disclosure" role="note">
        <CircleAlert size={17} aria-hidden="true" />
        <p><strong>Historical what-if, not a leverage recommendation.</strong> Exposure resets on every aligned return observation. The 6% starting margin rate is illustrative and should be replaced with the user&apos;s rate. Margin calls, liquidation, changing rates, taxes, spreads, fund fees, and turnover are not modeled. A smaller return gap does not establish true alpha.</p>
      </div>
    </section>
  );
}
