import { useState, type ReactNode } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { percent, shortDate, signedPercent } from "../../lib/format";
import { chartTheme } from "../../lib/chartTheme";
import type {
  TearSheetCalendarReturn,
  TearSheetCalendarComparison,
  TearSheetComparisonHistogramBin,
  TearSheetDailyPoint,
  TearSheetDrawdown,
  TearSheetHistogramBin,
  PassiveReplicaPoint,
} from "../../types";

const STRATEGY = chartTheme.strategy;
const BENCHMARK = chartTheme.benchmark;
const CLAY = chartTheme.danger;
const GRID = chartTheme.grid;
const ZERO = chartTheme.zero;
const DAY_MS = 86_400_000;

function dateValue(value: string): number {
  return new Date(`${value}T12:00:00`).getTime();
}

function exactChartDate(value: number): string {
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(new Date(value));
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

function ChartFigure({
  id,
  title,
  description,
  disclosure,
  children,
}: {
  id: string;
  title: string;
  description: string;
  disclosure?: string;
  children: ReactNode;
}) {
  return (
    <figure className="chart-figure" aria-labelledby={`${id}-title`} aria-describedby={`${id}-description`}>
      <div className="chart-frame tear-sheet-chart" aria-hidden="true">{children}</div>
      <figcaption>
        <span className="sr-only">
          <strong id={`${id}-title`}>{title}</strong>
          <span id={`${id}-description`}>{description}</span>
        </span>
        {disclosure && <span className="chart-disclosure">{disclosure}</span>}
      </figcaption>
    </figure>
  );
}

function EmptyChart({ message }: { message: string }) {
  return <div className="chart-empty">{message}</div>;
}

function ComparisonLegend() {
  return <Legend align="left" verticalAlign="top" iconType="plainline" wrapperStyle={{ fontSize: 12, paddingBottom: 12 }} />;
}

export function CumulativeReturnChart({
  points,
  methodology,
  strategyLabel,
  benchmarkLabel,
  replicaPoints,
}: {
  points: TearSheetDailyPoint[];
  methodology: string;
  strategyLabel: string;
  benchmarkLabel?: string;
  replicaPoints?: PassiveReplicaPoint[];
}) {
  if (!points.length) return <EmptyChart message="Cumulative return history is unavailable." />;
  const replicaByDate = new Map(replicaPoints?.map((point) => [point.observation_date, point]));
  const rows = points.map((point) => ({
    date: dateValue(point.valuation_date),
    strategy: point.cumulative_return,
    benchmark: point.benchmark_cumulative_return,
    replica: replicaByDate.get(point.valuation_date)?.replica_cumulative_return ?? null,
  }));
  const start = rows[0].date;
  const end = rows.at(-1)?.date ?? start;
  const latest = rows.at(-1);
  const hasBenchmark = Boolean(benchmarkLabel && rows.some((row) => row.benchmark != null));
  const hasReplica = rows.some((row) => row.replica != null);
  const latestReplica = [...rows].reverse().find((row) => row.replica != null)?.replica;
  const description = `${strategyLabel} ended at ${signedPercent.format(latest?.strategy ?? 0)}${hasBenchmark && latest?.benchmark != null ? `, ${benchmarkLabel} ended at ${signedPercent.format(latest.benchmark)}` : ""}${hasReplica && latestReplica != null ? `, and Replica index ended at ${signedPercent.format(latestReplica)}` : ""} from ${shortDate(points[0].valuation_date)} through ${shortDate(points.at(-1)?.valuation_date ?? points[0].valuation_date)}.`;

  return (
    <ChartFigure id="cumulative-return-chart" title="Cumulative returns" description={description} disclosure={methodology}>
      <ResponsiveContainer width="100%" height={330}>
        <LineChart data={rows} margin={{ top: 8, right: 18, bottom: 4, left: 2 }} syncId="performance-path">
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="date" type="number" scale="time" domain={["dataMin", "dataMax"]} tickFormatter={(value) => timeTick(Number(value), start, end)} minTickGap={44} axisLine={false} tickLine={false} />
          <YAxis tickFormatter={(value) => percent.format(Number(value))} axisLine={false} tickLine={false} width={54} />
          <Tooltip labelFormatter={(value) => exactChartDate(Number(value))} formatter={(value, name) => [percent.format(Number(value)), String(name)]} />
          <ReferenceLine y={0} stroke={ZERO} strokeDasharray="4 4" />
          {(hasBenchmark || hasReplica) && <ComparisonLegend />}
          {hasBenchmark && <Line type="linear" dataKey="benchmark" name={benchmarkLabel} stroke={BENCHMARK} strokeWidth={2} strokeDasharray="7 4" dot={false} />}
          {hasReplica && <Line type="linear" dataKey="replica" name="Replica index" stroke={CLAY} strokeWidth={2.2} dot={false} />}
          <Line type="linear" dataKey="strategy" name={strategyLabel} stroke={STRATEGY} strokeWidth={2.6} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}

export function LogWealthChart({
  points,
  methodology,
  strategyLabel,
  benchmarkLabel,
  replicaPoints,
}: {
  points: TearSheetDailyPoint[];
  methodology: string;
  strategyLabel: string;
  benchmarkLabel?: string;
  replicaPoints?: PassiveReplicaPoint[];
}) {
  if (!points.length) return <EmptyChart message="Log wealth history is unavailable." />;
  const replicaByDate = new Map(replicaPoints?.map((point) => [point.observation_date, point]));
  const rows = points.map((point) => ({
    date: dateValue(point.valuation_date),
    strategy: 1 + point.cumulative_return,
    benchmark: point.benchmark_cumulative_return == null ? null : 1 + point.benchmark_cumulative_return,
    replica: replicaByDate.has(point.valuation_date)
      ? 1 + (replicaByDate.get(point.valuation_date)?.replica_cumulative_return ?? 0)
      : null,
  }));
  const start = rows[0].date;
  const end = rows.at(-1)?.date ?? start;
  const hasBenchmark = Boolean(benchmarkLabel && rows.some((row) => row.benchmark != null));
  const hasReplica = rows.some((row) => row.replica != null);

  return (
    <ChartFigure id="log-wealth-chart" title="Cumulative log wealth" description={`Growth of one unit of capital on a true logarithmic wealth scale${hasReplica ? ", including the continuous Replica index path" : ""}.`} disclosure={`${methodology} The logarithmic axis is applied to wealth, equal to one plus cumulative return.`}>
      <ResponsiveContainer width="100%" height={290}>
        <LineChart data={rows} margin={{ top: 8, right: 18, bottom: 4, left: 2 }} syncId="performance-path">
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="date" type="number" scale="time" domain={["dataMin", "dataMax"]} tickFormatter={(value) => timeTick(Number(value), start, end)} minTickGap={44} axisLine={false} tickLine={false} />
          <YAxis scale="log" domain={["auto", "auto"]} tickFormatter={(value) => percent.format(Number(value) - 1)} axisLine={false} tickLine={false} width={54} />
          <Tooltip labelFormatter={(value) => exactChartDate(Number(value))} formatter={(value, name) => [percent.format(Number(value) - 1), String(name)]} />
          <ReferenceLine y={1} stroke={ZERO} strokeDasharray="4 4" />
          {(hasBenchmark || hasReplica) && <ComparisonLegend />}
          {hasBenchmark && <Line type="linear" dataKey="benchmark" name={benchmarkLabel} stroke={BENCHMARK} strokeWidth={2} strokeDasharray="7 4" dot={false} />}
          {hasReplica && <Line type="linear" dataKey="replica" name="Replica index" stroke={CLAY} strokeWidth={2.2} dot={false} />}
          <Line type="linear" dataKey="strategy" name={strategyLabel} stroke={STRATEGY} strokeWidth={2.4} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}

export function VolatilityMatchedReturnChart({
  points,
  methodology,
  strategyLabel,
  benchmarkLabel,
  benchmarkTargetLabel,
  replicaPoints,
}: {
  points: TearSheetDailyPoint[];
  methodology: string;
  strategyLabel: string;
  benchmarkLabel: string;
  benchmarkTargetLabel: string;
  replicaPoints?: PassiveReplicaPoint[];
}) {
  const [reference, setReference] = useState<"benchmark" | "replica">("benchmark");
  const replicaByDate = new Map(replicaPoints?.map((point) => [point.observation_date, point]));
  const replicaReferenceAvailable = Boolean(replicaPoints?.some(
    (point) => point.portfolio_volatility_matched_to_replica_cumulative_return != null,
  ));
  const selectedReference = reference === "replica" && replicaReferenceAvailable ? "replica" : "benchmark";
  const rows = points.map((point) => ({
    date: dateValue(point.valuation_date),
    strategy: selectedReference === "replica"
      ? replicaByDate.get(point.valuation_date)?.portfolio_volatility_matched_to_replica_cumulative_return ?? null
      : point.volatility_matched_cumulative_return,
    benchmark: point.benchmark_cumulative_return,
    replica: replicaByDate.get(point.valuation_date)?.replica_cumulative_return ?? null,
  }));
  if (!rows.some((row) => row.strategy != null && row.benchmark != null)) {
    return <EmptyChart message="Volatility-matched comparison requires a completely aligned benchmark and sufficient non-zero volatility." />;
  }
  const start = rows[0].date;
  const end = rows.at(-1)?.date ?? start;
  const selectedReferenceLabel = selectedReference === "replica" ? "Replica index" : benchmarkLabel;
  const selectedReferenceShortLabel = selectedReference === "replica" ? "Replica index" : benchmarkTargetLabel;

  return (
    <>
      {replicaReferenceAvailable && (
        <div className="volatility-reference-control">
          <span>Match portfolio volatility to</span>
          <div role="group" aria-label="Volatility match reference">
            <button type="button" aria-pressed={selectedReference === "benchmark"} onClick={() => setReference("benchmark")}>{benchmarkTargetLabel}</button>
            <button type="button" aria-pressed={selectedReference === "replica"} onClick={() => setReference("replica")}>Replica index</button>
          </div>
        </div>
      )}
      <ChartFigure id="volatility-matched-chart" title="Volatility-matched cumulative returns" description={`${strategyLabel} returns scaled to ${selectedReferenceLabel} realized volatility and compounded beside unchanged ${benchmarkLabel} and Replica index paths.`} disclosure={`${methodology} Portfolio return intervals are scaled to ${selectedReferenceShortLabel} realized sample volatility before compounding; both reference paths remain unchanged.`}>
        <ResponsiveContainer width="100%" height={290}>
          <LineChart data={rows} margin={{ top: 8, right: 18, bottom: 4, left: 2 }} syncId="performance-path">
            <CartesianGrid vertical={false} stroke={GRID} />
            <XAxis dataKey="date" type="number" scale="time" domain={["dataMin", "dataMax"]} tickFormatter={(value) => timeTick(Number(value), start, end)} minTickGap={44} axisLine={false} tickLine={false} />
            <YAxis tickFormatter={(value) => percent.format(Number(value))} axisLine={false} tickLine={false} width={54} />
            <Tooltip labelFormatter={(value) => exactChartDate(Number(value))} formatter={(value, name) => [percent.format(Number(value)), String(name)]} />
            <ReferenceLine y={0} stroke={ZERO} strokeDasharray="4 4" />
            <ComparisonLegend />
            <Line type="linear" dataKey="benchmark" name={benchmarkLabel} stroke={BENCHMARK} strokeWidth={2} strokeDasharray="7 4" dot={false} />
            {replicaReferenceAvailable && <Line type="linear" dataKey="replica" name="Replica index" stroke={CLAY} strokeWidth={2.2} dot={false} />}
            <Line type="linear" dataKey="strategy" name={`${strategyLabel} · matched to ${selectedReferenceShortLabel}`} stroke={STRATEGY} strokeWidth={2.4} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </ChartFigure>
    </>
  );
}

export function AnnualComparisonChart({
  comparisons,
  methodology,
  strategyLabel,
  benchmarkLabel,
}: {
  comparisons: TearSheetCalendarComparison[];
  methodology: string;
  strategyLabel: string;
  benchmarkLabel: string;
}) {
  if (!comparisons.length) return <EmptyChart message="Calendar-year comparison is unavailable." />;
  const rows = comparisons.map((item) => ({
    label: `${item.year}${item.is_partial ? "*" : ""}`,
    strategy: item.strategy_return,
    benchmark: item.benchmark_return,
  }));

  return (
    <ChartFigure id="annual-comparison-chart" title="End-of-year returns versus benchmark" description={`Paired calendar-year returns for ${comparisons.length} periods; an asterisk marks a partial calendar year.`} disclosure={methodology}>
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={rows} margin={{ top: 8, right: 16, bottom: 4, left: 2 }} barGap={2}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="label" axisLine={false} tickLine={false} minTickGap={20} />
          <YAxis tickFormatter={(value) => percent.format(Number(value))} axisLine={false} tickLine={false} width={54} />
          <Tooltip formatter={(value, name) => [percent.format(Number(value)), String(name)]} />
          <ReferenceLine y={0} stroke={ZERO} />
          <ComparisonLegend />
          <Bar dataKey="benchmark" name={benchmarkLabel} fill={BENCHMARK} maxBarSize={28} />
          <Bar dataKey="strategy" name={strategyLabel} fill={STRATEGY} maxBarSize={28} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}

export function ComparisonMonthlyHistogramChart({
  bins,
  methodology,
  strategyLabel,
  benchmarkLabel,
}: {
  bins: TearSheetComparisonHistogramBin[];
  methodology: string;
  strategyLabel: string;
  benchmarkLabel: string;
}) {
  if (!bins.length) return <EmptyChart message="Comparative monthly return distribution is unavailable." />;
  const rows = bins.map((bin) => ({
    range: `${signedPercent.format(bin.lower_bound)} to ${signedPercent.format(bin.upper_bound)}`,
    shortRange: signedPercent.format(bin.lower_bound),
    strategy: bin.strategy_count,
    benchmark: bin.benchmark_count,
  }));

  return (
    <ChartFigure id="comparison-monthly-histogram" title="Distribution of monthly returns" description="Strategy and benchmark monthly observations counted in identical return bins." disclosure={`${methodology} Counts use shared backend-defined bins.`}>
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={rows} margin={{ top: 8, right: 16, bottom: 4, left: 2 }} barGap={-8}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="shortRange" axisLine={false} tickLine={false} minTickGap={24} />
          <YAxis allowDecimals={false} axisLine={false} tickLine={false} width={38} />
          <Tooltip labelFormatter={(_, payload) => payload[0]?.payload.range ?? ""} formatter={(value, name) => [Number(value), String(name)]} />
          <ComparisonLegend />
          <Bar dataKey="benchmark" name={benchmarkLabel} fill={BENCHMARK} fillOpacity={0.24} stroke={BENCHMARK} strokeWidth={1.2} maxBarSize={44} />
          <Bar dataKey="strategy" name={strategyLabel} fill={STRATEGY} fillOpacity={0.62} stroke={STRATEGY} strokeWidth={1.2} maxBarSize={44} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}

export function AnnualReturnChart({
  returns,
  methodology,
}: {
  returns: TearSheetCalendarReturn[];
  methodology: string;
}) {
  if (!returns.length) return <EmptyChart message="Calendar-year returns are unavailable." />;
  const rows = returns.map((item) => ({
    label: `${item.year}${item.is_partial ? "*" : ""}`,
    value: item.return_value,
  }));
  return (
    <ChartFigure id="annual-return-chart" title="Calendar-year returns" description={`Strategy calendar-year returns for ${returns.length} periods; an asterisk marks a partial calendar year.`} disclosure={methodology}>
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={rows} margin={{ top: 8, right: 16, bottom: 4, left: 2 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="label" axisLine={false} tickLine={false} minTickGap={20} />
          <YAxis tickFormatter={(value) => percent.format(Number(value))} axisLine={false} tickLine={false} width={54} />
          <Tooltip formatter={(value) => [percent.format(Number(value)), "Calendar return"]} />
          <ReferenceLine y={0} stroke={ZERO} />
          <Bar dataKey="value" name="Strategy" fill={STRATEGY} maxBarSize={42} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}

export function MonthlyHistogramChart({
  bins,
  methodology,
}: {
  bins: TearSheetHistogramBin[];
  methodology: string;
}) {
  if (!bins.length) return <EmptyChart message="Monthly return distribution is unavailable." />;
  const rows = bins.map((bin) => ({
    range: `${signedPercent.format(bin.lower_bound)} to ${signedPercent.format(bin.upper_bound)}`,
    shortRange: signedPercent.format(bin.lower_bound),
    count: bin.count,
  }));
  return (
    <ChartFigure id="monthly-histogram-chart" title="Monthly return distribution" description="Strategy monthly observations counted in backend-defined return bins." disclosure={methodology}>
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={rows} margin={{ top: 8, right: 16, bottom: 4, left: 2 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="shortRange" axisLine={false} tickLine={false} minTickGap={24} />
          <YAxis allowDecimals={false} axisLine={false} tickLine={false} width={38} />
          <Tooltip labelFormatter={(_, payload) => payload[0]?.payload.range ?? ""} formatter={(value) => [Number(value), "Months"]} />
          <Bar dataKey="count" name="Strategy" fill={STRATEGY} maxBarSize={44} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}

export function RollingReturnChart({
  points,
  methodology,
  strategyLabel,
}: {
  points: TearSheetDailyPoint[];
  methodology: string;
  strategyLabel: string;
}) {
  const rows = points.flatMap((point) => point.rolling_return_252 == null ? [] : [{
    date: dateValue(point.valuation_date),
    value: point.rolling_return_252,
  }]);
  if (!rows.length) return <EmptyChart message="Rolling 252-observation return needs more history." />;
  const start = rows[0].date;
  const end = rows.at(-1)?.date ?? start;
  return (
    <ChartFigure id="rolling-return-chart" title="Rolling 252-observation return" description="Compounded strategy return over each overlapping 252-return window." disclosure={methodology}>
      <ResponsiveContainer width="100%" height={265}>
        <LineChart data={rows} margin={{ top: 8, right: 18, bottom: 4, left: 2 }} syncId="performance-path">
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="date" type="number" scale="time" domain={["dataMin", "dataMax"]} tickFormatter={(value) => timeTick(Number(value), start, end)} minTickGap={44} axisLine={false} tickLine={false} />
          <YAxis tickFormatter={(value) => percent.format(Number(value))} axisLine={false} tickLine={false} width={54} />
          <Tooltip labelFormatter={(value) => exactChartDate(Number(value))} formatter={(value) => [percent.format(Number(value)), strategyLabel]} />
          <ReferenceLine y={0} stroke={ZERO} strokeDasharray="4 4" />
          <Line type="linear" dataKey="value" name={strategyLabel} stroke={STRATEGY} strokeWidth={2.1} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}

export function ActiveReturnChart({ points, methodology }: { points: TearSheetDailyPoint[]; methodology: string }) {
  const rows = points.flatMap((point) => point.cumulative_active_return == null ? [] : [{
    date: dateValue(point.valuation_date),
    value: point.cumulative_active_return,
  }]);
  if (!rows.length) return <EmptyChart message="Active-return history requires a completely aligned benchmark." />;
  const start = rows[0].date;
  const end = rows.at(-1)?.date ?? start;

  return (
    <ChartFigure id="active-return-chart" title="Cumulative arithmetic active returns" description="Cumulative sum of aligned daily strategy return minus benchmark return differences." disclosure={`${methodology} This diagnostic sums arithmetic daily differences; it is distinct from geometric active return.`}>
      <ResponsiveContainer width="100%" height={260}>
        <AreaChart data={rows} margin={{ top: 8, right: 18, bottom: 4, left: 2 }} syncId="performance-path">
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="date" type="number" scale="time" domain={["dataMin", "dataMax"]} tickFormatter={(value) => timeTick(Number(value), start, end)} minTickGap={44} axisLine={false} tickLine={false} />
          <YAxis tickFormatter={(value) => percent.format(Number(value))} axisLine={false} tickLine={false} width={54} />
          <Tooltip labelFormatter={(value) => exactChartDate(Number(value))} formatter={(value) => [percent.format(Number(value)), "Cumulative arithmetic active return"]} />
          <ReferenceLine y={0} stroke={ZERO} strokeDasharray="4 4" />
          <Area type="linear" dataKey="value" name="Cumulative arithmetic active return" stroke={STRATEGY} strokeWidth={1.8} fill={chartTheme.strategySoft} />
        </AreaChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}

type RollingRow = { date: number; strategy: number | null; benchmark: number | null };

function RollingPairChart({
  id,
  title,
  description,
  rows,
  strategyLabel,
  benchmarkLabel,
  methodology,
  valueKind,
  reference,
  benchmarkStroke = BENCHMARK,
  benchmarkStrokeDasharray = "7 4",
}: {
  id: string;
  title: string;
  description: string;
  rows: RollingRow[];
  strategyLabel: string;
  benchmarkLabel?: string;
  methodology: string;
  valueKind: "percent" | "ratio";
  reference?: number;
  benchmarkStroke?: string;
  benchmarkStrokeDasharray?: string;
}) {
  if (!rows.some((row) => row.strategy != null || row.benchmark != null)) {
    return <EmptyChart message={`${title} needs more aligned return history.`} />;
  }
  const start = rows[0].date;
  const end = rows.at(-1)?.date ?? start;
  const valueFormatter = (value: number) => valueKind === "percent" ? percent.format(value) : value.toFixed(2);
  const hasBenchmark = Boolean(benchmarkLabel && rows.some((row) => row.benchmark != null));

  return (
    <ChartFigure id={id} title={title} description={description} disclosure={methodology}>
      <ResponsiveContainer width="100%" height={265}>
        <LineChart data={rows} margin={{ top: 8, right: 18, bottom: 4, left: 2 }} syncId="performance-path">
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="date" type="number" scale="time" domain={["dataMin", "dataMax"]} tickFormatter={(value) => timeTick(Number(value), start, end)} minTickGap={44} axisLine={false} tickLine={false} />
          <YAxis tickFormatter={(value) => valueFormatter(Number(value))} axisLine={false} tickLine={false} width={54} />
          <Tooltip labelFormatter={(value) => exactChartDate(Number(value))} formatter={(value, name) => [valueFormatter(Number(value)), String(name)]} />
          <ReferenceLine y={0} stroke={ZERO} strokeDasharray="4 4" />
          {reference != null && <ReferenceLine y={reference} stroke={CLAY} strokeDasharray="5 5" />}
          {hasBenchmark && <ComparisonLegend />}
          {hasBenchmark && <Line type="linear" dataKey="benchmark" name={benchmarkLabel} stroke={benchmarkStroke} strokeWidth={1.8} strokeDasharray={benchmarkStrokeDasharray} dot={false} connectNulls={false} />}
          <Line type="linear" dataKey="strategy" name={strategyLabel} stroke={STRATEGY} strokeWidth={2.1} dot={false} connectNulls={false} />
        </LineChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}

export function RollingBetaChart({
  points,
  methodology,
}: {
  points: TearSheetDailyPoint[];
  methodology: string;
}) {
  const rows = points.map((point) => ({
    date: dateValue(point.valuation_date),
    strategy: point.rolling_beta_126,
    benchmark: point.rolling_beta_252,
  }));
  return (
    <RollingPairChart
      id="rolling-beta-chart"
      title="Rolling beta to benchmark"
      description="Portfolio beta over overlapping 126- and 252-observation aligned windows."
      rows={rows}
      strategyLabel="126 observations"
      benchmarkLabel="252 observations"
      methodology={methodology}
      valueKind="ratio"
      reference={1}
      benchmarkStroke={STRATEGY}
      benchmarkStrokeDasharray="5 4"
    />
  );
}

export function RollingVolatilityChart({
  points,
  methodology,
  strategyLabel,
  benchmarkLabel,
}: {
  points: TearSheetDailyPoint[];
  methodology: string;
  strategyLabel: string;
  benchmarkLabel?: string;
}) {
  const rows = points.map((point) => ({
    date: dateValue(point.valuation_date),
    strategy: point.rolling_volatility_126,
    benchmark: point.benchmark_rolling_volatility_126,
  }));
  return <RollingPairChart id="rolling-volatility-chart" title="Rolling volatility (126 observations)" description="Annualized sample volatility over identical overlapping 126-observation windows." rows={rows} strategyLabel={strategyLabel} benchmarkLabel={benchmarkLabel} methodology={methodology} valueKind="percent" />;
}

export function RollingSharpeChart({
  points,
  methodology,
  strategyLabel,
  benchmarkLabel,
}: {
  points: TearSheetDailyPoint[];
  methodology: string;
  strategyLabel: string;
  benchmarkLabel?: string;
}) {
  const rows = points.map((point) => ({
    date: dateValue(point.valuation_date),
    strategy: point.rolling_sharpe_126,
    benchmark: point.benchmark_rolling_sharpe_126,
  }));
  return <RollingPairChart id="rolling-sharpe-chart" title="Rolling Sharpe (126 observations)" description="Annualized Sharpe over identical overlapping 126-observation windows using the disclosed fixed risk-free assumption." rows={rows} strategyLabel={strategyLabel} benchmarkLabel={benchmarkLabel} methodology={methodology} valueKind="ratio" />;
}

export function DrawdownPeriodsChart({
  points,
  drawdowns,
  methodology,
  strategyLabel,
}: {
  points: TearSheetDailyPoint[];
  drawdowns: TearSheetDrawdown[];
  methodology: string;
  strategyLabel: string;
}) {
  if (!points.length) return <EmptyChart message="Drawdown-period history is unavailable." />;
  const rows = points.map((point) => ({ date: dateValue(point.valuation_date), value: point.cumulative_return }));
  const start = rows[0].date;
  const end = rows.at(-1)?.date ?? start;

  return (
    <ChartFigure id="drawdown-periods-chart" title="Worst five drawdown periods" description="Cumulative strategy return with the five deepest drawdown episodes shaded from prior peak through recovery or series end." disclosure={methodology}>
      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={rows} margin={{ top: 8, right: 18, bottom: 4, left: 2 }} syncId="performance-path">
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="date" type="number" scale="time" domain={["dataMin", "dataMax"]} tickFormatter={(value) => timeTick(Number(value), start, end)} minTickGap={44} axisLine={false} tickLine={false} />
          <YAxis tickFormatter={(value) => percent.format(Number(value))} axisLine={false} tickLine={false} width={54} />
          <Tooltip labelFormatter={(value) => exactChartDate(Number(value))} formatter={(value) => [percent.format(Number(value)), strategyLabel]} />
          <ReferenceLine y={0} stroke={ZERO} strokeDasharray="4 4" />
          {drawdowns.slice(0, 5).map((drawdown) => (
            <ReferenceArea key={`${drawdown.started}-${drawdown.trough}`} x1={dateValue(drawdown.started)} x2={dateValue(drawdown.recovered ?? points.at(-1)?.valuation_date ?? drawdown.trough)} fill={CLAY} fillOpacity={0.12} strokeOpacity={0} />
          ))}
          <Line type="linear" dataKey="value" name={strategyLabel} stroke={STRATEGY} strokeWidth={2.2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}

export function UnderwaterChart({
  points,
  methodology,
  strategyLabel,
}: {
  points: TearSheetDailyPoint[];
  methodology: string;
  strategyLabel: string;
}) {
  if (!points.length) return <EmptyChart message="Drawdown history is unavailable." />;
  const rows = points.map((point) => ({
    date: dateValue(point.valuation_date),
    strategy: point.drawdown,
  }));
  const start = rows[0].date;
  const end = rows.at(-1)?.date ?? start;
  const deepest = Math.min(...rows.map((point) => point.strategy));

  return (
    <ChartFigure id="underwater-chart" title="Underwater drawdown" description={`Drawdown from prior peak across ${points.length} observations; ${strategyLabel}'s deepest observed drawdown was ${percent.format(deepest)}.`} disclosure={methodology}>
      <ResponsiveContainer width="100%" height={280}>
        <AreaChart data={rows} margin={{ top: 8, right: 18, bottom: 4, left: 2 }} syncId="performance-path">
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="date" type="number" scale="time" domain={["dataMin", "dataMax"]} tickFormatter={(value) => timeTick(Number(value), start, end)} minTickGap={44} axisLine={false} tickLine={false} />
          <YAxis tickFormatter={(value) => percent.format(Number(value))} axisLine={false} tickLine={false} width={54} />
          <Tooltip labelFormatter={(value) => exactChartDate(Number(value))} formatter={(value, name) => [percent.format(Number(value)), String(name)]} />
          <ReferenceLine y={0} stroke={ZERO} />
          <Area type="linear" dataKey="strategy" name={strategyLabel} stroke={CLAY} strokeWidth={2} fill={chartTheme.dangerSoft} />
        </AreaChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}
