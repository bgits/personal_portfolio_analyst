import { useEffect, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent } from "react";
import { ArrowRight, ChevronDown, CircleAlert, LoaderCircle } from "lucide-react";
import { BusyOverlay, SkeletonRows } from "../BusyOverlay";
import { optimizeWhatIfMix } from "../../api";
import { buildAppPath } from "../../lib/navigation";
import { formatTearSheetValue } from "../../lib/format";
import { interpolateFrontierReturn, simulationErrorMessage } from "../../lib/whatIfMix";
import {
  CartesianGrid,
  Cell,
  ComposedChart,
  LabelList,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  XAxis,
  YAxis,
} from "recharts";
import type { ScatterPointItem } from "recharts";
import { currency, percent } from "../../lib/format";
import { chartTheme } from "../../lib/chartTheme";
import type {
  HoldingMetric,
  EfficientFrontierAnalysis,
  EfficientFrontierPoint,
  EfficientFrontierPortfolio,
  RiskSummary,
  WeightTarget,
  WhatIfMixObjective,
  WhatIfMixOptimizeResult,
  WhatIfMixOutcome,
} from "../../types";
import {
  BlackLittermanViewEditor,
  type FrontierViewState,
} from "./BlackLittermanViewEditor";

type FrontierMethod = EfficientFrontierPortfolio["method"];
type FrontierSelection =
  | { kind: "preset"; method: FrontierMethod }
  | { kind: "frontier"; index: number }
  | { kind: "feasible"; index: number }
  | { kind: "smoothest" };

interface SelectedTarget {
  id: string;
  kind: "preset" | "frontier" | "feasible" | "smoothest";
  method: FrontierMethod | null;
  label: string;
  eyebrow: string;
  detail: string;
  modeled_volatility: number;
  annual_return: number;
  sharpe_ratio: number | null;
  turnover: number;
  target_weights: WeightTarget[];
}

const scenarioCopy: Record<FrontierMethod, { eyebrow: string; detail: string }> = {
  current: {
    eyebrow: "Where you stand",
    detail: "Your current weights inside the historically modeled universe.",
  },
  minimum_variance: {
    eyebrow: "Lowest modeled risk",
    detail: "The fully invested mix with the lowest modeled annual volatility.",
  },
  maximum_sharpe: {
    eyebrow: "Best fitted tradeoff",
    detail: "The highest ex-post Sharpe fit under the same long-only position cap.",
  },
  risk_parity: {
    eyebrow: "Balance risk",
    detail: "An equal-risk-contribution mix under the same long-only position cap.",
  },
};

