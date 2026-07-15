import type { ReactNode } from "react";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { PassiveReplicaPoint, TearSheetDailyPoint } from "../../types";
import {
  CumulativeReturnChart,
  LogWealthChart,
  VolatilityMatchedReturnChart,
} from "./TearSheetCharts";

vi.mock("recharts", () => {
  const Container = ({ children }: { children?: ReactNode }) => <div>{children}</div>;
  const Empty = () => null;
  const Line = ({ name }: { name?: string }) => <i data-series-name={name} />;
  return {
    Area: Empty,
    AreaChart: Container,
    Bar: Empty,
    BarChart: Container,
    CartesianGrid: Empty,
    Legend: Empty,
    Line,
    LineChart: Container,
    ReferenceArea: Empty,
    ReferenceLine: Empty,
    ResponsiveContainer: Container,
    Tooltip: Empty,
    XAxis: Empty,
    YAxis: Empty,
  };
});

afterEach(cleanup);

const dailyPoints: TearSheetDailyPoint[] = [
  {
    valuation_date: "2025-01-02",
    cumulative_return: 0,
    drawdown: 0,
    benchmark_cumulative_return: 0,
    benchmark_drawdown: 0,
    active_daily_return: null,
    cumulative_active_return: 0,
    volatility_matched_cumulative_return: 0,
    rolling_beta_126: null,
    rolling_beta_252: null,
    rolling_return_252: null,
    rolling_volatility_63: null,
    rolling_volatility_126: null,
    benchmark_rolling_volatility_126: null,
    rolling_sharpe_126: null,
    benchmark_rolling_sharpe_126: null,
  },
  {
    valuation_date: "2025-01-03",
    cumulative_return: 0.02,
    drawdown: 0,
    benchmark_cumulative_return: 0.01,
    benchmark_drawdown: 0,
    active_daily_return: 0.01,
    cumulative_active_return: 0.01,
    volatility_matched_cumulative_return: 0.012,
    rolling_beta_126: null,
    rolling_beta_252: null,
    rolling_return_252: null,
    rolling_volatility_63: null,
    rolling_volatility_126: null,
    benchmark_rolling_volatility_126: null,
    rolling_sharpe_126: null,
    benchmark_rolling_sharpe_126: null,
  },
  {
    valuation_date: "2025-01-06",
    cumulative_return: 0.03,
    drawdown: 0,
    benchmark_cumulative_return: 0.015,
    benchmark_drawdown: 0,
    active_daily_return: 0.005,
    cumulative_active_return: 0.015,
    volatility_matched_cumulative_return: 0.018,
    rolling_beta_126: null,
    rolling_beta_252: null,
    rolling_return_252: null,
    rolling_volatility_63: null,
    rolling_volatility_126: null,
    benchmark_rolling_volatility_126: null,
    rolling_sharpe_126: null,
    benchmark_rolling_sharpe_126: null,
  },
];

const replicaPoints: PassiveReplicaPoint[] = [
  { observation_date: "2025-01-02", portfolio_cumulative_return: 0, replica_cumulative_return: 0, benchmark_cumulative_return: 0, portfolio_volatility_matched_to_replica_cumulative_return: 0 },
  { observation_date: "2025-01-03", portfolio_cumulative_return: 0.02, replica_cumulative_return: 0.018, benchmark_cumulative_return: 0.01, portfolio_volatility_matched_to_replica_cumulative_return: 0.019 },
  { observation_date: "2025-01-06", portfolio_cumulative_return: 0.03, replica_cumulative_return: 0.026, benchmark_cumulative_return: 0.015, portfolio_volatility_matched_to_replica_cumulative_return: 0.028 },
];

test("adds one continuous Replica index series to cumulative and log-wealth charts", () => {
  const { container } = render(
    <>
      <CumulativeReturnChart points={dailyPoints} methodology="Reviewed daily series" strategyLabel="Joint" benchmarkLabel="S&P 500 ETF proxy (SPY)" replicaPoints={replicaPoints} />
      <LogWealthChart points={dailyPoints} methodology="Reviewed daily series" strategyLabel="Joint" benchmarkLabel="S&P 500 ETF proxy (SPY)" replicaPoints={replicaPoints} />
    </>,
  );

  expect(container.querySelectorAll('[data-series-name="Replica index"]')).toHaveLength(2);
  expect(screen.getByText(/including the continuous Replica index path/i)).toBeInTheDocument();
});

test("lets the user match portfolio volatility to SPY or the Replica index", () => {
  const { container } = render(
    <VolatilityMatchedReturnChart
      points={dailyPoints}
      methodology="Reviewed daily series"
      strategyLabel="Joint"
      benchmarkLabel="S&P 500 ETF proxy (SPY)"
      benchmarkTargetLabel="S&P 500 (SPY)"
      replicaPoints={replicaPoints}
    />,
  );

  const spy = screen.getByRole("button", { name: "S&P 500 (SPY)" });
  const replica = screen.getByRole("button", { name: "Replica index" });
  expect(spy).toHaveAttribute("aria-pressed", "true");
  expect(container.querySelector('[data-series-name="Joint · matched to S&P 500 (SPY)"]')).toBeInTheDocument();
  expect(container.querySelector('[data-series-name="Replica index"]')).toBeInTheDocument();

  fireEvent.click(replica);

  expect(replica).toHaveAttribute("aria-pressed", "true");
  expect(container.querySelector('[data-series-name="Joint · matched to Replica index"]')).toBeInTheDocument();
  expect(screen.getByText(/scaled to Replica index realized volatility/i)).toBeInTheDocument();
});
