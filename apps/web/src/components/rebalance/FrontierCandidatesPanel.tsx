import { useEffect, useRef, useState, type FormEvent } from "react";
import { CircleAlert, FlaskConical, Plus, X } from "lucide-react";
import { replaceFrontierCandidates } from "../../api";
import type { DashboardData, EfficientFrontierAnalysis } from "../../types";

const MAX_CANDIDATES = 12;
const SYMBOL_PATTERN = /^[A-Z0-9.^_-]{1,24}$/;

function parseSymbols(raw: string): string[] {
  const symbols: string[] = [];
  for (const piece of raw.split(/[\s,;]+/)) {
    const symbol = piece.trim().toUpperCase();
    if (symbol && !symbols.includes(symbol)) symbols.push(symbol);
  }
  return symbols;
}

export function FrontierCandidatesPanel({
  portfolioId,
  frontier,
  heldSymbols,
  marketDataConfigured,
  isDemo,
  onDashboardChange,
}: {
  portfolioId: string;
  frontier: EfficientFrontierAnalysis;
  heldSymbols: string[];
  marketDataConfigured: boolean;
  isDemo: boolean;
  onDashboardChange?: (next: DashboardData) => void;
}) {
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestId = useRef(0);
  const controller = useRef<AbortController | null>(null);

  useEffect(() => () => controller.current?.abort(), []);

  const modeled = frontier.candidate_symbols;
  const excluded = frontier.candidate_exclusions;
  const stored = [...modeled, ...excluded.map((item) => item.symbol)];
  const held = new Set(heldSymbols.map((symbol) => symbol.toUpperCase()));

  async function submit(symbols: string[]) {
    const request = ++requestId.current;
    controller.current?.abort();
    const abort = new AbortController();
    controller.current = abort;
    setBusy(true);
    setError(null);
    try {
      const next = await replaceFrontierCandidates(portfolioId, { symbols }, abort.signal);
      if (request === requestId.current) {
        onDashboardChange?.(next);
        setDraft("");
      }
    } catch (reason) {
      if (abort.signal.aborted) return;
      if (request === requestId.current) {
        setError(reason instanceof Error ? reason.message : "Could not update candidate assets");
      }
    } finally {
      if (request === requestId.current) setBusy(false);
    }
  }

  function handleAdd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const additions = parseSymbols(draft);
    if (!additions.length) {
      setError("Enter at least one ticker symbol.");
      return;
    }
    const invalid = additions.filter((symbol) => !SYMBOL_PATTERN.test(symbol));
    if (invalid.length) {
      setError(`Not a usable ticker symbol: ${invalid.join(", ")}.`);
      return;
    }
    const alreadyHeld = additions.filter((symbol) => held.has(symbol));
    if (alreadyHeld.length) {
      setError(`Already held in this portfolio: ${alreadyHeld.join(", ")}.`);
      return;
    }
    const merged = [...stored];
    for (const symbol of additions) if (!merged.includes(symbol)) merged.push(symbol);
    if (merged.length > MAX_CANDIDATES) {
      setError(`At most ${MAX_CANDIDATES} candidate assets can be considered at once.`);
      return;
    }
    void submit(merged);
  }

  function handleRemove(symbol: string) {
    void submit(stored.filter((item) => item !== symbol));
  }

  const hasCandidates = stored.length > 0;

  return (
    <section className="frontier-candidates" aria-labelledby="frontier-candidates-heading">
      <div className="frontier-candidates__heading">
        <div>
          <span>Scenario assumptions</span>
          <h3 id="frontier-candidates-heading">
            <FlaskConical size={16} aria-hidden="true" />
            Candidate assets
          </h3>
          <p>
            Add tickers you do not hold to see how the {isDemo ? "illustrative" : "historical"} frontier
            changes when they are available to the optimizer. Candidates enter at 0% current weight,
            must share the window's exact price dates, and never change the Risk page.
          </p>
        </div>
        <div className="frontier-candidates__status" aria-live="polite">
          <span>{modeled.length} of {stored.length} modeled</span>
          <strong>
            {busy
              ? "Fetching price history…"
              : hasCandidates
              ? `${modeled.length} ${modeled.length === 1 ? "candidate widens" : "candidates widen"} the frontier`
              : "No candidates yet"}
          </strong>
        </div>
      </div>

      <form className="frontier-candidates__form" onSubmit={handleAdd}>
        <label htmlFor="frontier-candidate-input">
          <span>Add symbols</span>
          <input
            id="frontier-candidate-input"
            type="text"
            autoComplete="off"
            spellCheck={false}
            placeholder="e.g. VTI, GLD, TLT"
            value={draft}
            disabled={busy}
            onChange={(event) => setDraft(event.target.value)}
          />
        </label>
        <button type="submit" disabled={busy || !draft.trim()}>
          <Plus size={14} aria-hidden="true" />
          Add to frontier
        </button>
      </form>

      {!marketDataConfigured && (
        <p className="frontier-candidates__notice" role="status">
          <CircleAlert size={14} aria-hidden="true" />
          A market-data source is not configured, so new candidates cannot fetch price history
          and will remain unavailable.
        </p>
      )}
      {error && (
        <p className="frontier-candidates__error" role="alert">
          <CircleAlert size={14} aria-hidden="true" />
          {error}
        </p>
      )}

      {hasCandidates && (
        <ul className="frontier-candidates__list" aria-label="Candidate assets">
          {modeled.map((symbol) => (
            <li key={symbol} className="is-modeled">
              <strong>{symbol}</strong>
              <span>On the frontier · 0% current weight</span>
              <button
                type="button"
                aria-label={`Remove candidate ${symbol}`}
                disabled={busy}
                onClick={() => handleRemove(symbol)}
              >
                <X size={14} aria-hidden="true" />
              </button>
            </li>
          ))}
          {excluded.map((item) => (
            <li key={item.symbol} className="is-excluded">
              <strong>{item.symbol}</strong>
              <span>Not modeled · {item.reason}</span>
              <button
                type="button"
                aria-label={`Remove candidate ${item.symbol}`}
                disabled={busy}
                onClick={() => handleRemove(item.symbol)}
              >
                <X size={14} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}

      <p className="frontier-candidates__boundary">
        Candidate results are what-if scenarios over the same shared window, not recommendations
        to buy any listed asset. The current-portfolio point keeps its weights; its modeled
        volatility can differ slightly from the Risk page because the covariance is refit over the
        wider universe.
      </p>
    </section>
  );
}