function useReducedMotion() {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduced(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  return reduced;
}

function formatDate(value: string | null) {
  if (!value) return "Unavailable";
  return new Date(`${value}T12:00:00`).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function formatSharpe(value: number | null) {
  return value == null ? "Unavailable" : value.toFixed(2);
}

function signedPercent(value: number) {
  if (Math.abs(value) < 0.00005) return "No change";
  return `${value > 0 ? "+" : "−"}${percent.format(Math.abs(value))}`;
}

function nearestPointIndex(
  points: EfficientFrontierPoint[],
  portfolio: { modeled_volatility: number; annual_return: number },
) {
  const volatilitySpan = Math.max(
    Math.max(...points.map((point) => point.volatility))
      - Math.min(...points.map((point) => point.volatility)),
    1e-6,
  );
  const returnSpan = Math.max(
    Math.max(...points.map((point) => point.annual_return))
      - Math.min(...points.map((point) => point.annual_return)),
    1e-6,
  );
  let nearest = 0;
  let nearestDistance = Number.POSITIVE_INFINITY;
  points.forEach((point, index) => {
    const distance = Math.hypot(
      (point.volatility - portfolio.modeled_volatility) / volatilitySpan,
      (point.annual_return - portfolio.annual_return) / returnSpan,
    );
    if (distance < nearestDistance) {
      nearest = index;
      nearestDistance = distance;
    }
  });
  return nearest;
}

function pointTarget(
  frontier: EfficientFrontierAnalysis,
  point: EfficientFrontierPoint,
  index: number,
  isDemo: boolean,
): SelectedTarget {
  const isFrontier = point.kind === "frontier";
  const isAdjusted = frontier.model === "black_litterman_v1";
  const targetWeights = frontier.symbols.map((symbol, weightIndex) => {
    const currentWeight = frontier.current_weights[weightIndex] ?? 0;
    const targetWeight = point.weights[weightIndex] ?? 0;
    const changeWeight = targetWeight - currentWeight;
    return {
      symbol,
      current_weight: currentWeight,
      target_weight: targetWeight,
      change_weight: changeWeight,
      change_value: changeWeight * frontier.modeled_value,
    };
  });
  return {
    id: point.id,
    kind: point.kind,
    method: null,
    label: isFrontier ? `Efficient portfolio ${index + 1}` : `Feasible portfolio ${index + 1}`,
    eyebrow: isFrontier ? "Selected on the frontier" : "Selected from the feasible set",
    detail: isFrontier
      ? `The minimum-volatility mix for this sampled ${isAdjusted ? "posterior expected" : isDemo ? "illustrative" : "historical"} return level.`
      : `A deterministic capped mix below the ${isAdjusted ? "view-adjusted" : isDemo ? "illustrative" : "historical"} efficient boundary; compare its tradeoff with the frontier.`,
    modeled_volatility: point.volatility,
    annual_return: point.annual_return,
    sharpe_ratio: point.sharpe_ratio,
    turnover: point.turnover,
    target_weights: targetWeights,
  };
}

function presetTarget(
  portfolio: EfficientFrontierPortfolio,
  adjusted = false,
  isDemo = false,
  usesSyntheticPrices = false,
): SelectedTarget {
  const copy = scenarioCopy[portfolio.method];
  return {
    id: `preset-${portfolio.method}`,
    kind: "preset",
    method: portfolio.method,
    label: portfolio.label,
    eyebrow: adjusted && portfolio.method === "maximum_sharpe"
      ? "Your return-view tradeoff"
      : copy.eyebrow,
    detail: adjusted && portfolio.method === "maximum_sharpe"
      ? `The highest posterior Sharpe tradeoff after blending your annual return views through the ${isDemo ? "illustrative" : "historical"} risk model.`
      : isDemo && portfolio.method === "current"
      ? usesSyntheticPrices
        ? "Your current weights inside the synthetic demo's modeled universe."
        : "Your current weights inside the historical simulation's modeled universe."
      : copy.detail,
    modeled_volatility: portfolio.modeled_volatility,
    annual_return: portfolio.annual_return,
    sharpe_ratio: portfolio.sharpe_ratio,
    turnover: portfolio.turnover,
    target_weights: portfolio.target_weights,
  };
}

function smoothestTarget(
  frontier: EfficientFrontierAnalysis,
  result: WhatIfMixOptimizeResult,
): SelectedTarget | null {
  const point = result.frontier;
  if (!point) return null;
  const weightBySymbol = new Map(point.symbols.map((symbol, index) => [symbol, point.weights[index] ?? 0]));
  const targetWeights = frontier.symbols.map((symbol, index) => {
    const currentWeight = frontier.current_weights[index] ?? 0;
    const targetWeight = weightBySymbol.get(symbol) ?? 0;
    const changeWeight = targetWeight - currentWeight;
    return {
      symbol,
      current_weight: currentWeight,
      target_weight: targetWeight,
      change_weight: changeWeight,
      change_value: changeWeight * frontier.modeled_value,
    };
  });
  return {
    id: "preset-smoothest",
    kind: "smoothest",
    method: null,
    label: "Smoothest ride",
    eyebrow: "Shallowest drawdowns found",
    detail: result.objective === "minimum_ulcer"
      ? "The mix with the lowest ulcer index found over the simulation window, chosen for drawdown behavior rather than variance, so it sits off the frontier."
      : "The mix with the best return per unit of ulcer index found over the simulation window, chosen for drawdown behavior rather than variance, so it sits off the frontier.",
    modeled_volatility: point.modeled_volatility,
    annual_return: point.annual_return,
    sharpe_ratio: point.sharpe_ratio,
    turnover: point.turnover,
    target_weights: targetWeights,
  };
}

function resolveSelection(
  frontier: EfficientFrontierAnalysis,
  selection: FrontierSelection,
  isDemo: boolean,
  usesSyntheticPrices: boolean,
  smoothest: WhatIfMixOptimizeResult | null,
): SelectedTarget {
  if (selection.kind === "smoothest" && smoothest) {
    const target = smoothestTarget(frontier, smoothest);
    if (target) return target;
  }
  if (selection.kind === "frontier") {
    const index = Math.max(0, Math.min(frontier.points.length - 1, selection.index));
    return pointTarget(frontier, frontier.points[index], index, isDemo);
  }
  if (selection.kind === "feasible") {
    const index = Math.max(
      0,
      Math.min(frontier.feasible_portfolios.length - 1, selection.index),
    );
    return pointTarget(frontier, frontier.feasible_portfolios[index], index, isDemo);
  }
  const method = selection.kind === "preset" ? selection.method : "current";
  const portfolio = frontier.portfolios.find((item) => item.method === method)
    ?? frontier.portfolios[0];
  return presetTarget(
    portfolio,
    frontier.model === "black_litterman_v1",
    isDemo,
    usesSyntheticPrices,
  );
}

interface ChartTooltipPoint {
  label?: string;
  kind?: EfficientFrontierPoint["kind"];
  annual_return: number;
  volatility: number;
  sharpe_ratio: number | null;
}

interface HoveredChartPoint {
  point: ChartTooltipPoint;
  x: number;
  y: number;
}

function FrontierTooltip({
  point,
  adjusted,
  isDemo,
}: {
  point: ChartTooltipPoint;
  adjusted: boolean;
  isDemo: boolean;
}) {
  return (
    <>
      <strong>{point.label ?? "Modeled portfolio"}</strong>
      <span>{adjusted ? "Posterior expected return" : isDemo ? "Illustrative return" : "Historical return"} {percent.format(point.annual_return)}</span>
      <span>Modeled volatility {percent.format(point.volatility)}</span>
      <span>{adjusted ? "Posterior Sharpe" : "Ex-post Sharpe"} {formatSharpe(point.sharpe_ratio)}</span>
      {point.kind && <small>Click to compare its target weights</small>}
    </>
  );
}

function cloudColor(value: number | null, minimum: number, maximum: number) {
  if (value == null || maximum <= minimum) return "#aab8b1";
  const ratio = Math.max(0, Math.min(1, (value - minimum) / (maximum - minimum)));
  const start = [170, 184, 177];
  const end = [43, 126, 91];
  return `rgb(${start.map((channel, index) => Math.round(
    channel + (end[index] - channel) * ratio,
  )).join(", ")})`;
}

function EfficientFrontierChart({
  frontier,
  historicalFrontier,
  selected,
  curveIndex,
  isDemo,
  onSelectFrontier,
  onSelectFeasible,
  smoothest = null,
  busyLabel = null,
}: {
  frontier: EfficientFrontierAnalysis;
  historicalFrontier: EfficientFrontierAnalysis | null;
  selected: SelectedTarget;
  curveIndex: number;
  isDemo: boolean;
  onSelectFrontier: (index: number) => void;
  onSelectFeasible: (index: number) => void;
  smoothest?: { volatility: number; annual_return: number; sharpe_ratio: number | null; frontierReturn: number | null } | null;
  /** When set, the map is dimmed under a progress bar while this work runs. */
  busyLabel?: string | null;
}) {
  const reducedMotion = useReducedMotion();
  const adjusted = historicalFrontier !== null;
  const [showHistoricalFrontier, setShowHistoricalFrontier] = useState(false);
  const [hoveredPoint, setHoveredPoint] = useState<HoveredChartPoint | null>(null);
  const current = frontier.portfolios.find((portfolio) => portfolio.method === "current")!;
  const minimum = frontier.portfolios.find(
    (portfolio) => portfolio.method === "minimum_variance",
  )!;
  const maximumSharpe = frontier.portfolios.find(
    (portfolio) => portfolio.method === "maximum_sharpe",
  )!;
  const riskParity = frontier.portfolios.find(
    (portfolio) => portfolio.method === "risk_parity",
  )!;
  const curvePoint = frontier.points[curveIndex];
  const cloudSharpes = frontier.feasible_portfolios
    .map((point) => point.sharpe_ratio)
    .filter((value): value is number => value != null);
  const minimumCloudSharpe = Math.min(...cloudSharpes);
  const maximumCloudSharpe = Math.max(...cloudSharpes);
  const frontierData = useMemo(
    () => frontier.points.map((point, pointIndex) => ({
      ...point,
      pointIndex,
      label: `Efficient portfolio ${pointIndex + 1}`,
    })),
    [frontier.points],
  );
  const historicalData = useMemo(
    () => historicalFrontier?.points.map((point, pointIndex) => ({
      ...point,
      pointIndex,
      label: `${isDemo ? "Illustrative baseline" : "Historical"} efficient portfolio ${pointIndex + 1}`,
    })) ?? [],
    [historicalFrontier, isDemo],
  );

  useEffect(() => {
    if (!adjusted) setShowHistoricalFrontier(false);
  }, [adjusted]);

  const cloudData = useMemo(
    () => frontier.feasible_portfolios.map((point, pointIndex) => ({
      ...point,
      pointIndex,
      label: `Feasible portfolio ${pointIndex + 1}`,
    })),
    [frontier.feasible_portfolios],
  );
  const allPoints = [
    ...frontier.points,
    ...frontier.feasible_portfolios,
    ...frontier.portfolios.map((portfolio) => ({
      volatility: portfolio.modeled_volatility,
      annual_return: portfolio.annual_return,
    })),
    ...(showHistoricalFrontier ? historicalData : []),
    ...(smoothest ? [{ volatility: smoothest.volatility, annual_return: smoothest.annual_return }] : []),
  ];
  const smoothestPointData = smoothest
    ? [{ volatility: smoothest.volatility, annual_return: smoothest.annual_return, sharpe_ratio: smoothest.sharpe_ratio, label: "Smoothest ride" }]
    : [];
  const minVolatility = Math.min(...allPoints.map((point) => point.volatility));
  const maxVolatility = Math.max(...allPoints.map((point) => point.volatility));
  const minReturn = Math.min(...allPoints.map((point) => point.annual_return));
  const maxReturn = Math.max(...allPoints.map((point) => point.annual_return));
  const volatilityPadding = Math.max((maxVolatility - minVolatility) * 0.11, 0.002);
  const returnPadding = Math.max((maxReturn - minReturn) * 0.13, 0.01);
  const scenarioPoint = (portfolio: EfficientFrontierPortfolio, label = portfolio.label) => [{
    volatility: portfolio.modeled_volatility,
    annual_return: portfolio.annual_return,
    sharpe_ratio: portfolio.sharpe_ratio,
    label,
  }];
  const selectedPoint = [{
    volatility: selected.modeled_volatility,
    annual_return: selected.annual_return,
    sharpe_ratio: selected.sharpe_ratio,
    label: "Selected target",
  }];

  function showPointTooltip(point: ScatterPointItem) {
    if (!point.payload || point.cx == null || point.cy == null) return;
    setHoveredPoint({
      point: point.payload as ChartTooltipPoint,
      x: point.cx,
      y: point.cy,
    });
  }

  function hidePointTooltip() {
    setHoveredPoint(null);
  }

  function handleScrubberKey(event: KeyboardEvent<HTMLInputElement>) {
    const keyMovement: Record<string, number> = {
      ArrowLeft: -1,
      ArrowDown: -1,
      ArrowRight: 1,
      ArrowUp: 1,
    };
    if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      onSelectFrontier(event.key === "Home" ? 0 : frontier.points.length - 1);
      return;
    }
    const movement = keyMovement[event.key];
    if (movement == null) return;
    event.preventDefault();
    onSelectFrontier(Math.max(0, Math.min(frontier.points.length - 1, curveIndex + movement)));
  }

  return (
    <figure className="frontier-chart" aria-busy={busyLabel !== null}>
      {busyLabel && <div className="busy-bar frontier-chart__busy" role="progressbar" aria-label={busyLabel} />}
      <div
        className={`frontier-chart__canvas busy-region__content${busyLabel ? " is-dimmed" : ""}`}
        role="img"
        aria-label={`${adjusted ? "View-adjusted efficient frontier" : isDemo ? "Illustrative efficient frontier" : "Historical efficient frontier"}${adjusted && showHistoricalFrontier ? ` with a dashed ${isDemo ? "illustrative baseline" : "historical reference"}` : ""} with feasible portfolios, the current portfolio, minimum variance, maximum Sharpe, and risk parity targets by annualized modeled volatility and ${adjusted ? "posterior expected" : isDemo ? "illustrative arithmetic" : "historical arithmetic"} return`}
        onMouseLeave={hidePointTooltip}
      >
        <ResponsiveContainer width="100%" height={470}>
          <ComposedChart
            data={frontierData}
            margin={{ top: 36, right: 24, bottom: 22, left: 8 }}
          >
            <CartesianGrid stroke={chartTheme.grid} strokeDasharray="2 7" />
            <XAxis
              type="number"
              dataKey="volatility"
              domain={[minVolatility - volatilityPadding, maxVolatility + volatilityPadding]}
              tickFormatter={(value) => percent.format(Number(value))}
              tickLine={false}
              axisLine={false}
              label={{ value: "Modeled annual volatility", position: "insideBottom", offset: -14 }}
            />
            <YAxis
              type="number"
              dataKey="annual_return"
              domain={[minReturn - returnPadding, maxReturn + returnPadding]}
              tickFormatter={(value) => percent.format(Number(value))}
              tickLine={false}
              axisLine={false}
              width={58}
              label={{
                value: adjusted ? "Posterior expected return" : isDemo ? "Illustrative return" : "Historical return",
                angle: -90,
                position: "insideLeft",
              }}
            />
            {selected.method !== "current" && (
              <ReferenceLine
                segment={[
                  { x: current.modeled_volatility, y: current.annual_return },
                  { x: selected.modeled_volatility, y: selected.annual_return },
                ]}
                stroke={chartTheme.benchmark}
                strokeDasharray="4 7"
                strokeWidth={1.5}
              />
            )}
            <Scatter
              name="Feasible portfolios"
              data={cloudData}
              shape="circle"
              isAnimationActive={!reducedMotion}
              animationDuration={420}
              onClick={(point) => onSelectFeasible(Number(point.payload.pointIndex))}
              onMouseEnter={showPointTooltip}
              onMouseLeave={hidePointTooltip}
              className="frontier-cloud"
            >
              {cloudData.map((point) => (
                <Cell
                  key={point.id}
                  fill={cloudColor(point.sharpe_ratio, minimumCloudSharpe, maximumCloudSharpe)}
                  fillOpacity={0.72}
                  stroke="transparent"
                />
              ))}
            </Scatter>
            {adjusted && showHistoricalFrontier && (
              <Line
                name={isDemo ? "Illustrative baseline" : "Historical frontier"}
                data={historicalData}
                type="monotone"
                dataKey="annual_return"
                stroke={chartTheme.benchmark}
                strokeDasharray="6 8"
                strokeWidth={2}
                dot={false}
                activeDot={false}
                isAnimationActive={false}
              />
            )}
            <Line
              name={adjusted ? "View-adjusted frontier" : isDemo ? "Illustrative frontier" : "Historical frontier"}
              type="monotone"
              dataKey="annual_return"
              stroke={chartTheme.strategy}
              strokeWidth={4}
              dot={false}
              activeDot={false}
              isAnimationActive={!reducedMotion}
              animationDuration={520}
            />
            <Scatter
              name="Selectable frontier portfolios"
              data={frontierData}
              fill="transparent"
              stroke="transparent"
              shape="circle"
              onClick={(point) => onSelectFrontier(Number(point.payload.pointIndex))}
              onMouseEnter={showPointTooltip}
              onMouseLeave={hidePointTooltip}
              className="frontier-curve-targets"
              isAnimationActive={false}
            />
            <Scatter
              name="Current portfolio"
              data={scenarioPoint(current, "Your portfolio")}
              fill="#0b0f0c"
              stroke="#ffffff"
              strokeWidth={2}
              shape="diamond"
              isAnimationActive={!reducedMotion}
              onMouseEnter={showPointTooltip}
              onMouseLeave={hidePointTooltip}
            >
              <LabelList dataKey="label" position="top" className="frontier-current-label" />
            </Scatter>
            <Scatter
              name="Minimum variance"
              data={scenarioPoint(minimum)}
              fill="#ffffff"
              stroke={chartTheme.strategy}
              strokeWidth={3}
              shape="circle"
              isAnimationActive={!reducedMotion}
              onMouseEnter={showPointTooltip}
              onMouseLeave={hidePointTooltip}
            />
            <Scatter
              name="Maximum Sharpe"
              data={scenarioPoint(maximumSharpe)}
              fill={chartTheme.strategy}
              stroke="#ffffff"
              strokeWidth={1.5}
              shape="star"
              isAnimationActive={!reducedMotion}
              onMouseEnter={showPointTooltip}
              onMouseLeave={hidePointTooltip}
            />
            <Scatter
              name="Risk parity"
              data={scenarioPoint(riskParity)}
              fill="#61736a"
              stroke="#ffffff"
              strokeWidth={1.5}
              shape="triangle"
              isAnimationActive={!reducedMotion}
              onMouseEnter={showPointTooltip}
              onMouseLeave={hidePointTooltip}
            />
            {smoothest && smoothest.frontierReturn != null && (
              <ReferenceLine
                segment={[
                  { x: smoothest.volatility, y: smoothest.annual_return },
                  { x: smoothest.volatility, y: smoothest.frontierReturn },
                ]}
                stroke={chartTheme.strategy}
                strokeDasharray="3 4"
                strokeWidth={1.5}
              />
            )}
            {smoothest && (
              <Scatter
                name="Smoothest ride"
                data={smoothestPointData}
                fill={chartTheme.strategy}
                stroke={chartTheme.strategy}
                strokeWidth={2}
                strokeDasharray="3 3"
                shape="circle"
                isAnimationActive={!reducedMotion}
                onMouseEnter={showPointTooltip}
                onMouseLeave={hidePointTooltip}
              />
            )}
            {selected.method !== "current" && (
              <Scatter
                name="Selected target"
                data={selectedPoint}
                fill="#ffffff"
                fillOpacity={0.2}
                stroke="#0b0f0c"
                strokeWidth={2.5}
                shape="circle"
                isAnimationActive={!reducedMotion}
                onMouseEnter={showPointTooltip}
                onMouseLeave={hidePointTooltip}
              />
            )}
          </ComposedChart>
        </ResponsiveContainer>
        {hoveredPoint && (
          <div
            className="frontier-tooltip frontier-tooltip--point"
            data-testid="frontier-point-tooltip"
            style={{
              "--frontier-tooltip-x": `${hoveredPoint.x}px`,
              "--frontier-tooltip-y": `${hoveredPoint.y}px`,
            } as CSSProperties}
          >
            <FrontierTooltip point={hoveredPoint.point} adjusted={adjusted} isDemo={isDemo} />
          </div>
        )}
      </div>
      <figcaption>
        <div className="frontier-legend" aria-label="Chart key">
          <span><i className="frontier-key frontier-key--line" />{adjusted ? "View-adjusted frontier" : isDemo ? "Illustrative frontier" : "Historical frontier"}</span>
          {adjusted && (
            <label className="frontier-history-toggle">
              <input
                type="checkbox"
                checked={showHistoricalFrontier}
                onChange={(event) => setShowHistoricalFrontier(event.target.checked)}
              />
              <i className="frontier-key frontier-key--historical" aria-hidden="true" />
              Show {isDemo ? "illustrative baseline" : "historical frontier"}
            </label>
          )}
          <span><i className="frontier-key frontier-key--cloud" />Feasible mixes · shade = Sharpe</span>
          <span><i className="frontier-key frontier-key--current" />Your portfolio</span>
          <span><i className="frontier-key frontier-key--target" />Selected target</span>
        </div>
        <p className="frontier-chart-instruction">
          Select any dot to apply its modeled weights below, or move along the efficient curve.
        </p>
        <label className="frontier-scrubber" htmlFor="frontier-point-scrubber">
          <span>Select along the frontier</span>
          <input
            id="frontier-point-scrubber"
            type="range"
            min={0}
            max={frontier.points.length - 1}
            value={curveIndex}
            onChange={(event) => onSelectFrontier(Number(event.target.value))}
            onKeyDown={handleScrubberKey}
            aria-label="Select a portfolio along the efficient frontier"
            aria-valuetext={`Efficient portfolio ${curveIndex + 1} of ${frontier.points.length}: ${percent.format(curvePoint.annual_return)} ${adjusted ? "posterior expected" : isDemo ? "illustrative" : "historical"} return, ${percent.format(curvePoint.volatility)} modeled volatility, Sharpe ${formatSharpe(curvePoint.sharpe_ratio)}`}
          />
          <output htmlFor="frontier-point-scrubber">
            <b>{percent.format(curvePoint.annual_return)}</b> return
            <span>·</span>
            <b>{percent.format(curvePoint.volatility)}</b> volatility
            <span>·</span>
            <b>{formatSharpe(curvePoint.sharpe_ratio)}</b> Sharpe
          </output>
        </label>
      </figcaption>
    </figure>
  );
}

export function EfficientFrontierWorkspace({
  portfolioId,
  frontier,
  holdings,
  isDemo,
  risk,
  smoothestAvailable = false,
  storedOutcome = null,
}: {
  portfolioId: string;
  frontier: EfficientFrontierAnalysis;
  holdings: HoldingMetric[];
  isDemo: boolean;
  risk: RiskSummary;
  smoothestAvailable?: boolean;
  storedOutcome?: WhatIfMixOutcome | null;
}) {
  const [viewState, setViewState] = useState<FrontierViewState>({
    analysis: null,
    viewCount: 0,
    busy: false,
    error: null,
  });
  const adjustedFrontier = viewState.analysis?.frontier?.available
    ? viewState.analysis.frontier
    : null;
  const activeFrontier = adjustedFrontier ?? frontier;
  const usesSyntheticPrices = isDemo && risk.evidence.provider === "synthetic_demo";
  const current = activeFrontier.portfolios.find(
    (portfolio) => portfolio.method === "current",
  ) ?? activeFrontier.portfolios[0];
  const [selection, setSelection] = useState<FrontierSelection>({
    kind: "preset",
    method: "current",
  });
  const [showAllPositions, setShowAllPositions] = useState(false);
  const [smoothestObjective, setSmoothestObjective] = useState<WhatIfMixObjective>("minimum_ulcer");
  const [smoothest, setSmoothest] = useState<{ busy: boolean; error: string | null; result: WhatIfMixOptimizeResult | null }>({
    busy: false,
    error: null,
    result: null,
  });
  const smoothestController = useRef<AbortController | null>(null);
  // Finished searches by objective, so switching back shows the stored answer at once.
  const smoothestByObjective = useRef(new Map<WhatIfMixObjective, WhatIfMixOptimizeResult>());
  useEffect(() => () => smoothestController.current?.abort(), []);
  const selected = useMemo(
    () => resolveSelection(activeFrontier, selection, isDemo, usesSyntheticPrices, smoothest.result),
    [activeFrontier, isDemo, selection, usesSyntheticPrices, smoothest.result],
  );
  const currentTarget = useMemo(
    () => presetTarget(current, adjustedFrontier !== null, isDemo, usesSyntheticPrices),
    [adjustedFrontier, current, isDemo, usesSyntheticPrices],
  );
  const curveIndex = useMemo(
    () => selection.kind === "frontier"
      ? Math.max(0, Math.min(activeFrontier.points.length - 1, selection.index))
      : nearestPointIndex(activeFrontier.points, selected),
    [activeFrontier.points, selected, selection],
  );
  const selectionIsCurrent = selected.method === "current";
  const selectedScenarioMethod = selection.kind === "preset" ? selection.method : null;
  const isMaximumSharpeSelected = selectedScenarioMethod === "maximum_sharpe";
  const isAdjusted = adjustedFrontier !== null;

  const sortedTargets = useMemo(
    () => selected.target_weights
      .slice()
      .sort((left, right) => (
        Math.abs(right.change_weight) - Math.abs(left.change_weight)
        || right.current_weight - left.current_weight
        || left.symbol.localeCompare(right.symbol)
      )),
    [selected],
  );
  const displayedTargets = showAllPositions ? sortedTargets : sortedTargets.slice(0, 10);
  const hasAdditionalTargets = sortedTargets.length > 10;
  const excludedHoldingCount = risk.evidence.exclusions.length;
  const candidateSymbols = new Set(activeFrontier.candidate_symbols);
  const historyExceptionSymbols = risk.evidence.history_exceptions.map(({ symbol }) => symbol);
  const positionSortDescription = selectionIsCurrent
    ? "current modeled weight"
    : "absolute weight change";

  function selectScenario(method: FrontierMethod) {
    const portfolio = activeFrontier.portfolios.find((item) => item.method === method);
    if (!portfolio) return;
    setSelection({ kind: "preset", method });
  }

  function runSmoothest(objective: WhatIfMixObjective) {
    smoothestController.current?.abort();
    const known = smoothestByObjective.current.get(objective);
    if (known) {
      setSmoothest({ busy: false, error: known.frontier ? null : "The found mix could not be placed on this frontier's model.", result: known });
      return;
    }
    const abort = new AbortController();
    smoothestController.current = abort;
    setSmoothest((prev) => ({ ...prev, busy: true, error: null }));
    optimizeWhatIfMix(portfolioId, { objective, weight_cap: frontier.weight_cap ?? 1 }, abort.signal)
      .then((result) => {
        smoothestByObjective.current.set(objective, result);
        if (abort.signal.aborted) return;
        setSmoothest({ busy: false, error: result.frontier ? null : "The found mix could not be placed on this frontier's model.", result });
      })
      .catch((reason) => {
        if (abort.signal.aborted) return;
        setSmoothest((prev) => ({ ...prev, busy: false, error: simulationErrorMessage(reason) }));
      });
  }

  function selectSmoothest() {
    setSelection({ kind: "smoothest" });
    if (!smoothest.result && !smoothest.busy) runSmoothest(smoothestObjective);
  }

  function changeSmoothestObjective(objective: WhatIfMixObjective) {
    if (objective === smoothestObjective && smoothest.result) return;
    setSmoothestObjective(objective);
    runSmoothest(objective);
  }

  const smoothestSelected = selection.kind === "smoothest";
  const showSmoothestChip = smoothestAvailable && !isAdjusted;
  const smoothestPoint = smoothest.result?.frontier ?? null;
  const smoothestFrontierReturn = smoothestPoint
    ? interpolateFrontierReturn(activeFrontier.points, smoothestPoint.modeled_volatility)
    : null;
  const performancePath = buildAppPath({ portfolioId, page: "performance" });
  const smoothestSearching = smoothestSelected && smoothest.busy;
  const workspaceBusy: { title: string; detail: string } | null = smoothestSearching
    ? {
      title: smoothest.result ? "Re-running the smoothest-mix search" : "Searching for the smoothest mix",
      detail: `Simulating ${frontier.observations.toLocaleString()} trading days across capped mixes · usually a few seconds. ${smoothest.result ? "The previous answer stays visible behind this." : "The figures behind this are the current portfolio until a mix is found."}`,
    }
    : viewState.busy
    ? {
      title: `Updating the frontier with ${viewState.viewCount} ${viewState.viewCount === 1 ? "return view" : "return views"}`,
      detail: "The last complete curve stays visible until the posterior model lands.",
    }
    : null;
  const ratio = (value: number | null | undefined) => (value == null ? "Not available" : value.toFixed(2));

  function selectFrontier(index: number) {
    const bounded = Math.max(0, Math.min(activeFrontier.points.length - 1, index));
    setSelection({ kind: "frontier", index: bounded });
  }

  function selectFeasible(index: number) {
    const bounded = Math.max(
      0,
      Math.min(activeFrontier.feasible_portfolios.length - 1, index),
    );
    setSelection({ kind: "feasible", index: bounded });
  }

  return (
    <section className="frontier-workspace" aria-labelledby="frontier-heading">
      <header className="frontier-header">
        <div>
          <span>{isAdjusted ? "View-adjusted portfolio map" : isDemo ? "Illustrative portfolio map" : "Historical portfolio map"}</span>
          <h2 id="frontier-heading">Where your portfolio sits</h2>
          <p>
            Explore feasible mixes below the efficient boundary. Select Maximum Sharpe to add
            your own return assumptions and watch the frontier update.
          </p>
        </div>
        <div className="frontier-model-status">
          <i aria-hidden="true" />
          <span>{isAdjusted ? "Posterior model" : isDemo ? "Illustrative demo" : "Historical model"}</span>
          <strong>
            {isAdjusted
              ? `${viewState.viewCount} ${viewState.viewCount === 1 ? "view" : "views"} active`
              : `${frontier.observations} ${usesSyntheticPrices ? "synthetic" : "shared"} returns`}
          </strong>
        </div>
      </header>

      <div className={`frontier-scenarios${showSmoothestChip ? " has-smoothest" : ""}`} role="group" aria-label="Portfolio scenario presets">
        {activeFrontier.portfolios.map((portfolio) => {
          const maximumSharpe = portfolio.method === "maximum_sharpe";
          const detail = maximumSharpe
            ? (viewState.busy
              ? `${viewState.viewCount} ${viewState.viewCount === 1 ? "return view" : "return views"} updating…`
              : viewState.error
              ? `${viewState.viewCount} ${viewState.viewCount === 1 ? "return view needs" : "return views need"} attention · select to review.`
              : viewState.analysis
              ? `${viewState.viewCount} ${viewState.viewCount === 1 ? "return view" : "return views"} active · select to edit or reset.`
              : "Add your expected returns and see the efficient frontier move.")
            : isDemo && portfolio.method === "current"
            ? usesSyntheticPrices
              ? "Your current weights inside the synthetic demo's modeled universe."
              : "Your current weights inside the historical simulation's modeled universe."
            : scenarioCopy[portfolio.method].detail;
          return (
            <button
              type="button"
              aria-pressed={portfolio.method === selectedScenarioMethod}
              className={portfolio.method === selectedScenarioMethod ? "is-selected" : ""}
              key={portfolio.method}
              onClick={() => selectScenario(portfolio.method)}
            >
              <span>{maximumSharpe ? "Adjust expected returns" : scenarioCopy[portfolio.method].eyebrow}</span>
              <strong>{portfolio.label}</strong>
              <small>{detail}</small>
            </button>
          );
        })}
        {showSmoothestChip && (
          <button
            type="button"
            className={`frontier-scenario--smoothest${smoothestSelected ? " is-selected" : ""}`}
            aria-pressed={smoothestSelected}
            aria-busy={smoothest.busy}
            onClick={selectSmoothest}
          >
            <span>Shallowest drawdowns <em>Off-frontier</em></span>
            <strong>{smoothest.busy && <LoaderCircle className="busy-spin" size={14} aria-hidden="true" />}Smoothest ride</strong>
            <small>
              {smoothest.busy
                ? "Searching simulated mixes over the window…"
                : smoothest.error
                ? "The search needs attention · select to review."
                : smoothest.result
                ? `Lowest ulcer index found: ${formatTearSheetValue(smoothest.result.found?.ulcer_index ?? null, "percent")} · select to compare.`
                : "Search the simulated window for the mix with the shallowest, shortest drawdowns."}
            </small>
          </button>
        )}
      </div>

      <div className="busy-region frontier-summary-region" aria-busy={workspaceBusy !== null}>
        {workspaceBusy && (
          <>
            <div className="busy-bar" role="progressbar" aria-label={workspaceBusy.title} />
            <BusyOverlay pinned title={workspaceBusy.title} detail={workspaceBusy.detail} />
          </>
        )}
      <div className={`frontier-selected-summary busy-region__content${workspaceBusy ? " is-dimmed" : ""}`} aria-live="polite">
        <div>
          <span>{isAdjusted ? "Posterior expected return" : isDemo ? "Illustrative return" : "Historical return"}</span>
          <strong>{percent.format(selected.annual_return)}</strong>
          <small>{signedPercent(selected.annual_return - currentTarget.annual_return)} vs current</small>
        </div>
        <div>
          <span>Modeled volatility</span>
          <strong>{percent.format(selected.modeled_volatility)}</strong>
          <small>{signedPercent(selected.modeled_volatility - currentTarget.modeled_volatility)} vs current</small>
        </div>
        <div>
          <span>{isAdjusted ? "Posterior Sharpe" : "Ex-post Sharpe"}</span>
          <strong>{formatSharpe(selected.sharpe_ratio)}</strong>
          <small>{percent.format(activeFrontier.risk_free_rate)} fixed annual risk-free input</small>
        </div>
        <div>
          <span>One-way turnover</span>
          <strong>{percent.format(selected.turnover)}</strong>
          <small>{selectionIsCurrent ? "No proposed change" : "Full target, before costs"}</small>
        </div>
      </div>
      </div>

      <div className={`frontier-main-grid${isMaximumSharpeSelected ? " frontier-main-grid--views" : ""}`}>
        <EfficientFrontierChart
          frontier={activeFrontier}
          historicalFrontier={adjustedFrontier ? frontier : null}
          selected={selected}
          curveIndex={curveIndex}
          isDemo={isDemo}
          onSelectFrontier={selectFrontier}
          onSelectFeasible={selectFeasible}
          smoothest={smoothestPoint ? { volatility: smoothestPoint.modeled_volatility, annual_return: smoothestPoint.annual_return, sharpe_ratio: smoothestPoint.sharpe_ratio, frontierReturn: smoothestFrontierReturn } : null}
          busyLabel={workspaceBusy?.title ?? null}
        />
        <BlackLittermanViewEditor
          portfolioId={portfolioId}
          frontier={frontier}
          holdings={holdings}
          hidden={!isMaximumSharpeSelected}
          isDemo={isDemo}
          usesSyntheticPrices={usesSyntheticPrices}
          state={viewState}
          onStateChange={setViewState}
        />
        {!isMaximumSharpeSelected && (
          <aside className="frontier-explainer" aria-label="Efficient frontier evidence and interpretation">
            {viewState.viewCount > 0 && (
              <button
                type="button"
                className="frontier-active-views"
                onClick={() => selectScenario("maximum_sharpe")}
              >
                <span>
                  {viewState.viewCount} {viewState.viewCount === 1 ? "return view" : "return views"} {isAdjusted ? "active" : "entered"}
                </span>
                <strong>Select Maximum Sharpe to edit or reset</strong>
              </button>
            )}
            <span>{smoothestSelected && !smoothest.result ? "Shallowest drawdowns found" : selected.eyebrow}</span>
            <h3>{smoothestSelected && !smoothest.result ? "Smoothest ride" : selected.label}</h3>
            <p>{smoothestSelected && !smoothest.result ? (smoothest.busy ? "Searching simulated mixes over the window…" : "The search has not produced a mix yet.") : `${selected.detail} ${selectionIsCurrent ? "It may sit below the frontier or outside the capped policy set." : "The dashed guide shows the move from your current modeled mix."}`}</p>
            {smoothestSelected && (
              <div className="smoothest-explainer" aria-label="Smoothest ride search">
                <div className="smoothest-explainer__objective" role="group" aria-label="Search objective">
                  <button type="button" aria-pressed={smoothestObjective === "minimum_ulcer"} disabled={smoothest.busy} onClick={() => changeSmoothestObjective("minimum_ulcer")}>Lowest ulcer index</button>
                  <button type="button" aria-pressed={smoothestObjective === "return_per_ulcer"} disabled={smoothest.busy} onClick={() => changeSmoothestObjective("return_per_ulcer")}>Best return per unit of ulcer</button>
                </div>
                {smoothest.error && <p className="smoothest-explainer__error" role="alert"><CircleAlert size={14} aria-hidden="true" />{smoothest.error}</p>}
                {smoothest.busy && !smoothest.result && (
                  <div className="smoothest-explainer__skeleton">
                    <SkeletonRows rows={5} label="Smoothest-mix comparison loading" />
                    <p className="busy-inline"><LoaderCircle className="busy-spin" size={13} aria-hidden="true" />Comparing the found mix with your current portfolio over the window.</p>
                  </div>
                )}
                {smoothest.result && (
                  <>
                    <p>{smoothest.result.detail}</p>
                    <table>
                      <thead><tr><th scope="col">Over the window</th><th scope="col">Current</th><th scope="col">Smoothest</th></tr></thead>
                      <tbody>
                        <tr><th scope="row">Ulcer index</th><td>{formatTearSheetValue(storedOutcome?.ulcer_index ?? smoothest.result.stored?.ulcer_index ?? null, "percent")}</td><td><strong>{formatTearSheetValue(smoothest.result.found?.ulcer_index ?? null, "percent")}</strong></td></tr>
                        <tr><th scope="row">Return per unit of ulcer</th><td>{ratio(storedOutcome?.return_per_ulcer ?? smoothest.result.stored?.return_per_ulcer)}</td><td><strong>{ratio(smoothest.result.found?.return_per_ulcer)}</strong></td></tr>
                        <tr><th scope="row">Maximum drawdown</th><td>{formatTearSheetValue(storedOutcome?.max_drawdown ?? smoothest.result.stored?.max_drawdown ?? null, "percent")}</td><td><strong>{formatTearSheetValue(smoothest.result.found?.max_drawdown ?? null, "percent")}</strong></td></tr>
                        <tr><th scope="row">CAGR</th><td>{formatTearSheetValue(storedOutcome?.cagr ?? smoothest.result.stored?.cagr ?? null, "percent")}</td><td><strong>{formatTearSheetValue(smoothest.result.found?.cagr ?? null, "percent")}</strong></td></tr>
                        <tr><th scope="row">Annualized volatility</th><td>{formatTearSheetValue(storedOutcome?.annualized_volatility ?? smoothest.result.stored?.annualized_volatility ?? null, "percent")}</td><td><strong>{formatTearSheetValue(smoothest.result.found?.annualized_volatility ?? null, "percent")}</strong></td></tr>
                      </tbody>
                    </table>
                    {smoothestPoint && smoothestFrontierReturn != null && (
                      <p>
                        The variance frontier at this volatility returns {percent.format(smoothestFrontierReturn)} against {percent.format(smoothestPoint.annual_return)} here
                        {smoothestPoint.frontier_ulcer_index_at_volatility != null ? `, with an ulcer index of ${formatTearSheetValue(smoothestPoint.frontier_ulcer_index_at_volatility, "percent")} for the nearest frontier mix` : ""}.
                      </p>
                    )}
                    {smoothest.result.stability && (
                      <p>Re-run on the most recent half of the window alone, the answer moves by up to {percent.format(smoothest.result.stability.largest_weight_shift ?? 0)} on one asset.</p>
                    )}
                    <a href={performancePath}>Try it with leverage on the Performance page →</a>
                  </>
                )}
              </div>
            )}
            <dl>
              <div><dt>{usesSyntheticPrices ? "Synthetic window" : isDemo ? "Simulation window" : "Historical window"}</dt><dd>{formatDate(frontier.start_date)} – {formatDate(frontier.end_date)}</dd></div>
              <div><dt>Return input</dt><dd>{isAdjusted ? "Black–Litterman posterior" : "Annualized arithmetic mean"}</dd></div>
              <div><dt>Risk input</dt><dd>{isAdjusted ? `${usesSyntheticPrices ? "Synthetic baseline" : "Historical price relationships"} + uncertainty from your views` : `${usesSyntheticPrices ? "Synthetic" : "Historical"} daily price relationships`}</dd></div>
              <div><dt>Scenario policy</dt><dd>Long-only · {percent.format(activeFrontier.weight_cap ?? 0)} cap</dd></div>
              <div><dt>Modeled coverage</dt><dd>{percent.format(risk.coverage)}</dd></div>
              <div><dt>Excluded holdings</dt><dd>{risk.evidence.exclusions.length}</dd></div>
              <div><dt>Candidate assets</dt><dd>{activeFrontier.candidate_symbols.length}</dd></div>
              <div><dt>History exceptions</dt><dd>{historyExceptionSymbols.length}</dd></div>
            </dl>
            <p className="frontier-explainer__boundary"><CircleAlert size={16} />{isAdjusted ? "Posterior returns reflect your assumptions and model uncertainty; they are not forecasts or recommendations." : usesSyntheticPrices ? "Synthetic security paths are illustrative inputs, not observed returns, forecasts, or recommendations." : isDemo ? "Observed security prices support a hypothetical model portfolio, not an investor account record, forecast, or recommendation." : "Historical security returns are not broker-verified account returns, expected returns, or a recommendation."}</p>
          </aside>
        )}
      </div>

      <section className="frontier-allocation" aria-labelledby="frontier-allocation-heading">
        <div className="frontier-allocation__heading">
          <div>
            <span>Allocation drill-down</span>
            <h3 id="frontier-allocation-heading">{selectionIsCurrent ? "Current modeled weights" : `How ${selected.label} changes the mix`}</h3>
          </div>
          <div className="frontier-allocation__controls">
            <p id="frontier-allocation-summary">
              {showAllPositions
                ? `Showing all ${sortedTargets.length} modeled positions, sorted by ${positionSortDescription}.`
                : `Showing ${Math.min(10, sortedTargets.length)} of ${sortedTargets.length} modeled positions, sorted by ${positionSortDescription}.`}
              {excludedHoldingCount > 0 && ` ${excludedHoldingCount} excluded ${excludedHoldingCount === 1 ? "holding does" : "holdings do"} not receive model targets.`}
              {candidateSymbols.size > 0 && ` ${candidateSymbols.size} candidate ${candidateSymbols.size === 1 ? "asset is" : "assets are"} not held today and ${candidateSymbols.size === 1 ? "starts" : "start"} at 0%.`}
              {historyExceptionSymbols.length > 0 && ` ${historyExceptionSymbols.join(", ")} ${historyExceptionSymbols.length === 1 ? "uses" : "use"} the material near-history exception.`}
            </p>
            {hasAdditionalTargets && (
              <button
                type="button"
                className="frontier-allocation-toggle"
                aria-controls="frontier-allocation-list"
                aria-expanded={showAllPositions}
                onClick={() => setShowAllPositions((expanded) => !expanded)}
              >
                {showAllPositions
                  ? "Show largest 10"
                  : `Show all ${sortedTargets.length} modeled positions`}
                <ChevronDown
                  aria-hidden="true"
                  className={showAllPositions ? "is-expanded" : ""}
                  size={16}
                />
              </button>
            )}
          </div>
        </div>
        <div
          id="frontier-allocation-list"
          className={`frontier-allocation-list${showAllPositions ? " is-expanded" : ""} busy-region__content${workspaceBusy ? " is-dimmed" : ""}`}
          aria-busy={workspaceBusy !== null}
          aria-describedby="frontier-allocation-summary"
          aria-label={`Allocation details for ${selected.label}`}
          role="region"
          tabIndex={showAllPositions ? 0 : undefined}
        >
          {displayedTargets.map((target) => {
            const style = {
              "--current-weight": `${Math.max(0, Math.min(target.current_weight, 1)) * 100}%`,
              "--target-weight": `${Math.max(0, Math.min(target.target_weight, 1)) * 100}%`,
            } as CSSProperties;
            return (
              <div className="frontier-allocation-row" key={target.symbol} style={style}>
                <strong>
                  {target.symbol}
                  {candidateSymbols.has(target.symbol) && (
                    <span className="frontier-allocation-row__candidate">Candidate</span>
                  )}
                </strong>
                <div className="frontier-allocation-row__values">
                  <span>{percent.format(target.current_weight)}</span>
                  <ArrowRight size={13} aria-hidden="true" />
                  <b>{percent.format(target.target_weight)}</b>
                </div>
                <div className="frontier-allocation-row__track" aria-hidden="true">
                  <i className="is-current" />
                  <i className="is-target" />
                </div>
                <span className={`frontier-allocation-row__change${target.change_value < 0 ? " is-negative" : ""}`}>
                  {target.change_value === 0 ? "—" : `${target.change_value > 0 ? "+" : "−"}${currency.format(Math.abs(target.change_value))}`}
                </span>
              </div>
            );
          })}
        </div>
      </section>

      <div className="frontier-boundary">
        <CircleAlert size={18} />
        <p><strong>Analytical scenario only.</strong> Full targets omit taxes, tax lots, fees, spreads, liquidity, market impact, and execution. {activeFrontier.detail}</p>
      </div>
    </section>
  );
}
