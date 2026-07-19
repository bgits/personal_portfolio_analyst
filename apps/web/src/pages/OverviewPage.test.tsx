import type { ReactNode } from "react";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { dashboardFixture } from "../test/dashboardFixture";
import type { TearSheetMetric } from "../types";
import { OverviewPage } from "./OverviewPage";

vi.mock("recharts", () => {
  const Container = ({ children }: { children?: ReactNode }) => <div>{children}</div>;
  const Empty = () => null;
  return {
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

function expectBefore(first: Element, second: Element) {
  expect(first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
}

test("opens with the active-versus-passive decision before the separate portfolio snapshot", () => {
  const { container } = render(
    <OverviewPage data={dashboardFixture()} onSelect={vi.fn()} onUpload={vi.fn()} />,
  );

  const decisionHeading = screen.getByRole("heading", { level: 1, name: "Are you beating passive?" });
  const decisionSummary = screen.getByRole("region", { name: "Active versus passive decision summary" });
  const snapshotHeading = screen.getByRole("heading", { level: 2, name: "Illustrative strategy" });
  const portfolioSummary = screen.getByRole("region", { name: "Portfolio summary" });

  expect(screen.queryByRole("region", { name: "Product goal" })).not.toBeInTheDocument();
  expect(container.querySelector(".tear-sheet-report-header")).not.toBeInTheDocument();
  expect(screen.getByText("Current portfolio snapshot")).toBeInTheDocument();
  expect(container.querySelector(".dashboard-decision-gate")).not.toBeInTheDocument();
  expectBefore(decisionHeading, decisionSummary);
  expectBefore(decisionSummary, snapshotHeading);
  expectBefore(snapshotHeading, portfolioSummary);
  expect(screen.queryByRole("region", { name: "Analysis availability" })).not.toBeInTheDocument();
});

test("keeps the decision heading first and offers setup or re-import when evidence is unavailable", () => {
  const data = dashboardFixture();
  data.daily_returns.available = false;
  data.tear_sheet.available = false;
  const onUpload = vi.fn();
  const { rerender } = render(
    <OverviewPage data={data} onSelect={vi.fn()} onUpload={onUpload} />,
  );

  expect(screen.getByRole("heading", { level: 1, name: "Are you beating passive?" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Active versus passive evidence status" })).toHaveTextContent(
    "Complete daily portfolio values and cash flows are required before comparing with passive.",
  );
  expect(screen.queryByRole("region", { name: "Active versus passive decision summary" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Set up account" }));
  expect(onUpload).toHaveBeenCalledOnce();

  data.daily_returns.available = true;
  data.tear_sheet.detail = "The stored daily return points did not pass validation.";
  rerender(<OverviewPage data={data} onSelect={vi.fn()} onUpload={onUpload} />);

  expect(screen.getByRole("region", { name: "Active versus passive evidence status" })).toHaveTextContent(
    "The daily history did not pass the performance checks.",
  );
  fireEvent.click(screen.getByRole("button", { name: "Re-import daily history" }));
  expect(onUpload).toHaveBeenCalledTimes(2);
});

test("does not infer an ahead-or-behind verdict from raw benchmark availability", () => {
  const data = dashboardFixture();
  data.benchmark.available = true;
  data.benchmark.symbol = "SPY";
  data.benchmark.name = "S&P 500 ETF proxy";
  data.tear_sheet.comparison_available = false;
  data.tear_sheet.metrics.push({
    key: "active_return",
    label: "Active return",
    group: "relative",
    value: 0.25,
    format: "percent",
    status: "available",
    detail: "This value must remain gated until the full comparison is aligned.",
  });

  const { container } = render(<OverviewPage data={data} onSelect={vi.fn()} onUpload={vi.fn()} />);

  expect(screen.getByText("Benchmark comparison is not ready.")).toBeInTheDocument();
  expect(container.querySelector(".comparison-methodology-note")).not.toBeInTheDocument();
  expect(screen.queryByText(/^Ahead of /)).not.toBeInTheDocument();
  expect(screen.queryByText(/^Behind /)).not.toBeInTheDocument();
  expect(screen.getByText("The active case cannot be assessed yet.")).toBeInTheDocument();
  const returnEdge = screen.getByText("Return edge vs benchmark").closest(".key-stat-row");
  if (!(returnEdge instanceof HTMLElement)) throw new Error("Return-edge statistic row was not rendered.");
  expect(within(returnEdge).queryByText("25%")).not.toBeInTheDocument();
  expect(returnEdge).toHaveTextContent("Aligned benchmark unavailable");
});

test("keeps the active-case readout qualified when paired risk evidence changes", () => {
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
  const strategySharpe = data.tear_sheet.metrics.find((metric) => metric.key === "sharpe");
  if (!strategySharpe) throw new Error("Sharpe fixture is missing");
  strategySharpe.value = 0.8;
  strategySharpe.status = "available";
  data.tear_sheet.metrics.push({
    key: "active_return",
    label: "Active return",
    group: "relative",
    value: 0.02,
    format: "percent",
    status: "available",
    detail: "Full-period geometric edge.",
  });
  const benchmarkDrawdown: TearSheetMetric = {
    key: "max_drawdown",
    label: "Maximum drawdown",
    group: "drawdown",
    value: -0.05,
    format: "percent",
    status: "available",
    detail: data.benchmark.detail,
  };
  const benchmarkVolatility: TearSheetMetric = {
    key: "annualized_volatility",
    label: "Annualized volatility",
    group: "risk",
    value: 0.18,
    format: "percent",
    status: "available",
    detail: data.benchmark.detail,
  };
  data.tear_sheet.benchmark_metrics = [
    { key: "cumulative_return", label: "Cumulative return", group: "returns", value: 0.08, format: "percent", status: "available", detail: data.benchmark.detail },
    { key: "sharpe", label: "Sharpe ratio", group: "risk adjusted", value: 0.7, format: "ratio", status: "available", detail: data.benchmark.detail },
    benchmarkDrawdown,
    benchmarkVolatility,
  ];

  const { rerender } = render(
    <OverviewPage data={data} onSelect={vi.fn()} onUpload={vi.fn()} />,
  );

  expect(screen.getByText("Ahead of SPY by 2% cumulatively over this interval.")).toBeInTheDocument();
  expect(screen.getByText("Performance evidence favors the active case.")).toBeInTheDocument();
  expect(screen.queryByText(/Relative measures remain unavailable/)).not.toBeInTheDocument();

  benchmarkDrawdown.value = -0.03;
  rerender(<OverviewPage data={data} onSelect={vi.fn()} onUpload={vi.fn()} />);

  expect(screen.getByText("The return edge is positive, but the evidence is mixed.")).toBeInTheDocument();
  expect(screen.getByText("Maximum drawdown was deeper than the benchmark's.")).toBeInTheDocument();

  benchmarkDrawdown.value = -0.04;
  benchmarkVolatility.value = 0.17;
  strategySharpe.value = 0.6;
  rerender(<OverviewPage data={data} onSelect={vi.fn()} onUpload={vi.fn()} />);

  expect(screen.getByText("Maximum drawdown matched the benchmark's.")).toBeInTheDocument();
  expect(screen.getByText("Annualized volatility matched the benchmark's.")).toBeInTheDocument();
  expect(screen.getByText("Risk-adjusted return was weaker on Sharpe.")).toBeInTheDocument();
});

test("labels the bundled observed-return demo as hypothetical history", () => {
  const data = dashboardFixture();
  data.daily_returns.evidence_status = "hypothetical_historical";
  data.tear_sheet.evidence_status = "hypothetical_historical";

  render(<OverviewPage data={data} onSelect={vi.fn()} onUpload={vi.fn()} />);

  expect(screen.getByText("Hypothetical history")).toBeInTheDocument();
  expect(screen.queryByText("Illustrative data")).not.toBeInTheDocument();
});

test("persists holdings table column choices for the portfolio", () => {
  const data = dashboardFixture();
  const first = render(<OverviewPage data={data} onSelect={vi.fn()} onUpload={vi.fn()} />);

  fireEvent.click(screen.getByText("Choose columns"));
  fireEvent.click(screen.getByRole("checkbox", { name: "Type" }));
  expect(screen.queryByRole("columnheader", { name: "Type" })).not.toBeInTheDocument();

  first.unmount();
  render(<OverviewPage data={data} onSelect={vi.fn()} onUpload={vi.fn()} />);
  expect(screen.queryByRole("columnheader", { name: "Type" })).not.toBeInTheDocument();
  expect(screen.getByRole("columnheader", { name: "Holding" })).toBeInTheDocument();
});
