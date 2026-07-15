import { ExternalLink } from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { percent, ratio, shortDate } from "../../lib/format";
import type { PassiveReplicaAnalysis } from "../../types";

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

export function PassiveReplicaResult({ replica }: { replica: PassiveReplicaAnalysis }) {
  if (!replica.available || !replica.diagnostics) return null;
  const points = replica.points.map((point) => ({
    date: dateValue(point.observation_date),
    Portfolio: point.portfolio_cumulative_return,
    "Passive replica": point.replica_cumulative_return,
    SPY: point.benchmark_cumulative_return,
  }));

  return (
    <section className="factor-replica-result" aria-labelledby="factor-replica-result-heading">
      <div className="factor-replica-result__heading">
        <div>
          <span>Completed replica</span>
          <h3 id="factor-replica-result-heading">Component weights and held-out return path</h3>
          <p>The weights were frozen after training. The chart begins with the later observations that were not used to select the mix.</p>
        </div>
        <dl>
          <div><dt>Training</dt><dd>{replica.training_observations} observations</dd></div>
          <div><dt>Holdout</dt><dd>{replica.holdout_observations} observations</dd></div>
        </dl>
      </div>

      <div className="factor-replica-result__grid">
        <section className="factor-replica-components" aria-labelledby="factor-replica-components-heading">
          <div>
            <span>Frozen mix</span>
            <h4 id="factor-replica-components-heading">{replica.weights.length} selected proxies</h4>
          </div>
          {replica.weights.map((weight) => (
            <a href={weight.official_url} target="_blank" rel="noreferrer" key={weight.symbol}>
              <span><b>{weight.symbol}</b><small>{weight.category}</small></span>
              <i><em style={{ width: percent.format(weight.weight) }} /></i>
              <strong>{percent.format(weight.weight)}</strong>
              <ExternalLink size={13} aria-hidden="true" />
            </a>
          ))}
          <p>Long-only · selected weights total 100% · 5% minimum selected weight</p>
        </section>

        <figure className="factor-replica-timeseries" aria-labelledby="factor-replica-timeseries-heading">
          <figcaption>
            <span>Held-out time series</span>
            <h4 id="factor-replica-timeseries-heading">Portfolio, passive replica, and SPY</h4>
            <p>{replica.holdout_start_date && replica.holdout_end_date ? `${shortDate(replica.holdout_start_date)} – ${shortDate(replica.holdout_end_date)}` : "Dates unavailable"} · Tracking error {percent.format(replica.diagnostics.holdout_tracking_error)} · Correlation {ratio.format(replica.diagnostics.holdout_correlation)}</p>
          </figcaption>
          <div aria-hidden="true">
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={points} margin={{ top: 16, right: 28, bottom: 4, left: 0 }}>
                <CartesianGrid stroke={GRID} vertical={false} />
                <XAxis dataKey="date" type="number" domain={["dataMin", "dataMax"]} tickFormatter={tickDate} tickLine={false} axisLine={false} minTickGap={42} />
                <YAxis tickFormatter={(value: number) => percent.format(value)} tickLine={false} axisLine={false} width={48} />
                <Tooltip labelFormatter={(value) => tickDate(Number(value))} formatter={(value) => percent.format(Number(value))} />
                <Legend align="left" verticalAlign="top" iconType="plainline" />
                <Line dataKey="Portfolio" stroke={PORTFOLIO} strokeWidth={2.3} dot={false} isAnimationActive={false} />
                <Line dataKey="Passive replica" stroke={REPLICA} strokeWidth={2.1} dot={false} isAnimationActive={false} />
                <Line dataKey="SPY" stroke={BENCHMARK} strokeWidth={1.6} strokeDasharray="5 4" dot={false} connectNulls isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </figure>
      </div>
    </section>
  );
}
