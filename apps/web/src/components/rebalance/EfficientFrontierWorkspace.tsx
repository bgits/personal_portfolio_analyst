import { useEffect, useMemo, useState, type CSSProperties, type KeyboardEvent } from "react";
import { ArrowRight, CircleAlert } from "lucide-react";
import {
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { currency, percent } from "../../lib/format";
import { chartTheme } from "../../lib/chartTheme";
import type {
  EfficientFrontierAnalysis,
  EfficientFrontierPoint,
  EfficientFrontierPortfolio,
  RiskSummary,
} from "../../types";

type FrontierMethod = EfficientFrontierPortfolio["method"];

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
  portfolio: EfficientFrontierPortfolio,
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

interface TooltipPayload {
  payload?: EfficientFrontierPoint & { label?: string };
}

function FrontierTooltip({ active, payload }: { active?: boolean; payload?: TooltipPayload[] }) {
  const point = payload?.[0]?.payload;
  if (!active || !point) return null;
  return (
    <div className="frontier-tooltip">
      <strong>{point.label ?? "Efficient portfolio"}</strong>
      <span>Historical return {percent.format(point.annual_return)}</span>
      <span>Modeled volatility {percent.format(point.volatility)}</span>
      <span>Sharpe {formatSharpe(point.sharpe_ratio)}</span>
    </div>
  );
}

function EfficientFrontierChart({
  frontier,
  selected,
  inspectedIndex,
  onInspect,
}: {
  frontier: EfficientFrontierAnalysis;
  selected: EfficientFrontierPortfolio;
  inspectedIndex: number;
  onInspect: (index: number) => void;
}) {
  const reducedMotion = useReducedMotion();
  const current = frontier.portfolios.find((portfolio) => portfolio.method === "current")!;
  const minimum = frontier.portfolios.find(
    (portfolio) => portfolio.method === "minimum_variance",
  )!;
  const maximumSharpe = frontier.portfolios.find(
    (portfolio) => portfolio.method === "maximum_sharpe",
  )!;
  const inspected = frontier.points[inspectedIndex];
  const allPoints = [
    ...frontier.points,
    ...frontier.portfolios.map((portfolio) => ({
      volatility: portfolio.modeled_volatility,
      annual_return: portfolio.annual_return,
    })),
  ];
  const minVolatility = Math.min(...allPoints.map((point) => point.volatility));
  const maxVolatility = Math.max(...allPoints.map((point) => point.volatility));
  const minReturn = Math.min(...allPoints.map((point) => point.annual_return));
  const maxReturn = Math.max(...allPoints.map((point) => point.annual_return));
  const volatilityPadding = Math.max((maxVolatility - minVolatility) * 0.14, 0.002);
  const returnPadding = Math.max((maxReturn - minReturn) * 0.16, 0.01);
  const scenarioPoints = (portfolio: EfficientFrontierPortfolio) => [{
    volatility: portfolio.modeled_volatility,
    annual_return: portfolio.annual_return,
    sharpe_ratio: portfolio.sharpe_ratio,
    label: portfolio.label,
  }];

  function handleScrubberKey(event: KeyboardEvent<HTMLInputElement>) {
    const keyMovement: Record<string, number> = {
      ArrowLeft: -1,
      ArrowDown: -1,
      ArrowRight: 1,
      ArrowUp: 1,
    };
    if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      onInspect(event.key === "Home" ? 0 : frontier.points.length - 1);
      return;
    }
    const movement = keyMovement[event.key];
    if (movement == null) return;
    event.preventDefault();
    onInspect(Math.max(0, Math.min(frontier.points.length - 1, inspectedIndex + movement)));
  }

  return (
    <figure className="frontier-chart">
      <div
        className="frontier-chart__canvas"
        role="img"
        aria-label="Historical efficient frontier comparing the current portfolio, minimum variance, and maximum Sharpe scenarios by annualized modeled volatility and historical arithmetic return"
      >
        <ResponsiveContainer width="100%" height={430}>
          <ComposedChart
            data={frontier.points}
            margin={{ top: 24, right: 22, bottom: 20, left: 8 }}
          >
            <CartesianGrid stroke={chartTheme.grid} strokeDasharray="2 7" />
            <XAxis
              type="number"
              dataKey="volatility"
              domain={[minVolatility - volatilityPadding, maxVolatility + volatilityPadding]}
              tickFormatter={(value) => percent.format(Number(value))}
              tickLine={false}
              axisLine={false}
              label={{ value: "Modeled annual volatility", position: "insideBottom", offset: -12 }}
            />
            <YAxis
              type="number"
              dataKey="annual_return"
              domain={[minReturn - returnPadding, maxReturn + returnPadding]}
              tickFormatter={(value) => percent.format(Number(value))}
              tickLine={false}
              axisLine={false}
              width={58}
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
            <Line
              type="monotone"
              dataKey="annual_return"
              stroke={chartTheme.strategy}
              strokeWidth={4}
              dot={false}
              activeDot={{ r: 6, fill: chartTheme.strategy, stroke: "#fff", strokeWidth: 2 }}
              isAnimationActive={!reducedMotion}
              animationDuration={520}
            />
            <Scatter
              name="Current portfolio"
              data={scenarioPoints(current)}
              fill="#0b0f0c"
              shape="diamond"
              isAnimationActive={!reducedMotion}
            />
            <Scatter
              name="Minimum variance"
              data={scenarioPoints(minimum)}
              fill="#ffffff"
              stroke={chartTheme.strategy}
              strokeWidth={3}
              shape="circle"
              isAnimationActive={!reducedMotion}
            />
            <Scatter
              name="Maximum Sharpe"
              data={scenarioPoints(maximumSharpe)}
              fill={chartTheme.strategy}
              stroke="#ffffff"
              strokeWidth={1.5}
              shape="star"
              isAnimationActive={!reducedMotion}
            />
            <Scatter
              name="Inspected frontier point"
              data={[{ ...inspected, label: `Frontier portfolio ${inspectedIndex + 1}` }]}
              fill={chartTheme.benchmark}
              shape="cross"
              isAnimationActive={false}
            />
            <Tooltip content={<FrontierTooltip />} cursor={{ stroke: chartTheme.grid }} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <figcaption>
        <div className="frontier-legend" aria-label="Chart key">
          <span><i className="frontier-key frontier-key--line" />Efficient frontier</span>
          <span><i className="frontier-key frontier-key--current" />Current</span>
          <span><i className="frontier-key frontier-key--minimum" />Minimum variance</span>
          <span><i className="frontier-key frontier-key--sharpe" />Maximum Sharpe</span>
        </div>
        <label className="frontier-scrubber" htmlFor="frontier-point-scrubber">
          <span>Explore the curve</span>
          <input
            id="frontier-point-scrubber"
            type="range"
            min={0}
            max={frontier.points.length - 1}
            value={inspectedIndex}
            onChange={(event) => onInspect(Number(event.target.value))}
            onKeyDown={handleScrubberKey}
            aria-label="Explore the efficient frontier"
            aria-valuetext={`Frontier portfolio ${inspectedIndex + 1} of ${frontier.points.length}: ${percent.format(inspected.annual_return)} historical return, ${percent.format(inspected.volatility)} modeled volatility, Sharpe ${formatSharpe(inspected.sharpe_ratio)}`}
          />
          <output htmlFor="frontier-point-scrubber">
            <b>{percent.format(inspected.annual_return)}</b> return
            <span>·</span>
            <b>{percent.format(inspected.volatility)}</b> volatility
            <span>·</span>
            <b>{formatSharpe(inspected.sharpe_ratio)}</b> Sharpe
          </output>
        </label>
      </figcaption>
    </figure>
  );
}

