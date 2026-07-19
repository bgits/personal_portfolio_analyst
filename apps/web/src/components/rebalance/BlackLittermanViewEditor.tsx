import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type Dispatch,
  type SetStateAction,
} from "react";
import {
  Bot,
  Check,
  CircleAlert,
  Download,
  Eraser,
  ExternalLink,
  Search,
  Upload,
  X,
} from "lucide-react";
import {
  createReturnViewHandoff,
  fetchReturnViewHandoff,
  importBlackLittermanViews,
  runBlackLitterman,
} from "../../api";
import { percent } from "../../lib/format";
import {
  buildReturnViewsCsv,
  downloadReturnViewsCsv,
} from "../../lib/returnViewsCsv";
import type {
  BlackLittermanAnalysis,
  BlackLittermanView,
  EfficientFrontierAnalysis,
  HoldingMetric,
  ReturnViewHandoffCreateResult,
} from "../../types";

const UPDATE_DELAY_MS = 450;
const HANDOFF_POLL_DELAY_MS = 1_500;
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

interface ActiveHandoff extends Omit<ReturnViewHandoffCreateResult, "status"> {
  status: "pending" | "completed";
  views: BlackLittermanView[];
  warnings: string[];
  detail: string;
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
  isDemo,
  usesSyntheticPrices,
  state,
  onStateChange,
}: {
  portfolioId: string;
  frontier: EfficientFrontierAnalysis;
  holdings: HoldingMetric[];
  hidden?: boolean;
  isDemo: boolean;
  usesSyntheticPrices: boolean;
  state: FrontierViewState;
  onStateChange: Dispatch<SetStateAction<FrontierViewState>>;
}) {
  const [drafts, setDrafts] = useState<Record<string, ViewDraft>>(
    () => initialDrafts(frontier.symbols),
  );
  const [search, setSearch] = useState("");
  const [transferBusy, setTransferBusy] = useState<"import" | "codex" | null>(null);
  const [transferNotice, setTransferNotice] = useState<{
    message: string;
    error: boolean;
  } | null>(null);
  const [handoff, setHandoff] = useState<ActiveHandoff | null>(null);
  const fileInput = useRef<HTMLInputElement | null>(null);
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
    setTransferBusy(null);
    setTransferNotice(null);
    setHandoff(null);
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

  useEffect(() => {
    if (!handoff || handoff.status !== "pending") return;
    let active = true;
    const controller = new AbortController();
    const poll = async () => {
      try {
        const next = await fetchReturnViewHandoff(
          portfolioId,
          handoff.handoff_id,
          controller.signal,
        );
        if (!active || next.status !== "completed") return;
        setHandoff((current) => current?.handoff_id === next.handoff_id
          ? {
            ...current,
            status: "completed",
            row_count: next.row_count,
            view_count: next.view_count,
            views: next.views,
            warnings: next.warnings,
            detail: next.detail,
          }
          : current);
        setTransferNotice(null);
      } catch (reason) {
        if (!active || controller.signal.aborted) return;
        setTransferNotice({
          message: reason instanceof Error
            ? reason.message
            : "Could not check the Codex handoff.",
          error: true,
        });
      }
    };
    const timer = window.setInterval(() => void poll(), HANDOFF_POLL_DELAY_MS);
    return () => {
      active = false;
      controller.abort();
      window.clearInterval(timer);
    };
  }, [handoff, portfolioId]);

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

  function applyViews(views: BlackLittermanView[]) {
    const bySymbol = new Map(views.map((view) => [view.symbol, view]));
    setDrafts(Object.fromEntries(frontier.symbols.map((symbol) => {
      const view = bySymbol.get(symbol);
      return [
        symbol,
        {
          expectedReturn: view
            ? Number((view.expected_return * 100).toFixed(6)).toString()
            : "",
          confidence: view?.confidence ?? 0.60,
        } satisfies ViewDraft,
      ];
    })));
  }

  function exportViews() {
    const content = buildReturnViewsCsv(frontier.symbols.map((symbol, index) => {
      const draft = drafts[symbol];
      const holding = holdingBySymbol.get(symbol);
      return {
        symbol,
        name: holding?.name ?? "Modeled holding",
        currentWeight: frontier.current_weights[index] ?? 0,
        expectedReturnPct: draft?.expectedReturn ?? "",
        confidencePct: draft?.expectedReturn.trim()
          ? Number((draft.confidence * 100).toFixed(6)).toString()
          : "",
      };
    }));
    downloadReturnViewsCsv(content);
    setTransferNotice({
      message: `Exported ${frontier.symbols.length} modeled assets to return-views.csv.`,
      error: false,
    });
  }

  async function importViews(file: File) {
    setTransferBusy("import");
    setTransferNotice(null);
    try {
      const result = await importBlackLittermanViews(portfolioId, file);
      applyViews(result.views);
      const warning = result.warnings[0] ? ` ${result.warnings[0]}.` : "";
      setTransferNotice({
        message: (
          `Imported ${result.view_count} direct `
          + `${result.view_count === 1 ? "view" : "views"} from ${result.row_count} rows.`
          + warning
        ),
        error: false,
      });
    } catch (reason) {
      setTransferNotice({
        message: reason instanceof Error
          ? reason.message
          : "The return-view CSV could not be imported.",
        error: true,
      });
    } finally {
      setTransferBusy(null);
      if (fileInput.current) fileInput.current.value = "";
    }
  }

  async function startCodexHandoff() {
    if (inputIssue) {
      setTransferNotice({ message: inputIssue, error: true });
      return;
    }
    setTransferBusy("codex");
    setTransferNotice(null);
    try {
      const next = await createReturnViewHandoff(portfolioId, {
        views: parsedViews,
        browser_origin: window.location.origin,
      });
      setHandoff({
        ...next,
        status: "pending",
        views: [],
        warnings: [],
        detail: "Waiting for Codex to submit a completed return-view CSV.",
      });
      setTransferNotice({
        message: "Codex opened with an editable prompt and a temporary return-view CSV.",
        error: false,
      });
      window.open(next.codex_url, "_blank", "noopener,noreferrer");
    } catch (reason) {
      setTransferNotice({
        message: reason instanceof Error
          ? reason.message
          : "The Codex handoff could not be created.",
        error: true,
      });
    } finally {
      setTransferBusy(null);
    }
  }

  function applyCodexDraft() {
    if (!handoff || handoff.status !== "completed") return;
    applyViews(handoff.views);
    const warning = handoff.warnings[0] ? ` ${handoff.warnings[0]}.` : "";
    setTransferNotice({
      message: (
        `Applied ${handoff.view_count} Codex-prepared `
        + `${handoff.view_count === 1 ? "view" : "views"} for local review.`
        + warning
      ),
      error: false,
    });
    setHandoff(null);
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

      <div className="frontier-views__tools" aria-label="Return-view file and Codex tools">
        <button type="button" onClick={exportViews}>
          <Download size={14} aria-hidden="true" />
          Export CSV
        </button>
        <button
          type="button"
          disabled={transferBusy !== null}
          onClick={() => fileInput.current?.click()}
        >
          <Upload size={14} aria-hidden="true" />
          {transferBusy === "import" ? "Importing…" : "Import CSV"}
        </button>
        <input
          ref={fileInput}
          className="sr-only"
          type="file"
          accept=".csv,text/csv"
          aria-label="Choose return-view CSV"
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) void importViews(file);
          }}
        />
        <button
          type="button"
          className="is-codex"
          disabled={transferBusy !== null || Boolean(inputIssue)}
          onClick={() => void startCodexHandoff()}
        >
          <Bot size={15} aria-hidden="true" />
          {transferBusy === "codex" ? "Preparing…" : "Work in Codex"}
        </button>
      </div>

      {handoff && (
        <div
          className={`frontier-views__handoff is-${handoff.status}`}
          role="status"
          aria-live="polite"
        >
          {handoff.status === "completed"
            ? <Check size={17} aria-hidden="true" />
            : <Bot size={17} aria-hidden="true" />}
          <div>
            <strong>
              {handoff.status === "completed"
                ? `Codex draft ready · ${handoff.view_count} direct ${
                  handoff.view_count === 1 ? "view" : "views"
                }`
                : "Waiting for Codex"}
            </strong>
            <small>
              {handoff.status === "completed"
                ? "Review the prepared assumptions, then apply them to update the frontier."
                : "The original browser is checking for the completed CSV. Files expire in two hours."}
            </small>
          </div>
          <div className="frontier-views__handoff-actions">
            {handoff.status === "completed" ? (
              <button type="button" onClick={applyCodexDraft}>
                <Check size={13} aria-hidden="true" />
                Apply draft
              </button>
            ) : (
              <a href={handoff.codex_url} target="_blank" rel="noreferrer">
                <ExternalLink size={13} aria-hidden="true" />
                Open Codex
              </a>
            )}
            <button type="button" onClick={() => setHandoff(null)}>
              <X size={13} aria-hidden="true" />
              Dismiss
            </button>
          </div>
        </div>
      )}

      {transferNotice && (
        <p
          className={`frontier-views__transfer${transferNotice.error ? " is-error" : ""}`}
          role={transferNotice.error ? "alert" : "status"}
        >
          {transferNotice.message}
        </p>
      )}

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
            : handoff
              ? "The temporary Codex file expires in two hours; model inputs are not saved."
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
                  {!CONFIDENCE_OPTIONS.some(
                    (option) => option.value === (draft?.confidence ?? 0.60),
                  ) && (
                    <option value={draft?.confidence}>
                      Custom · {Math.round((draft?.confidence ?? 0.60) * 10000) / 100}%
                    </option>
                  )}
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
        it is not a probability that the return will occur. {usesSyntheticPrices
          ? "The synthetic baseline is illustrative, not observed market or account history."
          : isDemo
          ? "The historical baseline is a hypothetical simulation, not an investor account record."
          : "Historical security returns are not broker-verified account returns."}
      </p>
    </aside>
  );
}
