import { CircleAlert, ExternalLink } from "lucide-react";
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
import { percent, ratio, shortDate, signedPercent } from "../../lib/format";
import type { DashboardData } from "../../types";

const PORTFOLIO = "#0d766e";
const REPLICA = "#a65b50";
const BENCHMARK = "#d4a72c";
const GRID = "#ded9ce";

function timeValue(value: string): number {
  return new Date(`${value}T12:00:00`).getTime();
}

function timeLabel(value: number): string {
  return new Intl.DateTimeFormat("en-US", { month: "short", year: "2-digit" }).format(new Date(value));
}

export function PassiveReplicaComparison({ data }: { data: DashboardData }) {
  const replica = data.passive_replica;
  const diagnostics = replica.diagnostics;

  if (!replica.available || !diagnostics) {
    return (
      <section className="passive-replica-comparison passive-replica-comparison--unavailable" id="tear-sheet-replica" aria-labelledby="passive-replica-heading">
        <div className="section-heading">
          <div>
            <span>Passive comparison</span>
            <h2 id="passive-replica-heading">No validated passive replica yet</h2>
            <p>Build one from Factors after reviewed daily evidence is available. The result will remain separate from the configured broad-market benchmark.</p>
          </div>
        </div>
        <div className="passive-replica-boundary">
          <CircleAlert size={17} aria-hidden="true" />
          <p>{replica.detail}</p>
        </div>
      </section>
    );
  }

  const chartPoints = replica.points.map((point) => ({
    date: timeValue(point.observation_date),
    Portfolio: point.portfolio_cumulative_return,
    "Passive replica": point.replica_cumulative_return,
    "SPY benchmark": point.benchmark_cumulative_return,
  }));
  const maxLoadingDifference = Math.max(
    0.25,
    ...replica.factor_loadings.map((loading) => Math.abs(loading.difference)),
  );

  return (
    <section className="passive-replica-comparison" id="tear-sheet-replica" aria-labelledby="passive-replica-heading">
      <div className="section-heading passive-replica-comparison__heading">
        <div>
          <span>Historical factor-loading replica</span>
          <h2 id="passive-replica-heading">How much of the portfolio could a small passive mix reproduce?</h2>
          <p>Weights were selected on the training interval, frozen, and evaluated only on the later holdout interval.</p>
        </div>
        <span className="passive-replica-comparison__status">Validated holdout</span>
      </div>

      <dl className="passive-replica-metrics" aria-label="Passive replica holdout diagnostics">
        <div><dt>Tracking error</dt><dd>{percent.format(diagnostics.holdout_tracking_error)}</dd><small>Annualized holdout</small></div>
        <div><dt>Correlation</dt><dd>{ratio.format(diagnostics.holdout_correlation)}</dd><small>Daily holdout returns</small></div>
        <div><dt>R-squared</dt><dd>{percent.format(diagnostics.holdout_r_squared)}</dd><small>Descriptive fit</small></div>
        <div><dt>Residual return</dt><dd>{signedPercent.format(diagnostics.holdout_residual_return)}</dd><small>Portfolio minus replica wealth</small></div>
      </dl>

      <div className="passive-replica-comparison__grid">
        <div className="passive-replica-primary">
          <figure className="passive-replica-chart" aria-labelledby="passive-replica-chart-title">
            <figcaption>
              <span>Holdout path</span>
              <h3 id="passive-replica-chart-title">Portfolio, frozen replica, and broad benchmark</h3>
              <p>{replica.holdout_start_date && replica.holdout_end_date ? `${shortDate(replica.holdout_start_date)} – ${shortDate(replica.holdout_end_date)} · ${replica.holdout_observations} observations` : "Holdout interval unavailable"}</p>
            </figcaption>
            <div aria-hidden="true">
              <ResponsiveContainer width="100%" height={330}>
                <LineChart data={chartPoints} margin={{ top: 18, right: 18, bottom: 6, left: 4 }}>
                  <CartesianGrid stroke={GRID} vertical={false} />
                  <XAxis dataKey="date" type="number" domain={["dataMin", "dataMax"]} tickFormatter={timeLabel} tickLine={false} axisLine={false} minTickGap={42} />
                  <YAxis tickFormatter={(value: number) => percent.format(value)} tickLine={false} axisLine={false} width={54} />
                  <Tooltip labelFormatter={(value) => timeLabel(Number(value))} formatter={(value) => percent.format(Number(value))} />
                  <Legend align="left" verticalAlign="top" iconType="plainline" />
                  <Line dataKey="Portfolio" stroke={PORTFOLIO} strokeWidth={2.4} dot={false} isAnimationActive={false} />
                  <Line dataKey="Passive replica" stroke={REPLICA} strokeWidth={2.1} dot={false} isAnimationActive={false} />
                  <Line dataKey="SPY benchmark" stroke={BENCHMARK} strokeWidth={1.6} strokeDasharray="5 4" dot={false} connectNulls isAnimationActive={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </figure>

          <section className="passive-replica-loadings" aria-labelledby="passive-replica-loadings-heading">
            <div><span>Factor fit</span><h3 id="passive-replica-loadings-heading">Training-interval loading differences</h3><p>Public factor regressions use identical observations for the portfolio and every proxy.</p></div>
            <div className="passive-replica-loading-head" aria-hidden="true"><span>Factor</span><span>Portfolio</span><span>Replica</span><span>Difference</span></div>
            {replica.factor_loadings.map((loading) => (
              <div className="passive-replica-loading" key={loading.key}>
                <strong>{loading.label}</strong>
                <span>{ratio.format(loading.portfolio_loading)}</span>
                <span>{ratio.format(loading.replica_loading)}</span>
                <span className="passive-replica-loading__difference">
                  <i style={{ width: `${Math.abs(loading.difference) / maxLoadingDifference * 100}%` }} />
                  <b>{loading.difference >= 0 ? "+" : ""}{ratio.format(loading.difference)}</b>
                </span>
              </div>
            ))}
          </section>
        </div>

        <aside className="passive-replica-weights" aria-labelledby="passive-replica-weights-heading">
          <div><span>Frozen mix</span><h3 id="passive-replica-weights-heading">Selected index proxies</h3><p>{replica.weights.length} of {data.passive_replica_catalog.length} eligible proxies · long-only · 5% minimum selected weight</p></div>
          {replica.weights.map((weight) => (
            <a href={weight.official_url} target="_blank" rel="noreferrer" key={weight.symbol}>
              <span><b>{weight.symbol}</b><small>{weight.category}</small></span>
              <i><em style={{ width: percent.format(weight.weight) }} /></i>
              <strong>{percent.format(weight.weight)}</strong>
              <ExternalLink size={13} aria-hidden="true" />
            </a>
          ))}
          <dl>
            <div><dt>Training interval</dt><dd>{replica.training_start_date && replica.training_end_date ? `${shortDate(replica.training_start_date)} – ${shortDate(replica.training_end_date)}` : "Unavailable"}</dd></div>
            <div><dt>Training observations</dt><dd>{replica.training_observations}</dd></div>
            <div><dt>Factor-loading RMSE</dt><dd>{ratio.format(diagnostics.factor_loading_rmse)}</dd></div>
            <div><dt>Factor source</dt><dd>{replica.factor_source_version ?? "Unavailable"}</dd></div>
            <div><dt>Model formula</dt><dd>{replica.formula_version}</dd></div>
            <div><dt>Catalog version</dt><dd>{replica.catalog_version}</dd></div>
          </dl>
        </aside>
      </div>

      <div className="passive-replica-disclosure">
        <CircleAlert size={17} aria-hidden="true" />
        <p><strong>Research comparison, not an investment recommendation.</strong> ETF adjusted returns proxy standard index exposures but do not create an investable custom index. Residual return is a historical geometric difference, not alpha or expected outperformance. No fees, spreads, taxes, lots, or trades are modeled.</p>
      </div>
    </section>
  );
}
