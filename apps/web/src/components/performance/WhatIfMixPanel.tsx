import { useEffect, useMemo, useRef, useState } from "react";
import { CircleAlert, FlaskConical, LoaderCircle, RotateCcw, Search } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { optimizeWhatIfMix, runWhatIfMix } from "../../api";
import { BusyOverlay, SkeletonRows } from "../BusyOverlay";
import { chartTheme } from "../../lib/chartTheme";
import { formatTearSheetValue, percent, shortDate } from "../../lib/format";
import { buildAppPath } from "../../lib/navigation";
import { outcomeFromMetrics, roundWeightsToHundred, simulationErrorMessage } from "../../lib/whatIfMix";
import type { DashboardData, TearSheetMetric, WhatIfMixObjective, WhatIfMixOptimizeResult, WhatIfMixResult } from "../../types";

const COMPARED_METRICS = ["cumulative_return", "cagr", "annualized_volatility", "sharpe", "max_drawdown", "information_ratio"];
const DEBOUNCE_MS = 450;
const DEFAULT_EXPOSURE = 1;
const DEFAULT_MARGIN_RATE_PERCENT = "6";
const DEFAULT_CAP_PERCENT = "60";

function weightPercent(weight: number): string {
  return (Math.round(weight * 1000) / 10).toString();
}
const DAY_MS = 86_400_000;

function dateValue(value: string): number {
  return new Date(`${value}T12:00:00`).getTime();
}

function timeTick(value: number, start: number, end: number): string {
  const duration = end - start;
  const options: Intl.DateTimeFormatOptions = duration > 730 * DAY_MS
    ? { year: "numeric" }
    : duration > 150 * DAY_MS
      ? { month: "short", year: "2-digit" }
      : { month: "short", day: "numeric" };
  return new Intl.DateTimeFormat("en-US", options).format(new Date(value));
}

function metricMap(metrics: TearSheetMetric[]): Map<string, TearSheetMetric> {
  return new Map(metrics.map((metric) => [metric.key, metric]));
}

