import type { ReactNode } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { percent, shortDate, signedPercent } from "../../lib/format";
import type {
  TearSheetCalendarReturn,
  TearSheetDailyPoint,
  TearSheetHistogramBin,
} from "../../types";

const TEAL = "#0d766e";
const CLAY = "#a65b50";
const GRID = "#ded9ce";
const ZERO = "#8a8277";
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

export function CumulativeReturnChart({
  points,
  methodology,
  benchmarkLabel,
}: {
  points: TearSheetDailyPoint[];
  methodology: string;
  benchmarkLabel?: string;
}) {
  if (!points.length) return <EmptyChart message="Cumulative return history is unavailable." />;
  const rows = points.map((point) => ({
    date: dateValue(point.valuation_date),
    value: point.cumulative_return,
    benchmark: point.benchmark_cumulative_return,
  }));
  const start = rows[0].date;
  const end = rows.at(-1)?.date ?? start;
  const latest = rows.at(-1)?.value ?? 0;
  const description = `Cumulative return from ${shortDate(points[0].valuation_date)} to ${shortDate(points.at(-1)?.valuation_date ?? points[0].valuation_date)}, ending at ${signedPercent.format(latest)}.`;

  return (
    <ChartFigure id="cumulative-return-chart" title="Cumulative return" description={description} disclosure={methodology}>
      <ResponsiveContainer width="100%" height={360}>
        <LineChart data={rows} margin={{ top: 8, right: 18, bottom: 4, left: 2 }} syncId="performance-path">
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis
            dataKey="date"
            type="number"
            scale="time"
            domain={["dataMin", "dataMax"]}
            tickFormatter={(value) => timeTick(Number(value), start, end)}
            minTickGap={44}
            axisLine={false}
            tickLine={false}
          />
          <YAxis tickFormatter={(value) => percent.format(Number(value))} axisLine={false} tickLine={false} width={54} />
          <Tooltip
            labelFormatter={(value) => exactChartDate(Number(value))}
            formatter={(value, name) => [percent.format(Number(value)), String(name)]}
          />
          <ReferenceLine y={0} stroke={ZERO} strokeDasharray="4 4" />
          <Line type="linear" dataKey="value" name="Cumulative return" stroke={TEAL} strokeWidth={2.6} dot={false} />
          {benchmarkLabel && (
            <Line
              type="linear"
              dataKey="benchmark"
              name={benchmarkLabel}
              stroke={ZERO}
              strokeWidth={2}
              strokeDasharray="6 5"
              dot={false}
            />
          )}
        </LineChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}

export function UnderwaterChart({ points, methodology }: { points: TearSheetDailyPoint[]; methodology: string }) {
  if (!points.length) return <EmptyChart message="Drawdown history is unavailable." />;
  const rows = points.map((point) => ({
    date: dateValue(point.valuation_date),
    value: point.drawdown,
  }));
  const start = rows[0].date;
  const end = rows.at(-1)?.date ?? start;
  const deepest = Math.min(...rows.map((point) => point.value));
  const description = `Drawdown from prior peak across ${points.length} observations. Deepest observed drawdown was ${percent.format(deepest)}.`;

  return (
    <ChartFigure id="underwater-chart" title="Underwater drawdown" description={description} disclosure={methodology}>
      <ResponsiveContainer width="100%" height={310}>
        <AreaChart data={rows} margin={{ top: 8, right: 18, bottom: 4, left: 2 }} syncId="performance-path">
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis
            dataKey="date"
            type="number"
            scale="time"
            domain={["dataMin", "dataMax"]}
            tickFormatter={(value) => timeTick(Number(value), start, end)}
            minTickGap={44}
            axisLine={false}
            tickLine={false}
          />
          <YAxis tickFormatter={(value) => percent.format(Number(value))} axisLine={false} tickLine={false} width={54} />
          <Tooltip
            labelFormatter={(value) => exactChartDate(Number(value))}
            formatter={(value) => [percent.format(Number(value)), "Drawdown"]}
          />
          <ReferenceLine y={0} stroke={ZERO} />
          <Area type="linear" dataKey="value" name="Drawdown" stroke={CLAY} strokeWidth={2} fill="#efd7d1" />
        </AreaChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}

export function RollingMetricChart({
  points,
  field,
  title,
  description,
  methodology,
  id,
}: {
  points: TearSheetDailyPoint[];
  field: "rolling_return_252" | "rolling_volatility_63";
  title: string;
  description: string;
  methodology: string;
  id: string;
}) {
  const rows = points.flatMap((point) => {
    const value = point[field];
    return value == null ? [] : [{ date: dateValue(point.valuation_date), value }];
  });
  if (!rows.length) return <EmptyChart message={`${title} needs more return history.`} />;
  const start = rows[0].date;
  const end = rows.at(-1)?.date ?? start;

  return (
    <ChartFigure id={id} title={title} description={description} disclosure={methodology}>
      <ResponsiveContainer width="100%" height={285}>
        <LineChart data={rows} margin={{ top: 8, right: 18, bottom: 4, left: 2 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis
            dataKey="date"
            type="number"
            scale="time"
            domain={["dataMin", "dataMax"]}
            tickFormatter={(value) => timeTick(Number(value), start, end)}
            minTickGap={44}
            axisLine={false}
            tickLine={false}
          />
          <YAxis tickFormatter={(value) => percent.format(Number(value))} axisLine={false} tickLine={false} width={54} />
          <Tooltip
            labelFormatter={(value) => exactChartDate(Number(value))}
            formatter={(value) => [percent.format(Number(value)), title]}
          />
          {field === "rolling_return_252" && <ReferenceLine y={0} stroke={ZERO} strokeDasharray="4 4" />}
          <Line type="linear" dataKey="value" name={title} stroke={TEAL} strokeWidth={2.2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}

export function AnnualReturnChart({ returns, methodology }: { returns: TearSheetCalendarReturn[]; methodology: string }) {
  if (!returns.length) return <EmptyChart message="Calendar-year returns are unavailable." />;
  const rows = returns.map((item) => ({
    label: `${item.year}${item.is_partial ? "*" : ""}`,
    value: item.return_value,
    partial: item.is_partial,
  }));
  const description = `Calendar-year returns for ${returns.length} periods. An asterisk marks a partial calendar year.`;

  return (
    <ChartFigure id="annual-return-chart" title="Calendar-year returns" description={description} disclosure={methodology}>
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={rows} margin={{ top: 8, right: 16, bottom: 4, left: 2 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="label" axisLine={false} tickLine={false} minTickGap={20} />
          <YAxis tickFormatter={(value) => percent.format(Number(value))} axisLine={false} tickLine={false} width={54} />
          <Tooltip formatter={(value) => [percent.format(Number(value)), "Calendar return"]} />
          <ReferenceLine y={0} stroke={ZERO} />
          <Bar dataKey="value" name="Calendar return" radius={[4, 4, 0, 0]} maxBarSize={42}>
            {rows.map((row) => (
              <Cell
                key={row.label}
                fill={row.value < 0 ? CLAY : TEAL}
                fillOpacity={row.partial ? 0.55 : 1}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}

export function MonthlyHistogramChart({ bins, methodology }: { bins: TearSheetHistogramBin[]; methodology: string }) {
  if (!bins.length) return <EmptyChart message="Monthly return distribution is unavailable." />;
  const rows = bins.map((bin) => ({
    range: `${signedPercent.format(bin.lower_bound)} to ${signedPercent.format(bin.upper_bound)}`,
    shortRange: signedPercent.format(bin.lower_bound),
    count: bin.count,
  }));
  const description = `Distribution of monthly returns across ${rows.reduce((total, row) => total + row.count, 0)} observations.`;

  return (
    <ChartFigure id="monthly-histogram-chart" title="Monthly return distribution" description={description} disclosure={methodology}>
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={rows} margin={{ top: 8, right: 16, bottom: 4, left: 2 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="shortRange" axisLine={false} tickLine={false} minTickGap={24} />
          <YAxis allowDecimals={false} axisLine={false} tickLine={false} width={38} />
          <Tooltip labelFormatter={(_, payload) => payload[0]?.payload.range ?? ""} formatter={(value) => [Number(value), "Months"]} />
          <Bar dataKey="count" name="Months" fill={TEAL} radius={[4, 4, 0, 0]} maxBarSize={44} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFigure>
  );
}
