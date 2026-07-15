import type { ReactNode } from "react";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { dashboardFixture } from "../test/dashboardFixture";
import type { TearSheetMetric } from "../types";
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
    ReferenceArea: Empty,
    ReferenceLine: Empty,
    ResponsiveContainer: Container,
    Tooltip: Empty,
    XAxis: Empty,
    YAxis: Empty,
  };
});

afterEach(cleanup);

test("keeps the monthly Modified Dietz caveat compact instead of rendering an information box", () => {
  const data = dashboardFixture();
  data.daily_returns.available = false;
  data.tear_sheet.available = false;

  const { container } = render(<PerformancePage data={data} onUpload={vi.fn()} />);

  expect(container.querySelector(".model-callout--performance")).not.toBeInTheDocument();
  expect(container.querySelector(".performance-evidence-line")).toHaveTextContent(
    "Modified Dietz estimate · Synthetic monthly estimate.",
  );
});

test("renders the complete daily strategy tear sheet with explicit evidence gates", () => {
  const { container } = render(<PerformancePage data={dashboardFixture()} onUpload={vi.fn()} />);

  expect(screen.getByRole("region", { name: "Product goal" })).toHaveTextContent("Decide whether stock picking is outperforming a comparable passive benchmark");
  expect(screen.getByRole("heading", { level: 1, name: "Are you beating passive?" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Active versus passive decision summary" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Strategy and benchmark return comparison" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Key statistics" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Cumulative performance" })).toBeInTheDocument();
  expect(screen.getByText("The active case cannot be assessed yet.")).toBeInTheDocument();
  expect(screen.queryByText(/worth it/i)).not.toBeInTheDocument();
  expect(screen.getByRole("navigation", { name: "Tear sheet sections" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Drawdowns" })).toHaveAttribute("href", "#tear-sheet-drawdowns");
  expect(screen.getByText("Rolling 252-observation strategy return")).toBeInTheDocument();
  expect(screen.queryByText(/rolling year/i)).not.toBeInTheDocument();
  expect(screen.getAllByText("Daily Modified Dietz estimate").length).toBeGreaterThan(1);
  expect(container.querySelector(".model-callout--performance")).not.toBeInTheDocument();
  expect(container.querySelector(".tear-sheet-report-evidence")).toHaveTextContent("Daily Modified Dietz estimate");
  expect(container.querySelector(".tear-sheet-report-evidence")).toHaveTextContent("Benchmark comparison unavailable.");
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
  data.tear_sheet.comparison_available = true;
  data.tear_sheet.comparison_detail = "SPY is aligned to every reviewed strategy valuation date.";
  const sharpe = data.tear_sheet.metrics.find((metric) => metric.key === "sharpe");
  if (!sharpe) throw new Error("Sharpe fixture is missing");
  sharpe.value = 0.89;
  sharpe.status = "available";
  data.tear_sheet.metrics.push(
    { key: "benchmark_return", label: "Benchmark return", group: "relative", value: 0.08, format: "percent", status: "available", detail: data.benchmark.detail },
    { key: "active_return", label: "Active return", group: "relative", value: 0.019, format: "percent", status: "available", detail: "Full-period geometric edge." },
    { key: "alpha", label: "Alpha", group: "relative", value: 0.015, format: "percent", status: "available", detail: "Annualized alpha." },
    { key: "information_ratio", label: "Information ratio", group: "relative", value: 0.42, format: "ratio", status: "available", detail: "Active return per unit of tracking error." },
    { key: "beta", label: "Beta", group: "relative", value: 0.96, format: "ratio", status: "available", detail: "Sensitivity to SPY." },
  );
  data.tear_sheet.benchmark_metrics = [
    { key: "cumulative_return", label: "Cumulative return", group: "returns", value: 0.08, format: "percent", status: "available", detail: data.benchmark.detail },
    { key: "annualized_volatility", label: "Annualized volatility", group: "risk", value: 0.19, format: "percent", status: "available", detail: data.benchmark.detail },
    { key: "max_drawdown", label: "Maximum drawdown", group: "drawdown", value: -0.06, format: "percent", status: "available", detail: data.benchmark.detail },
    { key: "sharpe", label: "Sharpe ratio", group: "risk adjusted", value: 0.71, format: "ratio", status: "available", detail: data.benchmark.detail },
  ];
  data.tear_sheet.benchmark_trailing_returns = [
    { key: "one_month", label: "1 month", start_date: "2025-12-30", end_date: "2026-01-02", return_value: 0.08, observations: 3, annualized: false, status: "available", detail: "Available aligned interval." },
  ];
  data.tear_sheet.daily_points = data.tear_sheet.daily_points.map((point, index) => ({
    ...point,
    benchmark_cumulative_return: [0, 0.06, 0.05, 0.08][index],
    benchmark_drawdown: [0, 0, -0.0094, 0][index],
    active_daily_return: index === 0 ? null : [0, 0.04, -0.0088, -0.0115][index],
    cumulative_active_return: [0, 0.04, 0.0312, 0.0197][index],
    volatility_matched_cumulative_return: [0, 0.07, 0.06, 0.075][index],
    rolling_beta_126: index === 3 ? 1.1 : null,
    rolling_beta_252: index === 3 ? 1.05 : null,
    rolling_volatility_126: index === 3 ? 0.17 : null,
    benchmark_rolling_volatility_126: index === 3 ? 0.12 : null,
    rolling_sharpe_126: index === 3 ? 0.8 : null,
    benchmark_rolling_sharpe_126: index === 3 ? 0.6 : null,
  }));
  data.tear_sheet.monthly_comparisons = [
    { period_end: "2025-12-31", year: 2025, month: 12, strategy_return: 0.1, benchmark_return: 0.06, arithmetic_active_return: 0.04, geometric_active_return: 0.0377, multiplier: 1.67, outcome: "won", observations: 1, is_partial: true },
    { period_end: "2026-01-31", year: 2026, month: 1, strategy_return: -0.01, benchmark_return: 0.02, arithmetic_active_return: -0.03, geometric_active_return: -0.0294, multiplier: -0.5, outcome: "lost", observations: 2, is_partial: true },
  ];
  data.tear_sheet.annual_comparisons = [
    { period_end: "2025-12-31", year: 2025, month: null, strategy_return: 0.1, benchmark_return: 0.06, arithmetic_active_return: 0.04, geometric_active_return: 0.0377, multiplier: 1.67, outcome: "won", observations: 1, is_partial: true },
    { period_end: "2026-01-02", year: 2026, month: null, strategy_return: -0.01, benchmark_return: 0.02, arithmetic_active_return: -0.03, geometric_active_return: -0.0294, multiplier: -0.5, outcome: "lost", observations: 2, is_partial: true },
  ];
  data.tear_sheet.comparison_monthly_histogram = [
    { lower_bound: -0.05, upper_bound: 0, strategy_count: 1, benchmark_count: 0 },
    { lower_bound: 0, upper_bound: 0.15, strategy_count: 1, benchmark_count: 2 },
  ];

  const { container } = render(<PerformancePage data={data} onUpload={vi.fn()} />);

  expect(screen.getByText("SPY · tiingo")).toBeInTheDocument();
  expect(screen.getAllByText("S&P 500 ETF proxy (SPY)").length).toBeGreaterThan(0);
  expect(screen.getAllByText(/dividend- and split-adjusted closes/).length).toBeGreaterThan(0);
  expect(screen.getByRole("heading", { name: "Cumulative performance" })).toBeInTheDocument();
  expect(screen.getByText("Ahead of SPY by 1.9% over this interval.")).toBeInTheDocument();
  expect(screen.getByText("Performance evidence favors the active case.")).toBeInTheDocument();
  expect(screen.queryByText(/worth it/i)).not.toBeInTheDocument();
  expect(screen.getByText("Cumulative returns vs benchmark · log scaled")).toBeInTheDocument();
  expect(screen.getByText("Cumulative returns vs benchmark · volatility matched")).toBeInTheDocument();
  expect(screen.getAllByText("Rolling beta to benchmark").length).toBeGreaterThan(0);
  const keyStatistics = screen.getByRole("list", { name: "Key statistics versus SPY" });
  expect(within(keyStatistics).getByText("Return edge vs benchmark")).toBeInTheDocument();
  expect(within(keyStatistics).getByText("SPY: 0.71")).toBeInTheDocument();
  const supportingTable = screen.getByRole("table", { name: "Supporting performance diagnostics comparing SPY and Illustrative strategy" });
  expect(within(supportingTable).queryByText("Benchmark return")).not.toBeInTheDocument();
  const decisionSummary = container.querySelector(".tear-sheet-decision-summary");
  expect([...decisionSummary!.children].map((child) => child.className)).toEqual([
    "strategy-comparison-card",
    "key-statistics-card",
    "primary-performance-card",
    "effort-readout effort-readout--positive",
    "benchmark-context-card",
  ]);
  expect(screen.getByRole("table", { name: "End-of-year returns comparing SPY and Illustrative strategy" })).toBeInTheDocument();
  const activeHeatmap = screen.getByRole("table", { name: "Geometric active monthly returns by calendar year" });
  expect(within(activeHeatmap).getByLabelText("Jan 2026: -2.9% geometric active return, partial period")).toBeInTheDocument();
});

test("keeps the active-case treatment neutral when risk evidence is mixed and labels equal risk neutrally", () => {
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
  data.tear_sheet.comparison_available = true;
  data.tear_sheet.comparison_detail = "SPY is aligned to every reviewed strategy valuation date.";
  const sharpe = data.tear_sheet.metrics.find((metric) => metric.key === "sharpe");
  if (!sharpe) throw new Error("Sharpe fixture is missing");
  sharpe.value = 0.6;
  sharpe.status = "available";
  data.tear_sheet.metrics.push(
    { key: "active_return", label: "Active return", group: "relative", value: 0.02, format: "percent", status: "available", detail: "Full-period geometric edge." },
  );
  const benchmarkSharpe: TearSheetMetric = { key: "sharpe", label: "Sharpe ratio", group: "risk adjusted", value: 0.7, format: "ratio", status: "available", detail: data.benchmark.detail };
  const benchmarkDrawdown: TearSheetMetric = { key: "max_drawdown", label: "Maximum drawdown", group: "drawdown", value: -0.04, format: "percent", status: "available", detail: data.benchmark.detail };
  data.tear_sheet.benchmark_metrics = [
    { key: "cumulative_return", label: "Cumulative return", group: "returns", value: 0.08, format: "percent", status: "available", detail: data.benchmark.detail },
    benchmarkSharpe,
    benchmarkDrawdown,
    { key: "annualized_volatility", label: "Annualized volatility", group: "risk", value: 0.17, format: "percent", status: "available", detail: data.benchmark.detail },
  ];

  const { container, rerender } = render(<PerformancePage data={data} onUpload={vi.fn()} />);

  expect(container.querySelector(".comparison-verdict--positive")).toHaveTextContent("Ahead of SPY by 2%");
  expect(container.querySelector(".effort-readout--neutral")).toHaveTextContent("The return edge is positive, but the evidence is mixed.");
  expect(screen.getByText("Maximum drawdown matched the benchmark's.")).toBeInTheDocument();
  expect(screen.getByText("Annualized volatility matched the benchmark's.")).toBeInTheDocument();

  sharpe.value = 0.8;
  benchmarkDrawdown.value = -0.03;
  rerender(<PerformancePage data={data} onUpload={vi.fn()} />);

  expect(container.querySelector(".effort-readout--neutral")).toHaveTextContent("The return edge is positive, but the evidence is mixed.");
  expect(screen.getByText("Maximum drawdown was deeper than the benchmark's.")).toBeInTheDocument();
});

test("does not render comparison panels from raw benchmark availability alone", () => {
  const data = dashboardFixture();
  data.benchmark.available = true;
  data.benchmark.symbol = "SPY";
  data.benchmark.name = "S&P 500 ETF proxy";

  render(<PerformancePage data={data} onUpload={vi.fn()} />);

  expect(screen.getByRole("heading", { name: "Cumulative performance" })).toBeInTheDocument();
  expect(screen.getByText("Benchmark comparison is not ready.")).toBeInTheDocument();
  expect(screen.getAllByText("Benchmark comparison unavailable.").length).toBeGreaterThan(0);
  expect(screen.queryByText(/ahead of SPY/i)).not.toBeInTheDocument();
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
