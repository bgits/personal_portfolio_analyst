import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { currency, percent } from "../lib/format";
import { chartTheme } from "../lib/chartTheme";
import type { DashboardData, OptimizationResult } from "../types";

const COLORS = chartTheme.allocation;

export function AllocationChart({ data }: { data: DashboardData }) {
  return (
    <div className="chart-frame chart-frame--allocation" aria-label="Allocation by security type">
      <ResponsiveContainer width="100%" height={280}>
        <PieChart>
          <Pie data={data.allocation} dataKey="value" nameKey="label" innerRadius={72} outerRadius={108} paddingAngle={2}>
            {data.allocation.map((slice, index) => (
              <Cell key={slice.label} fill={COLORS[index % COLORS.length]} />
            ))}
          </Pie>
          <Tooltip formatter={(value) => currency.format(Number(value))} />
          <Legend iconType="circle" formatter={(value) => <span className="legend-label">{value}</span>} />
        </PieChart>
      </ResponsiveContainer>
      <div className="donut-center">
        <strong>{data.allocation.length}</strong>
        <span>asset groups</span>
      </div>
    </div>
  );
}

export function ConcentrationChart({ data }: { data: DashboardData }) {
  const rows = data.holdings.slice(0, 8).map((holding) => ({
    symbol: holding.symbol,
    capital: holding.weight,
  }));
  return (
    <div className="chart-frame" aria-label="Largest position weights">
      <ResponsiveContainer width="100%" height={290}>
        <BarChart data={rows} layout="vertical" margin={{ left: 0, right: 24 }}>
          <CartesianGrid horizontal={false} stroke={chartTheme.grid} />
          <XAxis type="number" tickFormatter={(value) => percent.format(value)} axisLine={false} tickLine={false} />
          <YAxis dataKey="symbol" type="category" width={58} axisLine={false} tickLine={false} />
          <Tooltip formatter={(value) => percent.format(Number(value))} cursor={{ fill: chartTheme.cursor }} />
          <Bar dataKey="capital" fill={chartTheme.strategy} radius={[0, 5, 5, 0]} barSize={18} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function CapitalVsRiskChart({ data }: { data: DashboardData }) {
  const rows = data.holdings
    .filter(
      (holding) =>
        holding.modeled_capital_share != null && holding.risk_contribution != null,
    )
    .sort((a, b) => (b.risk_contribution ?? 0) - (a.risk_contribution ?? 0))
    .slice(0, 10)
    .map((holding) => ({
      symbol: holding.symbol,
      capital: holding.modeled_capital_share,
      risk: holding.risk_contribution,
    }));
  const chartHeight = Math.max(330, rows.length * 44);
  const domainMinimum = Math.min(
    0,
    ...rows.flatMap((row) => [row.capital ?? 0, row.risk ?? 0]),
  );
  return (
    <div
      className="chart-frame chart-frame--capital-risk"
      role="img"
      aria-label="Comparison of modeled capital share and modeled variance share for the ten largest risk contributors"
    >
      <ResponsiveContainer width="100%" height={chartHeight}>
        <BarChart data={rows} layout="vertical" margin={{ left: 0, right: 28, top: 10 }}>
          <CartesianGrid horizontal={false} stroke={chartTheme.grid} />
          <XAxis type="number" domain={[domainMinimum, "auto"]} tickFormatter={(value) => percent.format(value)} axisLine={false} tickLine={false} />
          <YAxis dataKey="symbol" type="category" width={58} axisLine={false} tickLine={false} />
          <Tooltip formatter={(value) => percent.format(Number(value))} cursor={{ fill: chartTheme.cursor }} />
          <Legend iconType="circle" />
          <Bar name="Share of modeled capital" dataKey="capital" fill={chartTheme.neutral} radius={[0, 4, 4, 0]} barSize={10} />
          <Bar name="Share of modeled variance" dataKey="risk" fill={chartTheme.strategy} radius={[0, 4, 4, 0]} barSize={10} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function OptimizationChart({ optimization }: { optimization: OptimizationResult }) {
  const rows = optimization.target_weights
    .slice()
    .sort((a, b) => b.current_weight - a.current_weight)
    .slice(0, 10);
  return (
    <div className="chart-frame" aria-label={`${optimization.label} comparison`}>
      <ResponsiveContainer width="100%" height={340}>
        <BarChart data={rows} margin={{ left: 0, right: 12 }}>
          <CartesianGrid vertical={false} stroke={chartTheme.grid} />
          <XAxis dataKey="symbol" axisLine={false} tickLine={false} />
          <YAxis tickFormatter={(value) => percent.format(value)} axisLine={false} tickLine={false} />
          <Tooltip formatter={(value) => percent.format(Number(value))} cursor={{ fill: chartTheme.cursor }} />
          <Legend iconType="circle" />
          <Bar name="Current" dataKey="current_weight" fill={chartTheme.neutral} radius={[4, 4, 0, 0]} />
          <Bar name="Transition" dataKey="target_weight" fill={chartTheme.strategy} radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function PerformanceChart({ data }: { data: DashboardData }) {
  const rows = data.performance.points.map((point) => ({
    date: new Date(`${point.period_end}T12:00:00`).toLocaleDateString("en-US", { month: "short", year: "2-digit" }),
    portfolio: point.cumulative_return,
    benchmark: point.benchmark_cumulative_return,
  }));
  return (
    <div className="chart-frame" aria-label="Estimated cumulative performance">
      <ResponsiveContainer width="100%" height={360}>
        <LineChart data={rows} margin={{ left: 0, right: 24 }}>
          <CartesianGrid vertical={false} stroke={chartTheme.grid} />
          <XAxis dataKey="date" axisLine={false} tickLine={false} />
          <YAxis tickFormatter={(value) => percent.format(value)} axisLine={false} tickLine={false} />
          <Tooltip formatter={(value) => percent.format(Number(value))} />
          <Legend iconType="circle" />
          <Line name="Portfolio estimate" type="monotone" dataKey="portfolio" stroke={chartTheme.strategy} strokeWidth={3} dot={false} />
          <Line name="Benchmark" type="monotone" dataKey="benchmark" stroke={chartTheme.benchmark} strokeWidth={2} strokeDasharray="5 5" dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function DailyPerformanceChart({ data }: { data: DashboardData }) {
  const start = data.daily_returns.start_date ? new Date(`${data.daily_returns.start_date}T12:00:00`) : null;
  const end = data.daily_returns.end_date ? new Date(`${data.daily_returns.end_date}T12:00:00`) : null;
  const shortRange = Boolean(start && end && end.getTime() - start.getTime() <= 120 * 86_400_000);
  const rows = data.daily_returns.points.map((point) => ({
    date: new Date(`${point.valuation_date}T12:00:00`).toLocaleDateString("en-US", {
      month: "short",
      ...(shortRange ? { day: "numeric" } : { year: "2-digit" }),
    }),
    portfolio: point.cumulative_return,
    evidence: point.evidence_status,
  }));
  return (
    <div className="chart-frame" aria-label="Cash-flow-adjusted cumulative daily performance">
      <ResponsiveContainer width="100%" height={360}>
        <LineChart data={rows} margin={{ left: 0, right: 24 }}>
          <CartesianGrid vertical={false} stroke={chartTheme.grid} />
          <XAxis dataKey="date" axisLine={false} tickLine={false} minTickGap={36} />
          <YAxis tickFormatter={(value) => percent.format(value)} axisLine={false} tickLine={false} />
          <Tooltip formatter={(value) => percent.format(Number(value))} />
          <Line
            name="Portfolio"
            type="monotone"
            dataKey="portfolio"
            stroke={chartTheme.strategy}
            strokeWidth={3}
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
