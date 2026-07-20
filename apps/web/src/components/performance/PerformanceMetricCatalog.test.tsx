import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { TearSheetMetric, TearSheetMetricFormat } from "../../types";
import { PerformanceKeyStatistics, PerformanceMetricCatalog } from "./PerformanceMetricCatalog";

afterEach(cleanup);

function metric(
  key: string,
  label: string,
  value = 0.1,
  status: TearSheetMetric["status"] = "available",
  format: TearSheetMetricFormat = "percent",
): TearSheetMetric {
  return {
    key,
    label,
    group: "test",
    value: status === "available" ? value : null,
    format,
    status,
    detail: `${label} detail.`,
  };
}

test("orders core statistics by active-versus-passive decision value", () => {
  const metrics = [
    metric("annualized_volatility", "Annualized volatility"),
    metric("cumulative_return", "Cumulative return"),
    metric("alpha", "Alpha"),
    metric("active_return", "Geometric active return", 0, "missing_benchmark"),
    metric("calmar_ratio", "Calmar ratio", 1.2, "available", "ratio"),
    metric("max_drawdown", "Maximum drawdown"),
    metric("cagr", "CAGR"),
    metric("sharpe", "Sharpe ratio", 0.8, "available", "ratio"),
    metric("information_ratio", "Information ratio", 0.5, "available", "ratio"),
    metric("beta", "Beta", 0.96, "available", "ratio"),
  ];

  render(
    <PerformanceMetricCatalog
      metrics={metrics}
      benchmarkMetrics={[]}
      strategyLabel="Selected strategy"
      benchmarkLabel="SPY"
    />,
  );

  const table = screen.getByRole("table", {
    name: "Key performance metrics comparing SPY and Selected strategy",
  });
  expect(within(table).getAllByRole("rowheader").map((heading) => heading.firstChild?.textContent)).toEqual([
    "Geometric active return",
    "Alpha",
    "Sharpe ratio",
    "Maximum drawdown",
    "Annualized volatility",
    "Information ratio",
    "Beta",
  ]);
});

test("keeps unknown diagnostics stable and suppresses the duplicate benchmark-return row", () => {
  const metrics = [
    metric("second_unknown", "Second unknown"),
    metric("benchmark_return", "Benchmark return"),
    metric("cumulative_return", "Cumulative return"),
    metric("first_unknown", "First unknown"),
  ];
  const benchmarkMetrics = [metric("cumulative_return", "Cumulative return", 0.08)];
  const { container } = render(
    <PerformanceMetricCatalog
      metrics={metrics}
      benchmarkMetrics={benchmarkMetrics}
      strategyLabel="Selected strategy"
      benchmarkLabel="SPY"
    />,
  );

  expect(screen.queryByText("Benchmark return")).not.toBeInTheDocument();
  expect(container.querySelectorAll("details tbody th[scope='row']")).toHaveLength(3);
  expect(
    [...container.querySelectorAll("details tbody th[scope='row']")].map((heading) => heading.firstChild?.textContent),
  ).toEqual(["Cumulative return", "Second unknown", "First unknown"]);
});

test("renders paired benchmark and strategy values together in the complete metric rail", () => {
  const metrics = [
    metric("sharpe", "Sharpe ratio", 0.89, "available", "ratio"),
    metric("cumulative_return", "Cumulative return", 0.142),
  ];
  const benchmarkMetrics = [
    metric("sharpe", "Sharpe ratio", 0.71, "available", "ratio"),
    metric("cumulative_return", "Cumulative return", 0.114),
  ];

  render(
    <PerformanceMetricCatalog
      metrics={metrics}
      benchmarkMetrics={benchmarkMetrics}
      strategyLabel="Selected strategy"
      benchmarkLabel="SPY"
      variant="rail"
    />,
  );

  const table = screen.getByRole("table", {
    name: "All performance metrics comparing SPY and Selected strategy",
  });
  const sharpeRow = within(table).getByRole("row", { name: /Sharpe ratio/ });
  expect(sharpeRow.querySelector("td[data-label='SPY']")).toHaveTextContent("0.71");
  expect(sharpeRow.querySelector("td[data-label='Selected strategy']")).toHaveTextContent("0.89");
  expect(table.closest(".performance-metric-rail")?.querySelector("details")).not.toBeInTheDocument();
  expect(table.parentElement).not.toHaveAttribute("tabindex");
  expect(table.parentElement).not.toHaveAttribute("aria-label", expect.stringMatching(/^Scrollable /));
});

