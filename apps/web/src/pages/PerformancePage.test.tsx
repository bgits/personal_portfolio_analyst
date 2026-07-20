import type { ReactNode } from "react";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { dashboardFixture } from "../test/dashboardFixture";
import { PerformancePage } from "./PerformancePage";

const { chartRenderSpy } = vi.hoisted(() => ({ chartRenderSpy: vi.fn() }));

vi.mock("recharts", () => {
  const Container = ({ children }: { children?: ReactNode }) => {
    chartRenderSpy();
    return <div>{children}</div>;
  };
  const Empty = () => {
    chartRenderSpy();
    return null;
  };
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

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function mockMatchMedia(matches: boolean) {
  const listeners = new Set<(event: MediaQueryListEvent) => void>();
  const mediaQueryList = {
    matches,
    media: "(max-width: 1120px), print",
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn((_type: string, listener: (event: MediaQueryListEvent) => void) => listeners.add(listener)),
    removeEventListener: vi.fn((_type: string, listener: (event: MediaQueryListEvent) => void) => listeners.delete(listener)),
    dispatchEvent: vi.fn(() => true),
  } as unknown as MediaQueryList;
  vi.stubGlobal("matchMedia", vi.fn(() => mediaQueryList));
  return {
    setMatches(nextMatches: boolean) {
      Object.defineProperty(mediaQueryList, "matches", { configurable: true, value: nextMatches });
      const event = { matches: nextMatches, media: mediaQueryList.media } as MediaQueryListEvent;
      listeners.forEach((listener) => listener(event));
    },
  };
}

test("renders a held-out passive replica without calling residual return alpha", () => {
  const data = dashboardFixture();
  data.passive_replica = {
    ...data.passive_replica,
    available: true,
    gate: "ready",
    compilation_id: "replica-1",
    generated_at: "2026-07-15T14:00:00Z",
    as_of_date: "2026-07-10",
    evidence_status: "cash_flow_reviewed",
    factor_source_version: "ff5_momentum_fixture_v1",
    training_start_date: "2024-01-02",
    training_end_date: "2024-12-31",
    training_observations: 252,
    holdout_start_date: "2025-01-02",
    holdout_end_date: "2025-04-02",
    holdout_observations: 63,
    full_start_date: "2024-01-02",
    full_end_date: "2025-04-02",
    full_observations: 315,
    weights: [
      { symbol: "SPY", name: "SPY", category: "U.S. large-cap broad market", weight: 0.65, official_url: "https://example.com/spy" },
      { symbol: "IWM", name: "IWM", category: "U.S. small-cap broad market", weight: 0.35, official_url: "https://example.com/iwm" },
    ],
    factor_loadings: [
      { key: "market", label: "Market", portfolio_loading: 1.1, replica_loading: 1.02, difference: 0.08 },
      { key: "size", label: "Size", portfolio_loading: 0.25, replica_loading: 0.2, difference: 0.05 },
      { key: "investment", label: "Investment", portfolio_loading: -0.1, replica_loading: -0.08, difference: -0.02 },
    ],
    diagnostics: {
      training_tracking_error: 0.08,
      holdout_tracking_error: 0.09,
      holdout_correlation: 0.91,
      holdout_r_squared: 0.83,
      holdout_portfolio_return: 0.12,
      holdout_replica_return: 0.1,
      holdout_residual_return: 0.018,
      factor_loading_rmse: 0.06,
    },
    comparison_metrics: [
      { key: "cumulative_return", label: "Cumulative return", format: "percent", benchmark_value: 0.08, replica_value: 0.1, portfolio_value: 0.12, detail: "Identical holdout interval." },
      { key: "annualized_volatility", label: "Annualized volatility", format: "percent", benchmark_value: 0.11, replica_value: 0.14, portfolio_value: 0.16, detail: "Identical holdout interval." },
      { key: "maximum_drawdown", label: "Maximum drawdown", format: "percent", benchmark_value: -0.04, replica_value: -0.06, portfolio_value: -0.08, detail: "Identical holdout interval." },
      { key: "correlation_to_portfolio", label: "Correlation to portfolio", format: "ratio", benchmark_value: 0.78, replica_value: 0.91, portfolio_value: 1, detail: "Identical holdout interval." },
    ],
    points: [
      { observation_date: "2025-01-02", portfolio_cumulative_return: 0, replica_cumulative_return: 0, benchmark_cumulative_return: 0, portfolio_volatility_matched_to_replica_cumulative_return: 0 },
      { observation_date: "2025-04-02", portfolio_cumulative_return: 0.12, replica_cumulative_return: 0.1, benchmark_cumulative_return: 0.08, portfolio_volatility_matched_to_replica_cumulative_return: 0.1 },
    ],
    full_period_metrics: [
      { key: "cumulative_return", label: "Cumulative return", group: "return", value: 0.28, format: "percent", status: "available", detail: "Complete comparable path." },
      { key: "annualized_volatility", label: "Annualized volatility", group: "risk", value: 0.14, format: "percent", status: "available", detail: "Complete comparable path." },
      { key: "max_drawdown", label: "Maximum drawdown", group: "drawdown", value: -0.06, format: "percent", status: "available", detail: "Complete comparable path." },
    ],
    full_period_portfolio_metrics: [
      { key: "cumulative_return", label: "Cumulative return", group: "return", value: 0.32, format: "percent", status: "available", detail: "Complete comparable path." },
      { key: "annualized_volatility", label: "Annualized volatility", group: "risk", value: 0.16, format: "percent", status: "available", detail: "Complete comparable path." },
      { key: "max_drawdown", label: "Maximum drawdown", group: "drawdown", value: -0.08, format: "percent", status: "available", detail: "Complete comparable path." },
    ],
    full_period_benchmark_metrics: [
      { key: "cumulative_return", label: "Cumulative return", group: "return", value: 0.21, format: "percent", status: "available", detail: "Complete comparable path." },
      { key: "annualized_volatility", label: "Annualized volatility", group: "risk", value: 0.11, format: "percent", status: "available", detail: "Complete comparable path." },
      { key: "max_drawdown", label: "Maximum drawdown", group: "drawdown", value: -0.04, format: "percent", status: "available", detail: "Complete comparable path." },
    ],
    full_points: [
      { observation_date: "2024-01-02", portfolio_cumulative_return: 0, replica_cumulative_return: 0, benchmark_cumulative_return: 0, portfolio_volatility_matched_to_replica_cumulative_return: 0 },
      { observation_date: "2025-01-02", portfolio_cumulative_return: 0.18, replica_cumulative_return: 0.16, benchmark_cumulative_return: 0.12, portfolio_volatility_matched_to_replica_cumulative_return: 0.17 },
      { observation_date: "2025-04-02", portfolio_cumulative_return: 0.32, replica_cumulative_return: 0.28, benchmark_cumulative_return: 0.21, portfolio_volatility_matched_to_replica_cumulative_return: 0.29 },
    ],
  };

  render(<PerformancePage data={data} onUpload={vi.fn()} />);

  expect(screen.getByRole("link", { name: "Passive replica" })).toHaveAttribute("href", "#tear-sheet-replica");
  expect(screen.getByRole("heading", { name: /How much of the portfolio could a small passive mix reproduce/i })).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: /How close does passive get at the risk you choose/i })).not.toBeInTheDocument();
  expect(screen.getByText("Validated holdout")).toBeInTheDocument();
  expect(screen.getByText("Investment")).toBeInTheDocument();
  expect(screen.getByText("ff5_momentum_fixture_v1")).toBeInTheDocument();
  expect(screen.getByText("65%")).toBeInTheDocument();
  expect(screen.getAllByRole("button", { name: "Full history" }).length).toBeGreaterThan(0);
  const fullPeriodTable = screen.getByRole("table", { name: /Full-period key performance metrics comparing .* passive replica/i });
  expect(within(fullPeriodTable).getByText("Passive replica")).toBeInTheDocument();
  expect(within(fullPeriodTable).getByText("28%")).toBeInTheDocument();
  expect(screen.getByText(/passive replica is an in-sample backcast before Jan 2, 2025/i)).toBeInTheDocument();
  expect(screen.getAllByText(/Residual return/i).length).toBeGreaterThan(0);
  expect(screen.queryByRole("heading", { name: /alpha/i })).not.toBeInTheDocument();
  const heldOutTable = screen.getByRole("table", {
    name: "Held-out key statistics comparing SPY, passive replica, and Illustrative strategy",
  });
  expect(within(heldOutTable).getByText("Passive replica")).toBeInTheDocument();
  expect(within(heldOutTable).getByText("12%")).toBeInTheDocument();
  expect(screen.getByText(/These values are intentionally separate from the full-period statistics above/)).toBeInTheDocument();
});

