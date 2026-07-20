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
import { percent } from "../../lib/format";
import type { PassiveLeverageAnalysis, PassiveLeveragePoint } from "../../types";

const PORTFOLIO = "#0d766e";
const SCENARIO = "#a65b50";
const SOURCE = "#756e62";
const GRID = "#ded9ce";

function dateValue(value: string): number {
  return new Date(`${value}T12:00:00`).getTime();
}

function tickDate(value: number): string {
  return new Intl.DateTimeFormat("en-US", { month: "short", year: "2-digit" }).format(
    new Date(value),
  );
}

function chartPoints(result: PassiveLeverageAnalysis, points: PassiveLeveragePoint[]) {
  const freeze = result.phase_boundary_date ? dateValue(result.phase_boundary_date) : null;
  return points.map((point) => {
    const date = dateValue(point.observation_date);
    return {
      date,
      Portfolio: point.portfolio_cumulative_return,
      "Unlevered source": point.source_cumulative_return,
      "Passive scenario": freeze === null ? point.scenario_cumulative_return : null,
      "Scenario · backcast": freeze !== null && date <= freeze
        ? point.scenario_cumulative_return
        : null,
      "Scenario · holdout": freeze !== null && date >= freeze
        ? point.scenario_cumulative_return
        : null,
    };
  });
}

export function PassiveLeveragePathChart({
  result,
  points = result.points,
  preview = false,
}: {
  result: PassiveLeverageAnalysis;
  points?: PassiveLeveragePoint[];
  preview?: boolean;
}) {
  const freeze = result.phase_boundary_date ? dateValue(result.phase_boundary_date) : null;
  const data = chartPoints(result, points);

  return (
    <div className="passive-leverage-chart">
      <div className="passive-leverage-chart__legend" aria-label="Scenario chart series">
        <span className="is-portfolio">Portfolio</span>
        <span className="is-scenario">Financed passive scenario</span>
        <span className="is-source">Unlevered {result.source_symbol}</span>
        {preview
          ? <small className="is-preview">Chart preview · metrics update after check</small>
          : freeze !== null && <small>Scenario is dashed before weights froze</small>}
      </div>
      <div className="passive-leverage-chart__canvas" aria-hidden="true">
        <ResponsiveContainer width="100%" height={340}>
          <LineChart data={data} margin={{ top: 18, right: 22, bottom: 6, left: 0 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis
              dataKey="date"
              type="number"
              domain={["dataMin", "dataMax"]}
              tickFormatter={tickDate}
              tickLine={false}
              axisLine={false}
              minTickGap={42}
            />
            <YAxis
              tickFormatter={(value: number) => percent.format(value)}
              tickLine={false}
              axisLine={false}
              width={54}
            />
            <Tooltip
              labelFormatter={(value) => tickDate(Number(value))}
              formatter={(value, name) => [percent.format(Number(value)), String(name)]}
            />
            {freeze !== null && (
              <ReferenceLine
                x={freeze}
                stroke={SOURCE}
                strokeDasharray="2 4"
                label={{
                  value: "Weights frozen",
                  position: "insideTopRight",
                  fill: "#625c52",
                  fontSize: 10,
                }}
              />
            )}
            <Line
              dataKey="Portfolio"
              stroke={PORTFOLIO}
              strokeWidth={2.5}
              dot={false}
              connectNulls
              isAnimationActive={false}
            />
            <Line
              dataKey="Unlevered source"
              stroke={SOURCE}
              strokeWidth={1.3}
              strokeDasharray="2 5"
              dot={false}
              connectNulls
              isAnimationActive={false}
            />
            <Line
              dataKey="Passive scenario"
              stroke={SCENARIO}
              strokeWidth={2.5}
              dot={false}
              connectNulls
              isAnimationActive={false}
            />
            <Line
              dataKey="Scenario · backcast"
              stroke={SCENARIO}
              strokeOpacity={0.58}
              strokeWidth={2.1}
              strokeDasharray="7 5"
              dot={false}
              connectNulls={false}
              isAnimationActive={false}
            />
            <Line
              dataKey="Scenario · holdout"
              stroke={SCENARIO}
              strokeWidth={2.5}
              dot={false}
              connectNulls={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
