import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type Dispatch,
  type SetStateAction,
} from "react";
import { CircleAlert, Eraser, Search } from "lucide-react";
import { runBlackLitterman } from "../../api";
import { percent } from "../../lib/format";
import type {
  BlackLittermanAnalysis,
  EfficientFrontierAnalysis,
  HoldingMetric,
} from "../../types";

const UPDATE_DELAY_MS = 450;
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

export interface FrontierViewState {
  analysis: BlackLittermanAnalysis | null;
  viewCount: number;
  busy: boolean;
  error: string | null;
}

function initialDrafts(symbols: string[]) {
  return Object.fromEntries(
    symbols.map((symbol) => [
      symbol,
      { expectedReturn: "", confidence: 0.60 } satisfies ViewDraft,
    ]),
  );
}

export function BlackLittermanViewEditor({
  portfolioId,
  frontier,
  holdings,
  hidden,
  state,
  onStateChange,
}: {
  portfolioId: string;
  frontier: EfficientFrontierAnalysis;
  holdings: HoldingMetric[];
  hidden?: boolean;
  state: FrontierViewState;
  onStateChange: Dispatch<SetStateAction<FrontierViewState>>;
}) {
  const [drafts, setDrafts] = useState<Record<string, ViewDraft>>(
    () => initialDrafts(frontier.symbols),
  );
  const [search, setSearch] = useState("");
  const requestId = useRef(0);
  const activeController = useRef<AbortController | null>(null);
  const settledAnalysis = useRef<BlackLittermanAnalysis | null>(state.analysis);
  const holdingBySymbol = useMemo(
    () => new Map(holdings.map((holding) => [holding.symbol, holding])),
    [holdings],
  );
  const resultBySymbol = useMemo(
    () => new Map(state.analysis?.allocations.map((row) => [row.symbol, row]) ?? []),
    [state.analysis],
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
  const inputIssue = useMemo(() => {
    for (const symbol of frontier.symbols) {
      const raw = drafts[symbol]?.expectedReturn.trim() ?? "";
      if (!raw) continue;
      const value = Number(raw);
      if (!Number.isFinite(value) || value < -100 || value > 300) {
        return `${symbol} must be between −100% and +300%.`;
      }
    }
    return null;
  }, [drafts, frontier.symbols]);
  const visibleSymbols = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return frontier.symbols;
    return frontier.symbols.filter((symbol) => {
      const holding = holdingBySymbol.get(symbol);
      return symbol.toLowerCase().includes(query)
        || holding?.name.toLowerCase().includes(query);
    });
  }, [frontier.symbols, holdingBySymbol, search]);

  useEffect(() => {
    activeController.current?.abort();
    requestId.current += 1;
    setDrafts(initialDrafts(frontier.symbols));
    setSearch("");
    settledAnalysis.current = null;
    onStateChange({
      analysis: null,
      viewCount: 0,
      busy: false,
      error: null,
    });
  }, [frontier.symbols, onStateChange, portfolioId]);

  useEffect(() => {
    activeController.current?.abort();
    const activeRequest = ++requestId.current;
    const viewCount = parsedViews.length;

    if (inputIssue) {
      settledAnalysis.current = null;
      onStateChange({
        analysis: null,
        viewCount,
        busy: false,
        error: inputIssue,
      });
      return;
    }

    if (viewCount === 0) {
      settledAnalysis.current = null;
      onStateChange({
        analysis: null,
        viewCount: 0,
        busy: false,
        error: null,
      });
      return;
    }

    onStateChange({
      analysis: settledAnalysis.current,
      viewCount,
      busy: true,
      error: null,
    });
    const timer = window.setTimeout(async () => {
      const controller = new AbortController();
      activeController.current = controller;
      try {
        const next = await runBlackLitterman(
          portfolioId,
          { views: parsedViews },
          controller.signal,
        );
        if (activeRequest !== requestId.current) return;
        if (!next.available || !next.frontier?.available) {
          settledAnalysis.current = null;
          onStateChange({
            analysis: null,
            viewCount,
            busy: false,
            error: next.detail,
          });
          return;
        }
        settledAnalysis.current = next;
        onStateChange({
          analysis: next,
          viewCount,
          busy: false,
          error: null,
        });
      } catch (reason) {
        if (controller.signal.aborted || activeRequest !== requestId.current) return;
        settledAnalysis.current = null;
        onStateChange({
          analysis: null,
          viewCount,
          busy: false,
          error: reason instanceof Error
            ? reason.message
            : "The view-adjusted frontier could not be updated.",
        });
      }
    }, UPDATE_DELAY_MS);

    return () => {
      window.clearTimeout(timer);
      activeController.current?.abort();
    };
  }, [inputIssue, onStateChange, parsedViews, portfolioId]);

  function updateReturn(symbol: string, expectedReturn: string) {
    setDrafts((current) => ({
      ...current,
      [symbol]: { ...current[symbol], expectedReturn },
    }));
  }

  function updateConfidence(symbol: string, confidence: number) {
    setDrafts((current) => ({
      ...current,
      [symbol]: { ...current[symbol], confidence },
    }));
  }

  function clearViews() {
    activeController.current?.abort();
    requestId.current += 1;
    settledAnalysis.current = null;
    setDrafts(initialDrafts(frontier.symbols));
  }

  const status = state.error
    ?? (state.busy
      ? "Updating the frontier…"
      : state.analysis?.available
        ? `${state.viewCount} ${state.viewCount === 1 ? "view" : "views"} active`
        : "No return views active");

  return (
    <aside
      className="frontier-views"
      aria-labelledby="frontier-views-heading"
      hidden={hidden}
    >
      <div className="frontier-views__heading">
        <div>
          <span>Black–Litterman return views</span>
          <h3 id="frontier-views-heading">What do you expect each asset to return?</h3>
        </div>
        <button
          type="button"
          className="frontier-views__clear"
          disabled={state.viewCount === 0}
          onClick={clearViews}
        >
          <Eraser size={14} aria-hidden="true" />
          Clear
        </button>
      </div>
      <p>
        Enter annual total-return assumptions. Blank assets receive no direct view, though
        covariance can still move their posterior return.
      </p>

      <div
        className={`frontier-views__status${state.error ? " is-error" : ""}`}
        aria-live="polite"
        role={state.error ? "alert" : "status"}
      >
        <i aria-hidden="true" />
        <span>{status}</span>
        <small>
          {state.busy && state.analysis
            ? "Showing the last complete curve while this update runs."
            : "Inputs stay local and are not saved."}
        </small>
      </div>

      <label className="frontier-views__search">
        <span className="sr-only">Search modeled assets</span>
        <Search size={14} aria-hidden="true" />
        <input
          type="search"
          placeholder="Search modeled assets"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </label>

      <div className="frontier-views__labels" aria-hidden="true">
        <span>Asset</span>
        <span>Your return</span>
        <span>Confidence</span>
      </div>
      <div
        className="frontier-views__rows"
        role="region"
        aria-label="Expected return assumptions by modeled asset"
        tabIndex={0}
      >
        {visibleSymbols.map((symbol) => {
          const holding = holdingBySymbol.get(symbol);
          const draft = drafts[symbol];
          const row = resultBySymbol.get(symbol);
          const currentIndex = frontier.symbols.indexOf(symbol);
          const hasView = Boolean(draft?.expectedReturn.trim());
          return (
            <div className="frontier-view-row" key={symbol}>
              <div className="frontier-view-row__asset">
                <strong>{symbol}</strong>
                <small title={holding?.name}>{holding?.name ?? "Modeled holding"}</small>
                <span>{percent.format(frontier.current_weights[currentIndex] ?? 0)} current</span>
              </div>
              <label className="frontier-view-row__return">
                <span className="sr-only">{symbol} annual expected return percent</span>
                <input
                  aria-label={`${symbol} annual expected return percent`}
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
                <small>
                  {row ? `${percent.format(row.posterior_return)} posterior` : "No posterior yet"}
                </small>
              </label>
              <label className="frontier-view-row__confidence">
                <span className="sr-only">{symbol} view confidence</span>
                <select
                  aria-label={`${symbol} view confidence`}
                  disabled={!hasView}
                  onChange={(event) => updateConfidence(symbol, Number(event.target.value))}
                  value={draft?.confidence ?? 0.60}
                >
                  {CONFIDENCE_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>{option.label}</option>
                  ))}
                </select>
                <small>{hasView ? "View strength" : "Enter a return first"}</small>
              </label>
            </div>
          );
        })}
        {visibleSymbols.length === 0 && (
          <div className="frontier-views__empty">
            <CircleAlert size={16} aria-hidden="true" />
            No modeled assets match “{search}”.
          </div>
        )}
      </div>

      <p className="frontier-views__boundary">
        <CircleAlert size={15} aria-hidden="true" />
        These are your assumptions, not application forecasts. Confidence controls influence;
        it is not a probability that the return will occur. Historical security returns are not
        broker-verified account returns.
      </p>
    </aside>
  );
}
