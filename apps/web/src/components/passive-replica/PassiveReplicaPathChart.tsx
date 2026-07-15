import { useState } from "react";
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
import { percent, shortDate } from "../../lib/format";
import type { PassiveReplicaAnalysis, PassiveReplicaPoint } from "../../types";

const PORTFOLIO = "#0d766e";
const REPLICA = "#a65b50";
const BENCHMARK = "#d4a72c";
const GRID = "#ded9ce";

function dateValue(value: string): number {
  return new Date(`${value}T12:00:00`).getTime();
}

function tickDate(value: number): string {
  return new Intl.DateTimeFormat("en-US", { month: "short", year: "2-digit" }).format(new Date(value));
}

function chartPoints(
  points: PassiveReplicaPoint[],
  freeze: number,
  fullHistory: boolean,
) {
  return points.map((point) => {
    const date = dateValue(point.observation_date);
    return {
      date,
      Portfolio: point.portfolio_cumulative_return,
      SPY: point.benchmark_cumulative_return,
      "Replica · backcast": fullHistory && date <= freeze ? point.replica_cumulative_return : null,
      "Replica · holdout": !fullHistory || date >= freeze ? point.replica_cumulative_return : null,
    };
  });
}

export function PassiveReplicaPathChart({
  replica,
  height,
}: {
  replica: PassiveReplicaAnalysis;
  height: number;
}) {
  const hasFullHistory = replica.full_points.length > 0;
  const [scope, setScope] = useState<"full" | "holdout">("full");
  const fullHistory = scope === "full" && hasFullHistory;
  const freeze = dateValue(replica.holdout_start_date ?? replica.points[0]?.observation_date ?? "1970-01-01");
  const data = chartPoints(fullHistory ? replica.full_points : replica.points, freeze, fullHistory);
  const phaseLabel = (value: number) => fullHistory
    ? value < freeze ? "In-sample backcast" : "Out-of-sample holdout"
    : "Out-of-sample holdout · rebased";

  return (
    <div className="passive-path">
      <div className="passive-path__toolbar">
        <div className="passive-path__legend" aria-label="Comparison series and replica phases">
          <span className="is-portfolio">Portfolio</span>
          <span className="is-benchmark">SPY</span>
          {hasFullHistory && <span className="is-backcast">Replica · backcast</span>}
          <span className="is-holdout">Replica · holdout</span>
        </div>
        {hasFullHistory && (
          <div className="passive-path__scope" role="group" aria-label="Passive replica chart period">
            <button type="button" aria-pressed={scope === "full"} onClick={() => setScope("full")}>Full history</button>
            <button type="button" aria-pressed={scope === "holdout"} onClick={() => setScope("holdout")}>Holdout only</button>
          </div>
        )}
      </div>
      <div className="passive-path__chart" aria-hidden="true">
        <ResponsiveContainer width="100%" height={height}>
          <LineChart data={data} margin={{ top: 18, right: 22, bottom: 6, left: 0 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="date" type="number" domain={["dataMin", "dataMax"]} tickFormatter={tickDate} tickLine={false} axisLine={false} minTickGap={42} />
            <YAxis tickFormatter={(value: number) => percent.format(value)} tickLine={false} axisLine={false} width={54} />
            <Tooltip
              labelFormatter={(value) => `${tickDate(Number(value))} · ${phaseLabel(Number(value))}`}
              formatter={(value, name) => [percent.format(Number(value)), String(name)]}
            />
            {fullHistory && (
              <ReferenceLine
                x={freeze}
                stroke="#756e62"
                strokeDasharray="2 4"
                label={{ value: "Weights frozen", position: "insideTopRight", fill: "#625c52", fontSize: 10 }}
              />
            )}
            <Line dataKey="Portfolio" stroke={PORTFOLIO} strokeWidth={2.4} dot={false} connectNulls isAnimationActive={false} />
            <Line dataKey="SPY" stroke={BENCHMARK} strokeWidth={1.6} strokeDasharray="2 3" dot={false} connectNulls isAnimationActive={false} />
            <Line dataKey="Replica · backcast" stroke={REPLICA} strokeOpacity={0.52} strokeWidth={1.8} strokeDasharray="7 5" dot={false} connectNulls={false} isAnimationActive={false} />
            <Line dataKey="Replica · holdout" stroke={REPLICA} strokeWidth={2.35} dot={false} connectNulls={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="passive-path__scope-note">
        {fullHistory
          ? `${replica.full_start_date ? shortDate(replica.full_start_date) : "Start unavailable"} – ${replica.full_end_date ? shortDate(replica.full_end_date) : "End unavailable"} · dashed before weights froze, solid afterward`
          : `${replica.holdout_start_date ? shortDate(replica.holdout_start_date) : "Start unavailable"} – ${replica.holdout_end_date ? shortDate(replica.holdout_end_date) : "End unavailable"} · ${replica.holdout_observations} held-out observations, rebased to zero`}
      </p>
    </div>
  );
}