export function EfficientFrontierWorkspace({
  frontier,
  risk,
}: {
  frontier: EfficientFrontierAnalysis;
  risk: RiskSummary;
}) {
  const [method, setMethod] = useState<FrontierMethod>("current");
  const selected = frontier.portfolios.find((portfolio) => portfolio.method === method)
    ?? frontier.portfolios[0];
  const current = frontier.portfolios.find((portfolio) => portfolio.method === "current")
    ?? frontier.portfolios[0];
  const [inspectedIndex, setInspectedIndex] = useState(() =>
    nearestPointIndex(frontier.points, selected),
  );

  useEffect(() => {
    setMethod("current");
    setInspectedIndex(nearestPointIndex(frontier.points, current));
  }, [current, frontier.points]);

  const displayedTargets = useMemo(
    () => selected.target_weights
      .slice()
      .sort((left, right) => Math.abs(right.change_weight) - Math.abs(left.change_weight))
      .slice(0, 10),
    [selected],
  );

  function selectScenario(nextMethod: FrontierMethod) {
    const next = frontier.portfolios.find((portfolio) => portfolio.method === nextMethod);
    if (!next) return;
    setMethod(nextMethod);
    setInspectedIndex(nearestPointIndex(frontier.points, next));
  }

  return (
    <section className="frontier-workspace" aria-labelledby="frontier-heading">
      <header className="frontier-header">
        <div>
          <span>Historical risk-return map</span>
          <h2 id="frontier-heading">Where your portfolio sits</h2>
          <p>Compare the current modeled mix with full long-only targets. Return is a historical arithmetic fit—not a forecast.</p>
        </div>
        <div className="frontier-model-status">
          <i aria-hidden="true" />
          <span>Historical model</span>
          <strong>{frontier.observations} shared returns</strong>
        </div>
      </header>

      <div className="frontier-scenarios" role="tablist" aria-label="Efficient frontier scenarios">
        {frontier.portfolios.map((portfolio) => (
          <button
            type="button"
            role="tab"
            aria-selected={portfolio.method === method}
            className={portfolio.method === method ? "is-selected" : ""}
            key={portfolio.method}
            onClick={() => selectScenario(portfolio.method)}
          >
            <span>{scenarioCopy[portfolio.method].eyebrow}</span>
            <strong>{portfolio.label}</strong>
            <small>{scenarioCopy[portfolio.method].detail}</small>
          </button>
        ))}
      </div>

      <div className="frontier-selected-summary" aria-live="polite">
        <div>
          <span>Historical return</span>
          <strong>{percent.format(selected.annual_return)}</strong>
          <small>{signedPercent(selected.annual_return - current.annual_return)} vs current</small>
        </div>
        <div>
          <span>Modeled volatility</span>
          <strong>{percent.format(selected.modeled_volatility)}</strong>
          <small>{signedPercent(selected.modeled_volatility - current.modeled_volatility)} vs current</small>
        </div>
        <div>
          <span>Ex-post Sharpe</span>
          <strong>{formatSharpe(selected.sharpe_ratio)}</strong>
          <small>{frontier.risk_free_rate.toFixed(2)} fixed annual risk-free input</small>
        </div>
        <div>
          <span>One-way turnover</span>
          <strong>{percent.format(selected.turnover)}</strong>
          <small>{selected.method === "current" ? "No proposed change" : "Full target, before costs"}</small>
        </div>
      </div>

      <div className="frontier-main-grid">
        <EfficientFrontierChart
          frontier={frontier}
          selected={selected}
          inspectedIndex={inspectedIndex}
          onInspect={setInspectedIndex}
        />
        <aside className="frontier-explainer" aria-label="Efficient frontier evidence and interpretation">
          <span>Selected scenario</span>
          <h3>{selected.label}</h3>
          <p>{scenarioCopy[selected.method].detail} {selected.method === "current" ? "It may sit outside the capped frontier policy." : "The dashed guide shows the move from the current modeled mix."}</p>
          <dl>
            <div><dt>Historical window</dt><dd>{formatDate(frontier.start_date)} – {formatDate(frontier.end_date)}</dd></div>
            <div><dt>Return input</dt><dd>Annualized arithmetic mean</dd></div>
            <div><dt>Risk model</dt><dd>Ledoit-Wolf covariance</dd></div>
            <div><dt>Scenario policy</dt><dd>Long-only · {percent.format(frontier.weight_cap ?? 0)} cap</dd></div>
            <div><dt>Modeled coverage</dt><dd>{percent.format(risk.coverage)}</dd></div>
            <div><dt>Excluded holdings</dt><dd>{risk.evidence.exclusions.length}</dd></div>
          </dl>
          <p className="frontier-explainer__boundary"><CircleAlert size={16} />Historical security returns are not broker-verified account returns, expected returns, or a recommendation.</p>
        </aside>
      </div>

      <section className="frontier-allocation" aria-labelledby="frontier-allocation-heading">
        <div className="frontier-allocation__heading">
          <div>
            <span>Allocation drill-down</span>
            <h3 id="frontier-allocation-heading">{selected.method === "current" ? "Current modeled weights" : "What the full target changes"}</h3>
          </div>
          <p>{selected.method === "current" ? "Choose another scenario to compare weights and modeled dollar changes." : `Largest changes across ${selected.target_weights.length} historically modeled holdings.`}</p>
        </div>
        <div className="frontier-allocation-list">
          {displayedTargets.map((target) => {
            const style = {
              "--current-weight": `${Math.max(0, Math.min(target.current_weight, 1)) * 100}%`,
              "--target-weight": `${Math.max(0, Math.min(target.target_weight, 1)) * 100}%`,
            } as CSSProperties;
            return (
              <div className="frontier-allocation-row" key={target.symbol} style={style}>
                <strong>{target.symbol}</strong>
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
        <p><strong>Analytical scenario only.</strong> Full targets omit taxes, tax lots, fees, spreads, liquidity, market impact, and execution. {frontier.detail}</p>
      </div>
    </section>
  );
}