test("builds a fuzzy-searchable custom metric view with removable chips and clear all", () => {
  const metrics = [
    metric("sharpe", "Sharpe ratio", 0.89, "available", "ratio"),
    metric("annualized_volatility", "Annualized volatility", 0.148),
    metric("max_drawdown", "Maximum drawdown", -0.143),
    metric("beta", "Beta", 0.96, "available", "ratio"),
  ];

  render(
    <PerformanceMetricCatalog
      metrics={metrics}
      benchmarkMetrics={[]}
      strategyLabel="Selected strategy"
      benchmarkLabel="SPY"
      variant="rail"
    />,
  );

  const search = screen.getByRole("combobox", { name: "Find metrics" });
  const table = screen.getByRole("table", {
    name: "All performance metrics comparing SPY and Selected strategy",
  });
  expect(screen.getByText("Showing all 4 metrics")).toBeInTheDocument();

  fireEvent.change(search, { target: { value: "volitility" } });
  expect(screen.getByRole("listbox", { name: "Matching performance metrics" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("option", { name: /Annualized volatility/ }));

  expect(screen.getByLabelText("Remove Annualized volatility from view")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Reorder Annualized volatility, position 1 of 1" })).toBeDisabled();
  expect(screen.getByText("Showing 1 of 4 metrics")).toBeInTheDocument();
  expect(within(table).getByText("Annualized volatility")).toBeInTheDocument();
  expect(within(table).queryByText("Sharpe ratio")).not.toBeInTheDocument();

  fireEvent.change(search, { target: { value: "draw down" } });
  fireEvent.click(screen.getByRole("option", { name: /Maximum drawdown/ }));
  expect(screen.getByText("Showing 2 of 4 metrics")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Reorder Annualized volatility, position 1 of 2" })).toBeEnabled();
  expect(within(table).getByText("Annualized volatility")).toBeInTheDocument();
  expect(within(table).getByText("Maximum drawdown")).toBeInTheDocument();

  fireEvent.click(screen.getByLabelText("Remove Annualized volatility from view"));
  expect(screen.getByText("Showing 1 of 4 metrics")).toBeInTheDocument();
  expect(within(table).queryByText("Annualized volatility")).not.toBeInTheDocument();
  expect(within(table).getByText("Maximum drawdown")).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Clear all" }));
  expect(screen.getByText("Showing all 4 metrics")).toBeInTheDocument();
  expect(within(table).getByText("Sharpe ratio")).toBeInTheDocument();
  expect(within(table).getByText("Annualized volatility")).toBeInTheDocument();
  expect(within(table).getByText("Maximum drawdown")).toBeInTheDocument();
  expect(within(table).getByText("Beta")).toBeInTheDocument();
});

test("supports keyboard pinning and announces an empty fuzzy-search result", () => {
  render(
    <PerformanceMetricCatalog
      metrics={[
        metric("sharpe", "Sharpe ratio", 0.89, "available", "ratio"),
        metric("max_drawdown", "Maximum drawdown", -0.143),
      ]}
      benchmarkMetrics={[]}
      strategyLabel="Selected strategy"
      benchmarkLabel="SPY"
      variant="rail"
    />,
  );

  const search = screen.getByRole("combobox", { name: "Find metrics" });
  fireEvent.change(search, { target: { value: "shrp" } });
  expect(search).toHaveAttribute("aria-expanded", "true");
  fireEvent.keyDown(search, { key: "Enter" });
  expect(screen.getByLabelText("Remove Sharpe ratio from view")).toBeInTheDocument();

  fireEvent.change(search, { target: { value: "banana" } });
  expect(screen.getByRole("status")).toHaveTextContent("No metrics match that search.");
  fireEvent.keyDown(search, { key: "Escape" });
  expect(search).toHaveAttribute("aria-expanded", "false");
});

test("reorders pinned chips and selected table rows from the accessible drag handles", () => {
  render(
    <PerformanceMetricCatalog
      metrics={[
        metric("sharpe", "Sharpe ratio", 0.89, "available", "ratio"),
        metric("max_drawdown", "Maximum drawdown", -0.143),
        metric("cumulative_return", "Cumulative return", 0.142),
      ]}
      benchmarkMetrics={[]}
      strategyLabel="Selected strategy"
      benchmarkLabel="SPY"
      variant="rail"
    />,
  );

  const search = screen.getByRole("combobox", { name: "Find metrics" });
  for (const label of ["Sharpe ratio", "Maximum drawdown", "Cumulative return"]) {
    fireEvent.change(search, { target: { value: label } });
    fireEvent.click(screen.getByRole("option", { name: new RegExp(label) }));
  }

  const chips = screen.getByRole("list", { name: "Pinned performance metrics" });
  const table = screen.getByRole("table", {
    name: "All performance metrics comparing SPY and Selected strategy",
  });
  const chipLabels = () => within(chips).getAllByRole("listitem").map((chip) =>
    chip.querySelector(".metric-filter-chip-label")?.textContent,
  );
  const rowLabels = () => within(table).getAllByRole("rowheader").map((heading) =>
    heading.childNodes[0]?.textContent,
  );

  expect(chipLabels()).toEqual(["Sharpe ratio", "Maximum drawdown", "Cumulative return"]);
  expect(rowLabels()).toEqual(["Sharpe ratio", "Maximum drawdown", "Cumulative return"]);

  fireEvent.keyDown(
    screen.getByRole("button", { name: "Reorder Cumulative return, position 3 of 3" }),
    { key: "Home" },
  );
  expect(chipLabels()).toEqual(["Cumulative return", "Sharpe ratio", "Maximum drawdown"]);
  expect(rowLabels()).toEqual(["Cumulative return", "Sharpe ratio", "Maximum drawdown"]);
  expect(screen.getByText("Moved Cumulative return to position 1 of 3.")).toBeInTheDocument();

  fireEvent.keyDown(
    screen.getByRole("button", { name: "Reorder Cumulative return, position 1 of 3" }),
    { key: "ArrowRight" },
  );
  expect(chipLabels()).toEqual(["Sharpe ratio", "Cumulative return", "Maximum drawdown"]);
  expect(rowLabels()).toEqual(["Sharpe ratio", "Cumulative return", "Maximum drawdown"]);

  const maximumRowHandle = screen.getByRole("button", {
    name: "Reorder Maximum drawdown row, position 3 of 3",
  });
  const maximumRow = maximumRowHandle.closest("tr");
  const sharpeRow = within(table).getByRole("row", { name: /Sharpe ratio/ });
  const sharpeRect = vi.spyOn(sharpeRow, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 100, 300, 60));
  const originalElementFromPoint = document.elementFromPoint;
  Object.defineProperty(document, "elementFromPoint", {
    configurable: true,
    value: () => sharpeRow,
  });
  fireEvent.pointerDown(maximumRowHandle, { pointerId: 1 });
  expect(maximumRow).toHaveClass("metric-comparison-row--dragging");
  expect(screen.getByTestId("metric-row-drag-overlay")).toHaveTextContent("Maximum drawdown");
  expect(screen.getByTestId("metric-row-drag-overlay")).toHaveAttribute("aria-hidden", "true");
  fireEvent.pointerMove(window, {
    buttons: 1,
    clientX: 20,
    clientY: 105,
    pointerId: 1,
    pointerType: "mouse",
  });
  expect(chipLabels()).toEqual(["Maximum drawdown", "Sharpe ratio", "Cumulative return"]);
  expect(rowLabels()).toEqual(["Maximum drawdown", "Sharpe ratio", "Cumulative return"]);
  fireEvent.pointerUp(window, { pointerId: 1, pointerType: "mouse" });
  expect(maximumRow).not.toHaveClass("metric-comparison-row--dragging");
  expect(screen.queryByTestId("metric-row-drag-overlay")).not.toBeInTheDocument();
  sharpeRect.mockRestore();
  Object.defineProperty(document, "elementFromPoint", {
    configurable: true,
    value: originalElementFromPoint,
  });

  fireEvent.keyDown(maximumRowHandle, { key: "ArrowDown" });
  expect(chipLabels()).toEqual(["Sharpe ratio", "Maximum drawdown", "Cumulative return"]);
  expect(rowLabels()).toEqual(["Sharpe ratio", "Maximum drawdown", "Cumulative return"]);
  expect(screen.getByText("Moved Maximum drawdown to position 2 of 3.")).toBeInTheDocument();

  fireEvent.pointerDown(maximumRowHandle, { pointerId: 2, pointerType: "mouse" });
  expect(screen.getByTestId("metric-row-drag-overlay")).toBeInTheDocument();
  fireEvent.keyDown(window, { key: "Escape" });
  expect(screen.queryByTestId("metric-row-drag-overlay")).not.toBeInTheDocument();
  expect(maximumRow).not.toHaveClass("metric-comparison-row--dragging");
});

test("reorders pinned metric chips with pointer placement", () => {
  render(
    <PerformanceMetricCatalog
      metrics={[
        metric("sharpe", "Sharpe ratio", 0.89, "available", "ratio"),
        metric("max_drawdown", "Maximum drawdown", -0.143),
        metric("cumulative_return", "Cumulative return", 0.142),
      ]}
      benchmarkMetrics={[]}
      strategyLabel="Selected strategy"
      benchmarkLabel="SPY"
      variant="rail"
    />,
  );
  const search = screen.getByRole("combobox", { name: "Find metrics" });
  for (const label of ["Sharpe ratio", "Maximum drawdown", "Cumulative return"]) {
    fireEvent.change(search, { target: { value: label } });
    fireEvent.click(screen.getByRole("option", { name: new RegExp(label) }));
  }

  const source = screen.getByRole("button", {
    name: "Reorder Cumulative return, position 3 of 3",
  });
  const target = screen.getByText("Sharpe ratio", { selector: ".metric-filter-chip-label" })
    .closest<HTMLElement>("[data-metric-key]");
  expect(target).not.toBeNull();
  const targetRect = vi.spyOn(target!, "getBoundingClientRect").mockReturnValue(
    new DOMRect(20, 20, 120, 40),
  );
  const originalElementFromPoint = document.elementFromPoint;
  Object.defineProperty(document, "elementFromPoint", {
    configurable: true,
    value: () => target,
  });

  fireEvent.pointerDown(source, { pointerId: 7, pointerType: "mouse" });
  fireEvent.pointerMove(source, {
    clientX: 25,
    clientY: 40,
    pointerId: 7,
    pointerType: "mouse",
  });

  const chips = screen.getByRole("list", { name: "Pinned performance metrics" });
  expect(within(chips).getAllByRole("listitem").map((chip) =>
    chip.querySelector(".metric-filter-chip-label")?.textContent,
  )).toEqual(["Cumulative return", "Sharpe ratio", "Maximum drawdown"]);
  expect(screen.getByText("Moved Cumulative return to position 1 of 3.")).toBeInTheDocument();
  fireEvent.pointerUp(source, { pointerId: 7, pointerType: "mouse" });

  targetRect.mockRestore();
  Object.defineProperty(document, "elementFromPoint", {
    configurable: true,
    value: originalElementFromPoint,
  });
});

test("presents a relative metric as one strategy-versus-benchmark result in the metric rail", () => {
  render(
    <PerformanceMetricCatalog
      metrics={[metric("active_return", "Active return", 0.028)]}
      benchmarkMetrics={[]}
      strategyLabel="Selected strategy"
      benchmarkLabel="SPY"
      variant="rail"
    />,
  );

  const row = screen.getByRole("row", { name: /Active return/ });
  const resultCell = row.querySelector("td");
  expect(resultCell).toHaveAttribute("colspan", "2");
  expect(resultCell).toHaveAttribute("data-label", "Strategy vs SPY");
  expect(resultCell).toHaveTextContent("Strategy vs SPY");
  expect(resultCell).toHaveTextContent("2.8%");
});

test("uses a strategy-only metric rail when complete benchmark alignment is unavailable", () => {
  render(
    <PerformanceMetricCatalog
      metrics={[
        metric("sharpe", "Sharpe ratio", 0.89, "available", "ratio"),
        metric("active_return", "Active return", 0.028),
      ]}
      benchmarkMetrics={[metric("sharpe", "Sharpe ratio", 0.71, "available", "ratio")]}
      strategyLabel="Selected strategy"
      benchmarkLabel="SPY"
      comparisonAvailable={false}
      variant="rail"
    />,
  );

  const table = screen.getByRole("table", {
    name: "All strategy performance metrics for Selected strategy",
  });
  expect(screen.getByText("Benchmark comparison unavailable.")).toBeInTheDocument();
  expect(within(table).queryByRole("columnheader", { name: "Benchmark" })).not.toBeInTheDocument();
  expect(within(table).getByRole("columnheader", { name: "Strategy" })).toBeInTheDocument();
  const sharpeRow = within(table).getByRole("row", { name: /Sharpe ratio/ });
  expect(sharpeRow.querySelectorAll("td")).toHaveLength(1);
  expect(sharpeRow.querySelector("td[data-label='Selected strategy']")).toHaveTextContent("0.89");
  expect(sharpeRow).not.toHaveTextContent("0.71");
  const activeReturnRow = within(table).getByRole("row", { name: /Active return/ });
  expect(activeReturnRow).not.toHaveTextContent("2.8%");
  expect(activeReturnRow).toHaveTextContent("Aligned benchmark unavailable");
});

test("always suppresses the compatibility benchmark-return metric from the complete rail", () => {
  render(
    <PerformanceMetricCatalog
      metrics={[
        metric("benchmark_return", "Benchmark return", 0.114),
        metric("cumulative_return", "Cumulative return", 0.142),
      ]}
      benchmarkMetrics={[]}
      strategyLabel="Selected strategy"
      benchmarkLabel="SPY"
      variant="rail"
    />,
  );

  const table = screen.getByRole("table", {
    name: "All performance metrics comparing SPY and Selected strategy",
  });
  expect(within(table).queryByText("Benchmark return")).not.toBeInTheDocument();
  expect(within(table).getByText("Cumulative return")).toBeInTheDocument();
});

test("presents the designer-reference key statistics with safe labels and benchmark context", () => {
  const metrics = [
    metric("annualized_volatility", "Annualized volatility", 0.14),
    metric("beta", "Beta", 0.96, "available", "ratio"),
    metric("active_return", "Active return", 0.028),
    metric("information_ratio", "Information ratio", 0.42, "available", "ratio"),
    metric("max_drawdown", "Maximum drawdown", -0.143),
    metric("sharpe", "Sharpe ratio", 0.89, "available", "ratio"),
    metric("alpha", "Alpha", 0.021),
  ];
  const benchmarkMetrics = [
    metric("sharpe", "Sharpe ratio", 0.71, "available", "ratio"),
    metric("max_drawdown", "Maximum drawdown", -0.18),
    metric("annualized_volatility", "Annualized volatility", 0.16),
  ];

  render(
    <PerformanceKeyStatistics
      metrics={metrics}
      benchmarkMetrics={benchmarkMetrics}
      benchmarkLabel="SPY"
      comparisonAvailable
    />,
  );

  const list = screen.getByRole("list", { name: "Key statistics versus SPY" });
  expect(
    [...within(list).getAllByRole("listitem")].map((item) => item.querySelector(".key-stat-copy > strong")?.textContent),
  ).toEqual([
    "Return edge vs benchmark",
    "Alpha (annualized)",
    "Sharpe ratio",
    "Maximum drawdown",
    "Annualized volatility",
    "Information ratio",
    "Beta",
  ]);
  expect(within(list).getByText("SPY: 0.71")).toBeInTheDocument();
  expect(within(list).queryByText(/win rate/i)).not.toBeInTheDocument();

  const toneFor = (label: string) => within(list)
    .getByText(label, { selector: ".key-stat-copy > strong" })
    .closest(".key-stat-row")
    ?.querySelector(".key-stat-value")
    ?.getAttribute("data-tone");
  expect(toneFor("Return edge vs benchmark")).toBe("positive");
  expect(toneFor("Alpha (annualized)")).toBe("positive");
  expect(toneFor("Sharpe ratio")).toBe("positive");
  expect(toneFor("Maximum drawdown")).toBe("positive");
  expect(toneFor("Annualized volatility")).toBe("positive");
  expect(toneFor("Information ratio")).toBe("positive");
  expect(toneFor("Beta")).toBe("neutral");
});

test("marks benchmark-relative underperformance as negative while keeping ties neutral", () => {
  const metrics = [
    metric("annualized_volatility", "Annualized volatility", 0.261),
    metric("beta", "Beta", 1.34, "available", "ratio"),
    metric("active_return", "Active return", -0.166),
    metric("information_ratio", "Information ratio", -0.43, "available", "ratio"),
    metric("max_drawdown", "Maximum drawdown", -0.269),
    metric("sharpe", "Sharpe ratio", 0.9, "available", "ratio"),
    metric("alpha", "Alpha", -0.019),
  ];
  const benchmarkMetrics = [
    metric("sharpe", "Sharpe ratio", 1.06, "available", "ratio"),
    metric("max_drawdown", "Maximum drawdown", -0.188),
    metric("annualized_volatility", "Annualized volatility", 0.153),
  ];

  const { rerender } = render(
    <PerformanceKeyStatistics
      metrics={metrics}
      benchmarkMetrics={benchmarkMetrics}
      benchmarkLabel="SPY"
      comparisonAvailable
    />,
  );

  const toneFor = (label: string) => screen
    .getByText(label, { selector: ".key-stat-copy > strong" })
    .closest(".key-stat-row")
    ?.querySelector(".key-stat-value")
    ?.getAttribute("data-tone");
  for (const label of [
    "Return edge vs benchmark",
    "Alpha (annualized)",
    "Sharpe ratio",
    "Maximum drawdown",
    "Annualized volatility",
    "Information ratio",
  ]) {
    expect(toneFor(label)).toBe("negative");
  }
  expect(toneFor("Beta")).toBe("neutral");

  rerender(
    <PerformanceKeyStatistics
      metrics={[
        metric("sharpe", "Sharpe ratio", 1.06, "available", "ratio"),
        metric("max_drawdown", "Maximum drawdown", -0.188),
        metric("annualized_volatility", "Annualized volatility", 0.153),
      ]}
      benchmarkMetrics={benchmarkMetrics}
      benchmarkLabel="SPY"
      comparisonAvailable
    />,
  );
  expect(toneFor("Sharpe ratio")).toBe("neutral");
  expect(toneFor("Maximum drawdown")).toBe("neutral");
  expect(toneFor("Annualized volatility")).toBe("neutral");
});