export function WhatIfMixPanel({ data }: { data: DashboardData }) {
  const universe = useMemo(() => {
    const rows = data.holdings
      .filter((holding) => holding.weight > 0)
      .map((holding) => ({ symbol: holding.symbol, current: holding.weight, candidate: false }));
    for (const symbol of data.efficient_frontier.candidate_symbols) {
      if (!rows.some((row) => row.symbol === symbol)) rows.push({ symbol, current: 0, candidate: true });
    }
    return rows;
  }, [data.holdings, data.efficient_frontier.candidate_symbols]);
  const initial = useMemo(() => {
    const rounded = roundWeightsToHundred(universe.map((row) => row.current));
    return Object.fromEntries(universe.map((row, index) => [row.symbol, rounded[index]]));
  }, [universe]);
  const [draft, setDraft] = useState<Record<string, string>>(initial);
  const [exposure, setExposure] = useState(DEFAULT_EXPOSURE);
  const [marginDraft, setMarginDraft] = useState(DEFAULT_MARGIN_RATE_PERCENT);
  const [objective, setObjective] = useState<WhatIfMixObjective>("minimum_ulcer");
  const [capDraft, setCapDraft] = useState(DEFAULT_CAP_PERCENT);
  const [search, setSearch] = useState<WhatIfMixOptimizeResult | null>(null);
  const [searchBusy, setSearchBusy] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [highlighted, setHighlighted] = useState<Set<string>>(new Set());
  const [chartMode, setChartMode] = useState<"cumulative" | "drawdown">("cumulative");
  const searchController = useRef<AbortController | null>(null);
  const [result, setResult] = useState<WhatIfMixResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);
  const requestId = useRef(0);
  // Results already simulated for this dashboard, by request key, so re-entering a mix or
  // leverage level shows the stored answer without another round trip.
  const remembered = useRef(new Map<string, WhatIfMixResult>());
  const rememberedSearches = useRef(new Map<string, WhatIfMixOptimizeResult>());

  useEffect(() => {
    setDraft(initial);
    setExposure(DEFAULT_EXPOSURE);
    setMarginDraft(DEFAULT_MARGIN_RATE_PERCENT);
    setResult(null);
    setError(null);
    setSearch(null);
    setSearchError(null);
    setHighlighted(new Set());
    remembered.current.clear();
    rememberedSearches.current.clear();
  }, [initial, data.portfolio.id, data.generated_at]);
  useEffect(() => () => {
    controller.current?.abort();
    searchController.current?.abort();
  }, []);

  const parsed = universe.map((row) => ({ ...row, weight: Number.parseFloat(draft[row.symbol] ?? "") || 0 }));
  const total = parsed.reduce((sum, row) => sum + row.weight, 0);
  const totalOk = Math.abs(total - 100) < 0.05;
  const marginPercent = Number.parseFloat(marginDraft);
  const marginOk = Number.isFinite(marginPercent) && marginPercent >= 0 && marginPercent <= 30;
  const marginRate = marginOk ? marginPercent / 100 : 0;
  const borrowedShare = Math.max(exposure - 1, 0);
  const weightsChanged = universe.some((row) => draft[row.symbol] !== initial[row.symbol]);
  const changed = weightsChanged || exposure !== DEFAULT_EXPOSURE;
  const ready = totalOk && marginOk && changed;
  const requestKey = ready
    ? `${parsed.map((row) => `${row.symbol}:${row.weight}`).join("|")}@${exposure}@${borrowedShare > 0 ? marginRate : 0}`
    : "";

  useEffect(() => {
    if (!requestKey) {
      controller.current?.abort();
      requestId.current += 1;
      setBusy(false);
      if (!changed) setResult(null);
      return;
    }
    const known = remembered.current.get(requestKey);
    if (known) {
      controller.current?.abort();
      requestId.current += 1;
      setBusy(false);
      setError(null);
      setResult(known);
      return;
    }
    const timer = window.setTimeout(() => {
      const request = ++requestId.current;
      controller.current?.abort();
      const abort = new AbortController();
      controller.current = abort;
      setBusy(true);
      setError(null);
      runWhatIfMix(
        data.portfolio.id,
        {
          weights: parsed.filter((row) => row.weight > 0).map((row) => ({ symbol: row.symbol, weight: row.weight / 100 })),
          exposure,
          annual_margin_rate: marginRate,
        },
        abort.signal,
      )
        .then((next) => {
          remembered.current.set(requestKey, next);
          if (request === requestId.current) setResult(next);
        })
        .catch((reason) => {
          if (abort.signal.aborted || request !== requestId.current) return;
          setError(simulationErrorMessage(reason));
        })
        .finally(() => {
          if (request === requestId.current) setBusy(false);
        });
    }, DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
    // parsed is derived from draft, which requestKey already encodes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [requestKey, data.portfolio.id]);

  function reset() {
    setDraft(initial);
    setExposure(DEFAULT_EXPOSURE);
    setMarginDraft(DEFAULT_MARGIN_RATE_PERCENT);
    setSearch(null);
    setSearchError(null);
    setHighlighted(new Set());
  }

  function editWeight(symbol: string, value: string) {
    setDraft((prev) => ({ ...prev, [symbol]: value }));
    setHighlighted((prev) => (prev.size ? new Set() : prev));
  }

  const capPercent = Number.parseFloat(capDraft);
  const capOk = Number.isFinite(capPercent) && capPercent >= 5 && capPercent <= 100;

  function applySearch(found: WhatIfMixOptimizeResult) {
    const byWeight = new Map(found.weights.map((item) => [item.symbol, item.weight]));
    setDraft(Object.fromEntries(universe.map((row) => [row.symbol, weightPercent(byWeight.get(row.symbol) ?? 0)])));
    setHighlighted(new Set(byWeight.keys()));
    setSearch(found);
  }

  function runSearch() {
    if (!capOk) return;
    searchController.current?.abort();
    const searchKey = `${objective}@${capPercent}`;
    const known = rememberedSearches.current.get(searchKey);
    if (known) {
      setSearchBusy(false);
      setSearchError(null);
      applySearch(known);
      return;
    }
    const abort = new AbortController();
    searchController.current = abort;
    setSearchBusy(true);
    setSearchError(null);
    optimizeWhatIfMix(data.portfolio.id, { objective, weight_cap: capPercent / 100 }, abort.signal)
      .then((found) => {
        rememberedSearches.current.set(searchKey, found);
        if (abort.signal.aborted) return;
        applySearch(found);
      })
      .catch((reason) => {
        if (abort.signal.aborted) return;
        setSearchError(simulationErrorMessage(reason));
      })
      .finally(() => {
        if (!abort.signal.aborted) setSearchBusy(false);
      });
  }

  function normalize() {
    if (total <= 0) return;
    const rounded = roundWeightsToHundred(parsed.map((row) => row.weight));
    setDraft(Object.fromEntries(parsed.map((row, index) => [row.symbol, rounded[index]])));
  }

  const currentMetrics = metricMap(data.tear_sheet.metrics);
  const benchmarkMetrics = metricMap(data.tear_sheet.benchmark_metrics);
  const whatIfMetrics = result ? metricMap(result.tear_sheet.metrics) : null;
  const benchmarkLabel = data.benchmark.symbol || "Benchmark";
  const currentByDate = new Map(data.tear_sheet.daily_points.map((point) => [point.valuation_date, point]));
  const drawdownMode = chartMode === "drawdown";
  const rows = result
    ? result.tear_sheet.daily_points.map((point) => ({
        date: dateValue(point.valuation_date),
        whatIf: drawdownMode ? point.drawdown : point.cumulative_return,
        current: drawdownMode
          ? currentByDate.get(point.valuation_date)?.drawdown ?? null
          : currentByDate.get(point.valuation_date)?.cumulative_return ?? null,
        benchmark: drawdownMode ? point.benchmark_drawdown : point.benchmark_cumulative_return,
      }))
    : [];
  const storedOutcome = outcomeFromMetrics(data.tear_sheet.metrics);
  const whatIfOutcome = result ? outcomeFromMetrics(result.tear_sheet.metrics) : null;
  const benchmarkOutcome = result?.benchmark_outcome ?? null;
  const ratioFormat = (value: number | null) => (value == null ? "Not available" : value.toFixed(2));
  const rebalancePath = buildAppPath({ portfolioId: data.portfolio.id, page: "transition" });
  const start = rows[0]?.date ?? 0;
  const end = rows.at(-1)?.date ?? start;

  return (
    <section className="what-if-mix" aria-labelledby="what-if-mix-heading">
      <div className="section-heading">
        <div>
          <span>Scenario assumptions</span>
          <h2 id="what-if-mix-heading"><FlaskConical size={18} aria-hidden="true" /> What if the mix were different?</h2>
          <p>Set starting weights for the assets you hold and any candidate assets from the Rebalance page, then choose how much of the mix to hold with borrowed money and at what rate. The portfolio is re-simulated with quarterly rebalancing over the same observed window and compared with the stored mix and {benchmarkLabel}. Nothing is saved.</p>
        </div>
        <div className="what-if-mix__status" aria-live="polite">
          <span>Weights total</span>
          <strong className={totalOk ? "" : "is-off"}>{total.toFixed(1)}%</strong>
          <small>{busy ? "Simulating…" : !changed ? "Matches today's modeled weights" : !totalOk ? "Must equal 100%" : !marginOk ? "Borrow rate must be 0–30%" : result ? "Simulated" : "Ready"}</small>
        </div>
      </div>

      <div className="what-if-mix__body">
        <div className="what-if-mix__column">
        <section className="what-if-mix__search" aria-labelledby="what-if-mix-search-heading">
          <div className="what-if-mix__search-heading">
            <strong id="what-if-mix-search-heading"><Search size={14} aria-hidden="true" /> Find the smoothest mix</strong>
            <em>Search</em>
          </div>
          <p>Simulates mixes of the assets below over this window and keeps the one whose drawdowns were shallowest and shortest. The ulcer index measures how deep and how long drawdowns were.</p>
          <div className="what-if-mix__objective" role="group" aria-label="Search objective">
            <button type="button" aria-pressed={objective === "minimum_ulcer"} onClick={() => setObjective("minimum_ulcer")}>Lowest ulcer index</button>
            <button type="button" aria-pressed={objective === "return_per_ulcer"} onClick={() => setObjective("return_per_ulcer")}>Best return per unit of ulcer</button>
          </div>
          <label className="what-if-mix__cap" htmlFor="what-if-mix-cap">
            <span>Max weight per asset</span>
            <span className="what-if-mix__margin-field">
              <input id="what-if-mix-cap" type="number" inputMode="decimal" min={5} max={100} step={5} value={capDraft} aria-label="Maximum weight per asset percent" aria-invalid={!capOk} onChange={(event) => setCapDraft(event.target.value)} />
              <em>%</em>
            </span>
          </label>
          <button type="button" className="what-if-mix__run" onClick={runSearch} disabled={searchBusy || !capOk} aria-busy={searchBusy}>
            {searchBusy && <LoaderCircle className="busy-spin what-if-mix__run-spin" size={15} aria-hidden="true" />}
            {searchBusy ? `Searching ${universe.length} assets…` : "Run the search"}
          </button>
          {searchBusy && (
            <>
              <div className="busy-bar" role="progressbar" aria-label="Searching for the smoothest mix" />
              <small>Simulating a few thousand mixes over this window. The weights fill in when it finishes.</small>
            </>
          )}
          {searchError && <p className="what-if-mix__error" role="alert"><CircleAlert size={14} aria-hidden="true" />{searchError}</p>}
          {search && (
            <div className="what-if-mix__search-result" role="status" aria-label="Search result">
              <p>
                <strong>Lowest {search.objective === "minimum_ulcer" ? "ulcer index" : "ulcer-adjusted return"} found:</strong>{" "}
                {search.objective === "minimum_ulcer"
                  ? `${formatTearSheetValue(search.found?.ulcer_index ?? null, "percent")} against ${formatTearSheetValue(search.stored?.ulcer_index ?? null, "percent")} for the stored mix`
                  : `${ratioFormat(search.found?.return_per_ulcer ?? null)} against ${ratioFormat(search.stored?.return_per_ulcer ?? null)} for the stored mix`}
                {" "}from {search.starts} starting mixes and {search.evaluations.toLocaleString("en-US")} simulated paths{search.converged ? "" : " (the search did not fully converge)"}.
              </p>
              {search.stability && (
                <p>
                  Re-run on {shortDate(search.stability.start_date)} – {shortDate(search.stability.end_date)} alone, the answer moves by up to {percent.format(search.stability.largest_weight_shift ?? 0)} on one asset{search.stability.ulcer_index != null ? ` (ulcer index ${formatTearSheetValue(search.stability.ulcer_index, "percent")} there)` : ""}.
                </p>
              )}
              {search.left_out.length > 0 && (
                <p>Left out: {search.left_out.map((item) => `${item.symbol} (${item.reason})`).join("; ")}</p>
              )}
              <p><a href={rebalancePath}>Use it on the Rebalance page →</a></p>
            </div>
          )}
          <small>Fitted to this window in hindsight. Change the analysis window to see how much the answer moves. Not a recommendation.</small>
        </section>
        <div className="what-if-mix__weights" role="group" aria-label="What-if starting weights">
          <div className="what-if-mix__labels" aria-hidden="true"><span>Asset</span><span>Today</span><span>Mix %</span><span>Exposure</span></div>
          {universe.map((row) => (
            <label key={row.symbol} className="what-if-mix__row">
              <strong>{row.symbol}{row.candidate && <em>Candidate</em>}</strong>
              <span>{percent.format(row.current)}</span>
              <input
                type="number"
                inputMode="decimal"
                min={0}
                max={100}
                step={0.5}
                aria-label={`${row.symbol} what-if weight percent`}
                value={draft[row.symbol] ?? ""}
                className={highlighted.has(row.symbol) ? "is-found" : ""}
                onChange={(event) => editWeight(row.symbol, event.target.value)}
              />
              <span className="what-if-mix__exposure-cell">{percent.format(((Number.parseFloat(draft[row.symbol] ?? "") || 0) / 100) * exposure)}</span>
            </label>
          ))}
          <div className="what-if-mix__leverage">
            <div className="what-if-mix__leverage-label">
              <label htmlFor="what-if-mix-exposure">Leverage</label>
              <output htmlFor="what-if-mix-exposure">{percent.format(exposure)} exposure</output>
            </div>
            <input
              id="what-if-mix-exposure"
              type="range"
              min={0.25}
              max={3}
              step={0.05}
              value={exposure}
              aria-valuetext={`${percent.format(exposure)} exposure`}
              onChange={(event) => setExposure(Number(event.target.value))}
            />
            <div className="what-if-mix__range-scale" aria-hidden="true"><span>25%</span><span>100%</span><span>200%</span><span>300%</span></div>
            <p>
              {borrowedShare > 0
                ? `${percent.format(borrowedShare)} of starting value is borrowed and reset daily.`
                : exposure < 1
                  ? `${percent.format(1 - exposure)} held as cash that earns nothing.`
                  : "Fully invested with no borrowing."}
            </p>
            <label className="what-if-mix__margin" htmlFor="what-if-mix-margin">
              <span>Annual borrow rate</span>
              <span className="what-if-mix__margin-field">
                <input
                  id="what-if-mix-margin"
                  type="number"
                  inputMode="decimal"
                  min={0}
                  max={30}
                  step={0.25}
                  value={marginDraft}
                  aria-label="Annual borrow rate"
                  aria-invalid={!marginOk}
                  disabled={borrowedShare === 0}
                  onChange={(event) => setMarginDraft(event.target.value)}
                />
                <em>%</em>
              </span>
              <small>{borrowedShare > 0 ? "Illustrative assumption, not a live rate." : "Applies only above 100% exposure."}</small>
            </label>
          </div>
          <div className="what-if-mix__tools">
            <button type="button" onClick={normalize} disabled={total <= 0 || totalOk}>Scale to 100%</button>
            <button type="button" className="what-if-mix__reset" onClick={reset} disabled={!changed && marginDraft === DEFAULT_MARGIN_RATE_PERCENT}>
              <RotateCcw size={13} aria-hidden="true" /> Reset
            </button>
          </div>
          {error && (
            <p className="what-if-mix__error" role="alert"><CircleAlert size={14} aria-hidden="true" />{error}</p>
          )}
        </div>
        </div>

        <div className="what-if-mix__results busy-region" aria-busy={busy}>
          {busy && result && (
            <>
              <div className="busy-bar" role="progressbar" aria-label="Simulating the what-if mix" />
              <BusyOverlay
                title={`Re-simulating ${result.observations.toLocaleString("en-US")} trading days`}
                detail="The previous mix stays visible behind this until the new result lands."
              />
            </>
          )}
          {busy && !result && (
            <div className="what-if-mix__skeleton">
              <SkeletonRows rows={4} label="Simulation results loading" />
              <i className="skeleton what-if-mix__skeleton-chart" aria-hidden="true" />
              <span className="busy-inline"><LoaderCircle className="busy-spin" size={13} aria-hidden="true" />Building the first comparison with the stored mix and {benchmarkLabel}</span>
            </div>
          )}
          {result ? (
            <div className={`busy-region__content${busy ? " is-dimmed" : ""}`}>
              <table className="what-if-mix__table">
                <thead>
                  <tr><th scope="col">Metric</th><th scope="col">Stored mix</th><th scope="col">What-if mix</th><th scope="col">{benchmarkLabel}</th></tr>
                </thead>
                <tbody>
                  {COMPARED_METRICS.map((key) => {
                    const current = currentMetrics.get(key);
                    const whatIf = whatIfMetrics?.get(key);
                    const bench = benchmarkMetrics.get(key);
                    if (!current && !whatIf) return null;
                    const format = (current ?? whatIf)!.format;
                    return (
                      <tr key={key}>
                        <th scope="row">{(current ?? whatIf)!.label}</th>
                        <td>{formatTearSheetValue(current?.value ?? null, format)}</td>
                        <td><strong>{formatTearSheetValue(whatIf?.value ?? null, format)}</strong></td>
                        <td>{formatTearSheetValue(bench?.value ?? null, format)}</td>
                      </tr>
                    );
                  })}
                  <tr className="what-if-mix__ulcer-row">
                    <th scope="row">Ulcer index</th>
                    <td>{formatTearSheetValue(storedOutcome.ulcer_index, "percent")}</td>
                    <td><strong>{formatTearSheetValue(whatIfOutcome?.ulcer_index ?? null, "percent")}</strong></td>
                    <td>{formatTearSheetValue(benchmarkOutcome?.ulcer_index ?? null, "percent")}</td>
                  </tr>
                  <tr>
                    <th scope="row">Return per unit of ulcer</th>
                    <td>{ratioFormat(storedOutcome.return_per_ulcer)}</td>
                    <td><strong>{ratioFormat(whatIfOutcome?.return_per_ulcer ?? null)}</strong></td>
                    <td>{ratioFormat(benchmarkOutcome?.return_per_ulcer ?? null)}</td>
                  </tr>
                  {result.borrowed_share > 0 && (
                    <>
                      <tr>
                        <th scope="row">Borrowed share</th>
                        <td>0%</td>
                        <td><strong>{percent.format(result.borrowed_share)}</strong></td>
                        <td>0%</td>
                      </tr>
                      <tr>
                        <th scope="row">Financing drag</th>
                        <td>0%</td>
                        <td><strong>{result.financing_drag == null ? "Not available" : percent.format(result.financing_drag)}</strong></td>
                        <td>0%</td>
                      </tr>
                    </>
                  )}
                </tbody>
              </table>
              <figure className="what-if-mix__chart" aria-label={drawdownMode ? "What-if drawdown from peak compared with the stored mix and benchmark" : "What-if cumulative return compared with the stored mix and benchmark"}>
                <div className="what-if-mix__chart-mode" role="group" aria-label="Chart view">
                  <button type="button" aria-pressed={!drawdownMode} onClick={() => setChartMode("cumulative")}>Cumulative return</button>
                  <button type="button" aria-pressed={drawdownMode} onClick={() => setChartMode("drawdown")}>Drawdown from peak</button>
                </div>
                {result.borrowed_share > 0 && result.unfinanced_cumulative_return != null && (
                  <p className="what-if-mix__drag-note">Without borrowing cost the levered path would have ended at {percent.format(result.unfinanced_cumulative_return)}; financing took {percent.format(result.financing_drag ?? 0)} off.</p>
                )}
                <ResponsiveContainer width="100%" height={280}>
                  <LineChart data={rows} margin={{ top: 8, right: 18, bottom: 4, left: 2 }}>
                    <CartesianGrid vertical={false} stroke={chartTheme.grid} />
                    <XAxis dataKey="date" type="number" scale="time" domain={["dataMin", "dataMax"]} tickFormatter={(value) => timeTick(Number(value), start, end)} minTickGap={44} axisLine={false} tickLine={false} />
                    <YAxis tickFormatter={(value) => percent.format(Number(value))} axisLine={false} tickLine={false} width={54} />
                    <Tooltip labelFormatter={(value) => new Date(Number(value)).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })} formatter={(value, name) => [percent.format(Number(value)), String(name)]} />
                    <ReferenceLine y={0} stroke={chartTheme.zero} strokeDasharray="4 4" />
                    <Line type="linear" dataKey="benchmark" name={benchmarkLabel} stroke={chartTheme.benchmark} strokeWidth={2} strokeDasharray="7 4" dot={false} />
                    <Line type="linear" dataKey="current" name="Stored mix" stroke={chartTheme.neutral} strokeWidth={2} dot={false} />
                    <Line type="linear" dataKey="whatIf" name="What-if mix" stroke={chartTheme.strategy} strokeWidth={2.6} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
                <figcaption>
                  <span><i style={{ background: chartTheme.strategy }} />What-if mix</span>
                  <span><i style={{ background: chartTheme.neutral }} />Stored mix</span>
                  <span><i style={{ background: chartTheme.benchmark }} />{benchmarkLabel}</span>
                </figcaption>
              </figure>
              <p className="what-if-mix__detail">{result.detail}</p>
            </div>
          ) : busy ? null : (
            <p className="what-if-mix__empty">
              {changed && !totalOk
                ? "Adjust the weights so they total 100% to run the simulation."
                : changed && !marginOk
                  ? "Enter an annual borrow rate between 0% and 30%."
                  : "Change any weight or the leverage to see how that mix would have performed over this window."}
            </p>
          )}
        </div>
      </div>
    </section>
  );
}