test("keeps the monthly estimate caveat compact without exposing implementation jargon", () => {
  const data = dashboardFixture();
  data.daily_returns.available = false;
  data.tear_sheet.available = false;

  const { container } = render(<PerformancePage data={data} onUpload={vi.fn()} />);

  expect(container.querySelector(".model-callout--performance")).not.toBeInTheDocument();
  expect(container.querySelector(".performance-evidence-line")).toHaveTextContent(
    "Synthetic monthly estimate. Add complete daily portfolio values and cash flows for daily results.",
  );
  expect(screen.queryByText(/Modified Dietz/i)).not.toBeInTheDocument();
});

test("renders performance details with the complete metric rail beside the restored growth charts", () => {
  const { container } = render(<PerformancePage data={dashboardFixture()} onUpload={vi.fn()} />);

  expect(screen.getByRole("heading", { level: 1, name: "Performance details" })).toBeInTheDocument();
  expect(screen.queryByRole("region", { name: "Product goal" })).not.toBeInTheDocument();
  expect(screen.queryByRole("region", { name: "Active versus passive decision summary" })).not.toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Strategy and benchmark return comparison" })).not.toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Key statistics" })).not.toBeInTheDocument();
  expect(screen.queryByText(/worth it/i)).not.toBeInTheDocument();
  const sectionIndex = screen.getByRole("navigation", { name: "Performance report sections" });
  expect(within(sectionIndex).getByText("On this page")).toBeInTheDocument();
  expect(within(sectionIndex).getByRole("link", { name: "Overview" })).toHaveAttribute(
    "aria-current",
    "location",
  );
  expect(within(sectionIndex).queryByRole("tab")).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Drawdowns" })).toHaveAttribute("href", "#tear-sheet-drawdowns");
  expect(screen.getByRole("heading", { name: "Cumulative strategy return" })).toBeInTheDocument();
  expect(screen.getByText("Rolling 252-observation strategy return")).toBeInTheDocument();
  expect(screen.queryByText(/rolling year/i)).not.toBeInTheDocument();
  expect(screen.queryByText(/Modified Dietz/i)).not.toBeInTheDocument();
  expect(container.querySelector(".model-callout--performance")).not.toBeInTheDocument();
  expect(container.querySelector(".tear-sheet-report-header")).not.toBeInTheDocument();
  expect(container.querySelector("#tear-sheet-summary")).toHaveClass("strategy-tear-sheet");
  expect(screen.queryByText("Risk-free series not attached")).not.toBeInTheDocument();
  expect(screen.getByText("Risk-free rate assumption")).toBeInTheDocument();
  expect(screen.getByText("Fixed 4% annual risk-free assumption")).toBeInTheDocument();
  expect(screen.getAllByText(/assumption, not sourced market data/i).length).toBeGreaterThan(0);
  expect(screen.getAllByText("Target return not attached").length).toBeGreaterThan(0);
  expect(screen.getByText("Affects: Sortino ratio, Omega ratio, Rolling Sortino")).toBeInTheDocument();
  expect(screen.queryByText(/rolling_sharpe/)).not.toBeInTheDocument();
  expect(screen.getByText("Requires account value coverage on or before Jan 2, 2025.")).toBeInTheDocument();
  expect(screen.getByText("Ongoing")).toBeInTheDocument();
  expect(screen.getAllByText("Insufficient history").length).toBeGreaterThan(0);

  const heatmap = screen.getByRole("table", { name: "Monthly returns by calendar year" });
  expect(within(heatmap).getByLabelText("Jan 2026: -1%, partial period")).toBeInTheDocument();

  const growth = container.querySelector("#tear-sheet-growth");
  expect(growth?.querySelector(".tear-sheet-chart-block h3")).toHaveTextContent("Cumulative strategy return");
  const comparisonRail = screen.getByRole("complementary", { name: "Benchmark and strategy comparison tables" });
  expect(comparisonRail.firstElementChild).toHaveClass("comparison-rail-section--metrics");
  const metricTable = within(comparisonRail).getByRole("table", {
    name: "All strategy performance metrics for Illustrative strategy",
  });
  expect(metricTable).toBeVisible();
  expect(comparisonRail.querySelector("details")).not.toBeInTheDocument();
  expect(within(metricTable).getByText("Positive months")).toBeInTheDocument();
  expect(container.querySelector(".tear-sheet-supporting-catalog")).not.toBeInTheDocument();
  expect(container.querySelectorAll(".performance-metric-rail")).toHaveLength(1);
});

