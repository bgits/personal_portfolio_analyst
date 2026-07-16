import { useMemo, useRef, useState } from "react";
import { CircleAlert, Eraser, WandSparkles } from "lucide-react";
import { runBlackLitterman } from "../../api";
import { currency, percent } from "../../lib/format";
import type {
  BlackLittermanAnalysis,
  DashboardData,
} from "../../types";

const CONFIDENCE_OPTIONS = [
  { value: 0.40, label: "Low · 40%" },
  { value: 0.60, label: "Medium · 60%" },
  { value: 0.80, label: "High · 80%" },
  { value: 0.95, label: "Very high · 95%" },
];

interface ViewDraft {
  expectedReturn: string;
  confidence: number;
}

function initialDrafts(symbols: string[]) {
  return Object.fromEntries(
    symbols.map((symbol) => [
      symbol,
      { expectedReturn: "", confidence: 0.60 } satisfies ViewDraft,
    ]),
  );
}

function formatDate(value: string | null) {
  if (!value) return "Unavailable";
  return new Date(`${value}T12:00:00`).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function signedCurrency(value: number) {
  if (Math.abs(value) < 0.5) return "—";
  return `${value > 0 ? "+" : "−"}${currency.format(Math.abs(value))}`;
}

function formatSharpe(value: number | null) {
  return value == null ? "Unavailable" : value.toFixed(2);
}

export function BlackLittermanWorkspace({ data }: { data: DashboardData }) {
  const frontier = data.efficient_frontier;
  const [drafts, setDrafts] = useState<Record<string, ViewDraft>>(
    () => initialDrafts(frontier.symbols),
  );
  const [result, setResult] = useState<BlackLittermanAnalysis | null>(null);
  const [busy, setBusy] = useState(false);
  const [requestError, setRequestError] = useState<string | null>(null);
  const requestId = useRef(0);
  const holdingBySymbol = useMemo(
    () => new Map(data.holdings.map((holding) => [holding.symbol, holding])),
    [data.holdings],
  );
  const resultBySymbol = useMemo(
    () => new Map(result?.allocations.map((row) => [row.symbol, row]) ?? []),
    [result],
  );
  const parsedViews = useMemo(
    () => frontier.symbols.flatMap((symbol) => {
      const draft = drafts[symbol];
      const raw = draft?.expectedReturn.trim() ?? "";
      if (!raw) return [];
      const percentage = Number(raw);
      if (!Number.isFinite(percentage)) return [];
      return [{
        symbol,
        expected_return: percentage / 100,
        confidence: draft.confidence,
      }];
    }),
    [drafts, frontier.symbols],
  );
  const inputIssues = useMemo(() => {
    const issues: string[] = [];
    frontier.symbols.forEach((symbol) => {
      const raw = drafts[symbol]?.expectedReturn.trim() ?? "";
      if (!raw) return;
      const value = Number(raw);
      if (!Number.isFinite(value) || value < -100 || value > 300) {
        issues.push(`${symbol} must be between −100% and +300%.`);
      }
    });
    if (parsedViews.length === 0) {
      issues.push("Enter at least one annual return view.");
    }
    return issues;
  }, [drafts, frontier.symbols, parsedViews.length]);

  function updateReturn(symbol: string, expectedReturn: string) {
    setDrafts((current) => ({
      ...current,
      [symbol]: { ...current[symbol], expectedReturn },
    }));
    setResult(null);
    setRequestError(null);
  }

  function updateConfidence(symbol: string, confidence: number) {
    setDrafts((current) => ({
      ...current,
      [symbol]: { ...current[symbol], confidence },
    }));
    setResult(null);
    setRequestError(null);
  }

  function clearViews() {
    requestId.current += 1;
    setDrafts(initialDrafts(frontier.symbols));
    setResult(null);
    setRequestError(null);
    setBusy(false);
  }

  async function buildAllocation() {
    if (inputIssues.length) return;
    const activeRequest = ++requestId.current;
    setBusy(true);
    setRequestError(null);
    try {
      const next = await runBlackLitterman(data.portfolio.id, { views: parsedViews });
      if (activeRequest === requestId.current) setResult(next);
    } catch (reason) {
      if (activeRequest === requestId.current) {
        setRequestError(
          reason instanceof Error ? reason.message : "Black-Litterman allocation failed",
        );
      }
    } finally {
      if (activeRequest === requestId.current) setBusy(false);
    }
  }

  if (!frontier.available) {
    return (
      <div className="locked-surface">
        <WandSparkles size={28} />
        <span>Historical covariance required</span>
        <h2>Return views need the governed historical risk model.</h2>
        <p>{frontier.detail} Proxy covariance is not used to manufacture a forward-looking allocation.</p>
      </div>
    );
  }

  return (
    <section className="bl-workspace" aria-labelledby="bl-heading">
      <header className="bl-header">
        <div>
          <span>User return assumptions</span>
          <h2 id="bl-heading">Turn your views into a target allocation</h2>
          <p>Enter only the annual returns you believe. Blank assets receive no direct view; confidence controls how strongly each view influences the result.</p>
        </div>
        <div className="frontier-model-status">
          <i aria-hidden="true" />
          <span>Historical covariance</span>
          <strong>{frontier.observations} shared returns</strong>
        </div>
      </header>

      <div className="bl-assumption-strip" aria-label="Black-Litterman scenario assumptions">
        <div><span>Modeled assets</span><strong>{frontier.symbols.length}</strong><small>{data.risk.evidence.exclusions.length} excluded</small></div>
        <div><span>Views entered</span><strong>{parsedViews.length}</strong><small>Blank rows stay unviewed</small></div>
        <div><span>Neutral prior</span><strong>{percent.format(frontier.risk_free_rate)}</strong><small>No implied excess return</small></div>
        <div><span>Position cap</span><strong>{percent.format(frontier.weight_cap ?? 0)}</strong><small>Fully invested · long-only</small></div>
      </div>

      {result?.available && (
        <div className="bl-result-summary" aria-live="polite">
          <div><span>Posterior return</span><strong>{percent.format(result.posterior_expected_return ?? 0)}</strong><small>User-view scenario</small></div>
          <div><span>Modeled volatility</span><strong>{percent.format(result.modeled_volatility ?? 0)}</strong><small>Posterior covariance</small></div>
          <div><span>Posterior Sharpe</span><strong>{formatSharpe(result.sharpe_ratio)}</strong><small>{percent.format(result.risk_free_rate)} risk-free input</small></div>
          <div><span>One-way turnover</span><strong>{percent.format(result.turnover)}</strong><small>Full target, before costs</small></div>
        </div>
      )}

      <section className={`bl-ledger${result?.available ? " has-result" : ""}`} aria-labelledby="bl-ledger-heading">
        <div className="bl-ledger__heading">
          <div>
            <span>Absolute annual views</span>
            <h3 id="bl-ledger-heading">Expected return by asset</h3>
          </div>
          <p>Inputs are percentages. A 12% view means you believe the asset's annual total return will be 12%.</p>
        </div>
        <div className="bl-ledger__labels" aria-hidden="true">
          <span>Asset</span>
          <span>Current</span>
          <span>Your annual return</span>
          <span>Confidence</span>
          <span>Posterior</span>
          <span>Target</span>
          <span>Modeled change</span>
        </div>
        <div className="bl-ledger__rows">
          {frontier.symbols.map((symbol, index) => {
            const holding = holdingBySymbol.get(symbol);
            const draft = drafts[symbol];
            const row = resultBySymbol.get(symbol);
            const hasView = Boolean(draft?.expectedReturn.trim());
            return (
              <div className="bl-row" key={symbol}>
                <div className="bl-row__asset">
                  <strong>{symbol}</strong>
                  <small>{holding?.name ?? "Modeled holding"}</small>
                </div>
                <span className="bl-row__current"><small>Current weight</small>{percent.format(frontier.current_weights[index] ?? 0)}</span>
                <label className="bl-return-input">
                  <span className="sr-only">{symbol} annual expected return percent</span>
                  <small aria-hidden="true">Your annual return</small>
                  <input
                    aria-label={`${symbol} annual expected return percent`}
                    disabled={busy}
                    inputMode="decimal"
                    max="300"
                    min="-100"
                    onChange={(event) => updateReturn(symbol, event.target.value)}
                    placeholder="No view"
                    step="0.1"
                    type="number"
                    value={draft?.expectedReturn ?? ""}
                  />
                  <b aria-hidden="true">%</b>
                </label>
                <label className="bl-confidence-input">
                  <span className="sr-only">{symbol} view confidence</span>
                  <small aria-hidden="true">Confidence</small>
                  <select
                    aria-label={`${symbol} view confidence`}
                    disabled={busy || !hasView}
                    onChange={(event) => updateConfidence(symbol, Number(event.target.value))}
                    value={draft?.confidence ?? 0.60}
                  >
                    {CONFIDENCE_OPTIONS.map((option) => (
                      <option key={option.value} value={option.value}>{option.label}</option>
                    ))}
                  </select>
                </label>
                <span className="bl-row__posterior"><small>Posterior return</small>{row ? percent.format(row.posterior_return) : "After solve"}</span>
                <strong className="bl-row__target"><small>Target weight</small>{row ? percent.format(row.target_weight) : "—"}</strong>
                <span className={`bl-row__change${row && row.change_value < 0 ? " is-negative" : ""}`}>
                  <small>Modeled change</small>
                  {row ? signedCurrency(row.change_value) : "—"}
                </span>
              </div>
            );
          })}
        </div>
      </section>

      <div className="bl-action">
        <div>
          <strong>{parsedViews.length ? `${parsedViews.length} ${parsedViews.length === 1 ? "view" : "views"} ready` : "No views entered"}</strong>
          <span>{inputIssues[0] ?? "Views stay local and are not saved after this request."}</span>
        </div>
        <div className="bl-action__buttons">
          <button className="text-button" disabled={busy || parsedViews.length === 0} onClick={clearViews} type="button"><Eraser size={16} />Clear</button>
          <button className="primary-button" disabled={busy || inputIssues.length > 0} onClick={buildAllocation} type="button">
            <WandSparkles size={17} />
            {busy ? "Building allocation…" : "Build allocation"}
          </button>
        </div>
      </div>

      {(requestError || (result && !result.available)) && (
        <div className="frontier-unavailable" role="status">
          <CircleAlert size={20} />
          <div>
            <span>Allocation unavailable</span>
            <strong>No target weights were returned.</strong>
            <p>{requestError ?? result?.detail} {result?.solver_message}</p>
          </div>
        </div>
      )}

      {result?.available && (
        <div className="bl-evidence">
          <div>
            <span>Model evidence</span>
            <dl>
              <div><dt>Historical window</dt><dd>{formatDate(result.start_date)} – {formatDate(result.end_date)}</dd></div>
              <div><dt>Covariance</dt><dd>Ledoit-Wolf · {result.observations} returns</dd></div>
              <div><dt>Prior</dt><dd>Neutral {percent.format(result.risk_free_rate)} annual return</dd></div>
              <div><dt>View uncertainty</dt><dd>Idzorek confidence · tau {result.tau.toFixed(2)}</dd></div>
              <div><dt>Optimization</dt><dd>Maximum Sharpe · long-only · {percent.format(result.weight_cap ?? 0)} cap</dd></div>
              <div><dt>Excluded holdings</dt><dd>{result.exclusions.length}</dd></div>
            </dl>
          </div>
          <p><CircleAlert size={16} /><span><strong>User-assumption scenario only.</strong> The application did not forecast these returns. The full target omits taxes, tax lots, fees, spreads, liquidity, market impact, and execution. {result.detail}</span></p>
        </div>
      )}
    </section>
  );
}
