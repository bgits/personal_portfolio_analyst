import type { ReactNode } from "react";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { dashboardFixture } from "../test/dashboardFixture";
import { PerformancePage } from "./PerformancePage";

vi.mock("recharts", () => {
  const Container = ({ children }: { children?: ReactNode }) => <div>{children}</div>;
  const Empty = () => null;
  return {
    Area: Empty,
    AreaChart: Container,
    Bar: Container,
    BarChart: Container,
    CartesianGrid: Empty,
    Cell: Empty,
    Legend: Empty,
    Line: Empty,
    LineChart: Container,
    Pie: Container,
    PieChart: Container,
    ReferenceLine: Empty,
    ResponsiveContainer: Container,
    Tooltip: Empty,
    XAxis: Empty,
    YAxis: Empty,
  };
});

afterEach(cleanup);

test("renders the complete daily strategy tear sheet with explicit evidence gates", () => {
  render(<PerformancePage data={dashboardFixture()} onUpload={vi.fn()} />);

  expect(screen.getByRole("heading", { level: 1, name: "Strategy tear sheet" })).toBeInTheDocument();
  expect(screen.getByRole("navigation", { name: "Tear sheet sections" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Drawdowns" })).toHaveAttribute("href", "#tear-sheet-drawdowns");
  expect(screen.getAllByText("Rolling 252-observation return").length).toBeGreaterThan(0);
  expect(screen.queryByText(/rolling year/i)).not.toBeInTheDocument();
  expect(screen.getAllByText("Daily Modified Dietz estimate").length).toBeGreaterThan(1);
  expect(screen.queryByText("Risk-free series not attached")).not.toBeInTheDocument();
  expect(screen.getByText("Risk-free rate assumption")).toBeInTheDocument();
  expect(screen.getByText("Fixed 4% annual risk-free assumption")).toBeInTheDocument();
  expect(screen.getAllByText(/assumption, not sourced market data/i).length).toBeGreaterThan(0);
  expect(screen.getAllByText("Target return not attached")).toHaveLength(3);
  expect(screen.getByText("Affects: Sortino ratio, Omega ratio, Rolling Sortino")).toBeInTheDocument();
  expect(screen.queryByText(/rolling_sharpe/)).not.toBeInTheDocument();
  expect(screen.getByText("Requires account value coverage on or before Jan 2, 2025.")).toBeInTheDocument();
  expect(screen.getByText("Ongoing")).toBeInTheDocument();
  expect(screen.getAllByText("Insufficient history").length).toBeGreaterThan(0);

  const heatmap = screen.getByRole("table", { name: "Monthly returns by calendar year" });
  expect(within(heatmap).getByLabelText("Jan 2026: -1%, partial period")).toBeInTheDocument();
});

test("shows configured Tiingo benchmark lineage when aligned evidence is available", () => {
  const data = dashboardFixture();
  data.benchmark = {
    available: true,
    symbol: "SPY",
    name: "S&P 500 ETF proxy",
    provider: "tiingo",
    methodology: "Tiingo adjusted-close total-return proxy",
    detail: "SPY uses dividend- and split-adjusted closes from tiingo.",
    observations: 4,
    return_observations: 3,
    start_date: "2025-12-30",
    end_date: "2026-01-02",
    points: [],
  };
  const benchmarkGate = data.tear_sheet.gates.find((gate) => gate.key === "benchmark");
  if (!benchmarkGate) throw new Error("Benchmark gate fixture is missing");
  benchmarkGate.available = true;
  benchmarkGate.label = "S&P 500 ETF proxy (SPY)";
  benchmarkGate.detail = data.benchmark.detail;
  data.tear_sheet.metrics.push({
    key: "benchmark_return",
    label: "Benchmark return",
    group: "relative",
    value: 0.08,
    format: "percent",
    status: "available",
    detail: data.benchmark.detail,
  });

  render(<PerformancePage data={data} onUpload={vi.fn()} />);

  expect(screen.getByText("SPY · tiingo")).toBeInTheDocument();
  expect(screen.getByText("S&P 500 ETF proxy (SPY)")).toBeInTheDocument();
  expect(screen.getByText("Benchmark return")).toBeInTheDocument();
  expect(screen.getAllByText(/dividend- and split-adjusted closes/).length).toBeGreaterThan(0);
});

test("preserves the reduced monthly estimate when reviewed daily evidence is unavailable", () => {
  const data = dashboardFixture();
  data.daily_returns.available = false;
  data.tear_sheet.available = false;

  render(<PerformancePage data={data} onUpload={vi.fn()} />);

  expect(screen.getByRole("heading", { level: 1, name: "Return evidence, clearly labeled" })).toBeInTheDocument();
  expect(screen.getByText("Monthly estimate")).toBeInTheDocument();
  expect(screen.queryByRole("navigation", { name: "Tear sheet sections" })).not.toBeInTheDocument();
});

test("blocks rejected daily evidence instead of rendering legacy performance values", () => {
  const data = dashboardFixture();
  data.tear_sheet.available = false;
  data.tear_sheet.detail = "The stored daily return points are incomplete or invalid for tear-sheet analysis.";
  const onUpload = vi.fn();

  render(<PerformancePage data={data} onUpload={onUpload} />);

  expect(screen.getByText("Strategy tear sheet unavailable")).toBeInTheDocument();
  expect(screen.getByText(/stored daily return points are incomplete/)).toBeInTheDocument();
  expect(screen.queryByText("Cumulative return")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Re-import reviewed evidence" }));
  expect(onUpload).toHaveBeenCalledOnce();
});

test("preserves the setup action when no performance evidence is available", () => {
  const data = dashboardFixture();
  data.daily_returns.available = false;
  data.tear_sheet.available = false;
  data.performance.available = false;
  const onUpload = vi.fn();

  render(<PerformancePage data={data} onUpload={onUpload} />);
  fireEvent.click(screen.getByRole("button", { name: "Set up with Codex" }));

  expect(onUpload).toHaveBeenCalledOnce();
  expect(screen.getByText("Daily performance unavailable")).toBeInTheDocument();
});