test("places the metric rail after cumulative performance in the narrow and print reading order", () => {
  mockMatchMedia(true);
  const { container } = render(<PerformancePage data={dashboardFixture()} onUpload={vi.fn()} />);

  const growth = container.querySelector("#tear-sheet-growth");
  if (!(growth instanceof HTMLElement)) throw new Error("Growth section is missing");
  const charts = growth.querySelectorAll(".tear-sheet-chart-block");
  const metricSection = growth.querySelector(".comparison-rail-section--metrics");
  if (!(metricSection instanceof HTMLElement)) throw new Error("Interleaved metric section is missing");

  expect(charts).toHaveLength(2);
  expect(charts[0].compareDocumentPosition(metricSection) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(metricSection.compareDocumentPosition(charts[1]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(within(metricSection).getByRole("table", {
    name: "All strategy performance metrics for Illustrative strategy",
  })).toBeInTheDocument();

  const comparisonRail = screen.getByRole("complementary", { name: "Benchmark and strategy comparison tables" });
  expect(comparisonRail.querySelector(".comparison-rail-section--metrics")).not.toBeInTheDocument();
});

test("preserves pinned metrics when the rail moves between desktop and narrow layouts", () => {
  const media = mockMatchMedia(false);
  const { container } = render(<PerformancePage data={dashboardFixture()} onUpload={vi.fn()} />);

  const search = screen.getByRole("combobox", { name: "Find metrics" });
  fireEvent.change(search, { target: { value: "sharpe" } });
  fireEvent.click(screen.getByRole("option", { name: /Sharpe ratio/ }));
  fireEvent.change(search, { target: { value: "maximum drawdown" } });
  fireEvent.click(screen.getByRole("option", { name: /Maximum drawdown/ }));
  fireEvent.keyDown(
    screen.getByRole("button", { name: /Reorder Maximum drawdown, position 2 of 2/ }),
    { key: "ArrowLeft" },
  );
  expect(screen.getByLabelText("Remove Sharpe ratio from view")).toBeInTheDocument();
  expect(screen.getByText(/Showing 2 of \d+ metrics/)).toBeInTheDocument();
  expect(container.querySelector(".tear-sheet-comparison-rail .metric-filter-chip")).toBeInTheDocument();
  expect(Array.from(container.querySelectorAll(".tear-sheet-comparison-rail .metric-filter-chip-label")).map((node) => node.textContent))
    .toEqual(["Maximum drawdown", "Sharpe ratio"]);

  act(() => media.setMatches(true));
  expect(Array.from(container.querySelectorAll("#tear-sheet-growth .metric-filter-chip-label")).map((node) => node.textContent))
    .toEqual(["Maximum drawdown", "Sharpe ratio"]);
  expect(screen.getByLabelText("Remove Sharpe ratio from view")).toBeInTheDocument();

  act(() => media.setMatches(false));
  expect(Array.from(container.querySelectorAll(".tear-sheet-comparison-rail .metric-filter-chip-label")).map((node) => node.textContent))
    .toEqual(["Maximum drawdown", "Sharpe ratio"]);
});

test("does not rerender the chart tree while customizing the metric view", () => {
  render(<PerformancePage data={dashboardFixture()} onUpload={vi.fn()} />);
  chartRenderSpy.mockClear();

  const search = screen.getByRole("combobox", { name: "Find metrics" });
  fireEvent.change(search, { target: { value: "sharpe" } });
  fireEvent.click(screen.getByRole("option", { name: /Sharpe ratio/ }));
  fireEvent.change(search, { target: { value: "maximum drawdown" } });
  fireEvent.click(screen.getByRole("option", { name: /Maximum drawdown/ }));
  fireEvent.keyDown(
    screen.getByRole("button", { name: /Reorder Maximum drawdown, position 2 of 2/ }),
    { key: "ArrowLeft" },
  );

  expect(chartRenderSpy).not.toHaveBeenCalled();
});

test("shows configured benchmark lineage without exposing the market-data vendor", () => {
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

  expect(screen.getAllByText("SPY").length).toBeGreaterThan(0);
  expect(screen.getAllByText("S&P 500 ETF proxy (SPY)").length).toBeGreaterThan(0);
  expect(screen.getAllByText(/dividend- and split-adjusted closes/).length).toBeGreaterThan(0);
  expect(container).not.toHaveTextContent(/tiingo/i);
  expect(screen.getByRole("heading", { level: 1, name: "Performance details" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Cumulative returns vs benchmark" })).toBeInTheDocument();
  expect(screen.queryByRole("region", { name: "Active versus passive decision summary" })).not.toBeInTheDocument();
  expect(screen.queryByText(/worth it/i)).not.toBeInTheDocument();
  expect(screen.getByText("Cumulative returns vs benchmark · log scaled")).toBeInTheDocument();
  expect(screen.getByText("Cumulative returns vs benchmark · volatility matched")).toBeInTheDocument();
  expect(screen.getAllByText("Rolling beta to benchmark").length).toBeGreaterThan(0);
  const growth = container.querySelector("#tear-sheet-growth");
  expect(growth?.querySelector(".tear-sheet-chart-block h3")).toHaveTextContent("Cumulative returns vs benchmark");
  const comparisonRail = screen.getByRole("complementary", { name: "Benchmark and strategy comparison tables" });
  expect(comparisonRail.firstElementChild).toHaveClass("comparison-rail-section--metrics");
  const metricTable = within(comparisonRail).getByRole("table", {
    name: "All performance metrics comparing SPY and Illustrative strategy",
  });
  expect(within(metricTable).queryByText("Benchmark return")).not.toBeInTheDocument();
  const sharpeRow = within(metricTable).getByRole("row", { name: /Sharpe ratio/ });
  expect(sharpeRow.querySelector("td[data-label='SPY']")).toHaveTextContent("0.71");
  expect(sharpeRow.querySelector("td[data-label='Illustrative strategy']")).toHaveTextContent("0.89");
  const activeReturnRow = within(metricTable).getByRole("rowheader", { name: /Full-period geometric edge/ }).closest("tr");
  if (!activeReturnRow) throw new Error("Active-return metric row is missing");
  expect(activeReturnRow.querySelector("td")).toHaveAttribute("colspan", "2");
  expect(activeReturnRow).toHaveTextContent("Strategy vs SPY");
  expect(comparisonRail.querySelector("details")).not.toBeInTheDocument();
  expect(container.querySelector(".tear-sheet-supporting-catalog")).not.toBeInTheDocument();
  expect(screen.getByRole("table", { name: "End-of-year returns comparing SPY and Illustrative strategy" })).toBeInTheDocument();
  const activeHeatmap = screen.getByRole("table", { name: "Geometric active monthly returns by calendar year" });
  expect(within(activeHeatmap).getByLabelText("Jan 2026: -2.9% geometric active return, partial period")).toBeInTheDocument();
});

test("updates the section index as the reader moves through the report", async () => {
  render(<PerformancePage data={dashboardFixture()} onUpload={vi.fn()} />);
  const overview = document.getElementById("performance-overview");
  const replica = document.getElementById("tear-sheet-replica");
  const growth = document.getElementById("tear-sheet-growth");
  if (!overview || !replica || !growth) throw new Error("Performance section targets are missing");
  const growthLink = screen.getByRole("link", { name: "Growth" });
  const navLinks = growthLink.parentElement;
  if (!navLinks) throw new Error("Performance section links are missing");
  const scrollTo = vi.fn();

  vi.spyOn(overview, "getBoundingClientRect").mockReturnValue(new DOMRect(0, -800, 100, 300));
  vi.spyOn(replica, "getBoundingClientRect").mockReturnValue(new DOMRect(0, -400, 100, 300));
  vi.spyOn(growth, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 19, 100, 900));
  vi.spyOn(navLinks, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 0, 200, 40));
  vi.spyOn(growthLink, "getBoundingClientRect").mockReturnValue(new DOMRect(240, 0, 70, 36));
  Object.defineProperty(navLinks, "scrollTo", { configurable: true, value: scrollTo });

  fireEvent.scroll(window);

  await vi.waitFor(() => expect(screen.getByRole("link", { name: "Growth" })).toHaveAttribute(
    "aria-current",
    "location",
  ));
  expect(screen.getByRole("link", { name: "Overview" })).not.toHaveAttribute("aria-current");
  expect(scrollTo).toHaveBeenCalledWith(expect.objectContaining({ behavior: "smooth" }));
});

test("preserves the reduced monthly estimate when reviewed daily evidence is unavailable", () => {
  const data = dashboardFixture();
  data.daily_returns.available = false;
  data.tear_sheet.available = false;

  render(<PerformancePage data={data} onUpload={vi.fn()} />);

  expect(screen.getByRole("heading", { level: 1, name: "Return evidence, clearly labeled" })).toBeInTheDocument();
  expect(screen.getByText("Monthly estimate")).toBeInTheDocument();
  expect(screen.queryByRole("navigation", { name: "Performance report sections" })).not.toBeInTheDocument();
});

test("blocks rejected daily evidence instead of rendering legacy performance values", () => {
  const data = dashboardFixture();
  data.tear_sheet.available = false;
  data.tear_sheet.detail = "The stored daily return points are incomplete or invalid for performance analysis.";
  const onUpload = vi.fn();

  render(<PerformancePage data={data} onUpload={onUpload} />);

  expect(screen.getByText("Performance report unavailable")).toBeInTheDocument();
  expect(screen.getByText(/stored daily return points are incomplete/)).toBeInTheDocument();
  expect(screen.queryByText("Cumulative return")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Re-import daily history" }));
  expect(onUpload).toHaveBeenCalledOnce();
});

test("preserves the setup action when no performance evidence is available", () => {
  const data = dashboardFixture();
  data.daily_returns.available = false;
  data.tear_sheet.available = false;
  data.performance.available = false;
  const onUpload = vi.fn();

  render(<PerformancePage data={data} onUpload={onUpload} />);
  fireEvent.click(screen.getByRole("button", { name: "Set up account" }));

  expect(onUpload).toHaveBeenCalledOnce();
  expect(screen.getByText("Daily performance unavailable")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Import the required files from your device." })).toBeInTheDocument();
  expect(screen.queryByText(/assistant|guided import/i)).not.toBeInTheDocument();
});

test("applies the inspectable chart range without hiding full diagnostics", () => {
  const onRangeChange = vi.fn();
  render(
    <PerformancePage
      data={dashboardFixture()}
      onUpload={vi.fn()}
      range="3y"
      onRangeChange={onRangeChange}
    />,
  );

  expect(screen.getByRole("status")).toHaveTextContent(/Growth charts show/);
  expect(screen.getByRole("status")).toHaveTextContent(/full evidence period/);
  expect(screen.getByRole("heading", { name: "Risk and efficiency through time" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Methodology" })).toBeInTheDocument();

  fireEvent.change(screen.getByRole("combobox", { name: "Performance date range" }), {
    target: { value: "5y" },
  });
  expect(onRangeChange).toHaveBeenCalledWith("5y");
});
