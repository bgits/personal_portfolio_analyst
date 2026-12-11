import type { ReactNode } from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { optimizeWhatIfMix, runWhatIfMix } from "../../api";
import { dashboardFixture } from "../../test/dashboardFixture";
import type { WhatIfMixResult } from "../../types";
import { WhatIfMixPanel } from "./WhatIfMixPanel";

vi.mock("../../api", () => ({ optimizeWhatIfMix: vi.fn(), runWhatIfMix: vi.fn() }));
vi.mock("recharts", () => {
  const Container = ({ children }: { children?: ReactNode }) => <div>{children}</div>;
  const Empty = () => null;
  return {
    CartesianGrid: Empty,
    Line: Empty,
    LineChart: Container,
    ReferenceLine: Empty,
    ResponsiveContainer: Container,
    Tooltip: Empty,
    XAxis: Empty,
    YAxis: Empty,
  };
});

beforeEach(() => vi.useFakeTimers());
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  vi.useRealTimers();
});

function fixture() {
  const data = dashboardFixture();
  data.portfolio.is_demo = true;
  data.holdings = [
    { ...data.holdings[0], symbol: "AAA", weight: 0.6 },
    { ...data.holdings[0], symbol: "BBB", weight: 0.4 },
  ];
  data.efficient_frontier.candidate_symbols = ["GLD"];
  data.tear_sheet = {
    ...data.tear_sheet,
    metrics: [{ key: "cagr", label: "CAGR", group: "Return", value: 0.12, format: "percent", status: "available", detail: "" }],
    benchmark_metrics: [{ key: "cagr", label: "CAGR", group: "Return", value: 0.1, format: "percent", status: "available", detail: "" }],
    daily_points: [],
  };
  return data;
}

describe("WhatIfMixPanel", () => {
  it("prefills today's weights, lists candidates, and runs after a debounced change", async () => {
    const data = fixture();
    const result: WhatIfMixResult = {
      available: true,
      detail: "Hypothetical simulation. It is not saved.",
      start_date: "2023-07-03",
      end_date: "2026-07-10",
      observations: 757,
      initial_value: 100_000,
      weights: [{ symbol: "AAA", weight: 0.5 }, { symbol: "BBB", weight: 0.3 }, { symbol: "GLD", weight: 0.2 }],
      exposure: 1,
      annual_margin_rate: 0.06,
      borrowed_share: 0,
      effective_weights: [{ symbol: "AAA", weight: 0.5 }, { symbol: "BBB", weight: 0.3 }, { symbol: "GLD", weight: 0.2 }],
      unfinanced_cumulative_return: 0.2,
      financing_drag: 0,
      benchmark_outcome: { ulcer_index: 0.08, return_per_ulcer: 1.25, cagr: 0.1, max_drawdown: -0.2, annualized_volatility: 0.18 },
      tear_sheet: {
        ...data.tear_sheet,
        metrics: [{ key: "cagr", label: "CAGR", group: "Return", value: 0.15, format: "percent", status: "available", detail: "" }],
        daily_points: [
          {
            ...dashboardFixture().tear_sheet.daily_points[0],
            valuation_date: "2023-07-03",
            cumulative_return: 0,
            drawdown: 0,
            benchmark_cumulative_return: 0,
          },
        ],
      },
    };
    vi.mocked(runWhatIfMix).mockResolvedValue(result);
    render(<WhatIfMixPanel data={data} />);

    expect(screen.getByLabelText("AAA what-if weight percent")).toHaveValue(60);
    expect(screen.getByLabelText("GLD what-if weight percent")).toHaveValue(0);
    expect(screen.getByText("Candidate")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("AAA what-if weight percent"), { target: { value: "50" } });
    expect(screen.getByText("90.0%")).toBeInTheDocument();
    expect(screen.getByText("Must equal 100%")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("BBB what-if weight percent"), { target: { value: "30" } });
    fireEvent.change(screen.getByLabelText("GLD what-if weight percent"), { target: { value: "20" } });
    expect(runWhatIfMix).not.toHaveBeenCalled();

    await act(async () => {
      vi.advanceTimersByTime(500);
    });
    vi.useRealTimers();
    await waitFor(() => expect(runWhatIfMix).toHaveBeenCalledTimes(1));
    expect(runWhatIfMix).toHaveBeenCalledWith(
      data.portfolio.id,
      {
        weights: [{ symbol: "AAA", weight: 0.5 }, { symbol: "BBB", weight: 0.3 }, { symbol: "GLD", weight: 0.2 }],
        exposure: 1,
        annual_margin_rate: 0.06,
      },
      expect.any(AbortSignal),
    );
    await waitFor(() => expect(screen.getByText("15%")).toBeInTheDocument());
    expect(screen.getByText("12%")).toBeInTheDocument();
    expect(screen.getByText("10%")).toBeInTheDocument();
    expect(screen.getByText(/not saved/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Reset" }));
    expect(screen.getByLabelText("AAA what-if weight percent")).toHaveValue(60);
    expect(screen.queryByText("15%")).not.toBeInTheDocument();
  });

  it("shows a skeleton on the first run and dims the previous result on the next", async () => {
    const data = fixture();
    const base: WhatIfMixResult = {
      available: true,
      detail: "Hypothetical simulation. It is not saved.",
      start_date: "2023-07-03",
      end_date: "2026-07-10",
      observations: 757,
      initial_value: 100_000,
      weights: [{ symbol: "AAA", weight: 0.5 }, { symbol: "BBB", weight: 0.5 }],
      exposure: 1,
      annual_margin_rate: 0.06,
      borrowed_share: 0,
      effective_weights: [{ symbol: "AAA", weight: 0.5 }, { symbol: "BBB", weight: 0.5 }],
      unfinanced_cumulative_return: 0.2,
      financing_drag: 0,
      benchmark_outcome: null,
      tear_sheet: { ...data.tear_sheet, metrics: [], daily_points: [] },
    };
    let resolveFirst: (value: WhatIfMixResult) => void = () => undefined;
    let resolveSecond: (value: WhatIfMixResult) => void = () => undefined;
    vi.mocked(runWhatIfMix)
      .mockImplementationOnce(() => new Promise((resolve) => { resolveFirst = resolve; }))
      .mockImplementationOnce(() => new Promise((resolve) => { resolveSecond = resolve; }));
    render(<WhatIfMixPanel data={data} />);

    fireEvent.change(screen.getByLabelText("AAA what-if weight percent"), { target: { value: "50" } });
    fireEvent.change(screen.getByLabelText("BBB what-if weight percent"), { target: { value: "50" } });
    await act(async () => { vi.advanceTimersByTime(500); });
    vi.useRealTimers();
    await waitFor(() => expect(runWhatIfMix).toHaveBeenCalledTimes(1));
    expect(screen.getByRole("status", { name: "Simulation results loading" })).toBeInTheDocument();
    expect(screen.getByText(/Building the first comparison/)).toBeInTheDocument();

    await act(async () => { resolveFirst(base); });
    await screen.findByText(/not saved/);
    expect(screen.queryByText(/Building the first comparison/)).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("AAA what-if weight percent"), { target: { value: "40" } });
    fireEvent.change(screen.getByLabelText("BBB what-if weight percent"), { target: { value: "60" } });
    await waitFor(() => expect(runWhatIfMix).toHaveBeenCalledTimes(2));
    expect(screen.getByText("Re-simulating 757 trading days")).toBeInTheDocument();
    expect(screen.getByText(/not saved/).closest(".busy-region__content")).toHaveClass("is-dimmed");
    expect(screen.getByRole("progressbar", { name: "Simulating the what-if mix" })).toBeInTheDocument();

    await act(async () => { resolveSecond({ ...base, detail: "Second run. It is not saved." }); });
    await screen.findByText("Second run. It is not saved.");
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
  });

  it("runs when only the leverage changes and shows the borrowing cost", async () => {
    const data = fixture();
    vi.mocked(runWhatIfMix).mockResolvedValue({
      available: true,
      detail: "Levered. It is not saved.",
      start_date: "2023-07-03",
      end_date: "2026-07-10",
      observations: 757,
      initial_value: 100_000,
      weights: [{ symbol: "AAA", weight: 0.6 }, { symbol: "BBB", weight: 0.4 }],
      exposure: 2,
      annual_margin_rate: 0.08,
      borrowed_share: 1,
      effective_weights: [{ symbol: "AAA", weight: 1.2 }, { symbol: "BBB", weight: 0.8 }],
      unfinanced_cumulative_return: 0.5,
      financing_drag: 0.07,
      benchmark_outcome: null,
      tear_sheet: { ...data.tear_sheet, metrics: [], daily_points: [] },
    });
    render(<WhatIfMixPanel data={data} />);
    expect(screen.getByLabelText("Annual borrow rate")).toBeDisabled();

    fireEvent.change(screen.getByLabelText("Leverage"), { target: { value: "2" } });
    expect(screen.getByText("200% exposure")).toBeInTheDocument();
    expect(screen.getByText("120%")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Annual borrow rate"), { target: { value: "8" } });

    await act(async () => {
      vi.advanceTimersByTime(500);
    });
    vi.useRealTimers();
    await waitFor(() => expect(runWhatIfMix).toHaveBeenCalledTimes(1));
    expect(vi.mocked(runWhatIfMix).mock.calls[0][1]).toEqual({
      weights: [{ symbol: "AAA", weight: 0.6 }, { symbol: "BBB", weight: 0.4 }],
      exposure: 2,
      annual_margin_rate: 0.08,
    });
    await waitFor(() => expect(screen.getByText("Financing drag")).toBeInTheDocument());
    expect(screen.getByText("7%")).toBeInTheDocument();
    expect(screen.getByText(/took 7% off/)).toBeInTheDocument();
  });

  it("shows a remembered result when the same mix and leverage come back without another request", async () => {
    const data = fixture();
    const base = {
      available: true, detail: "Run.", start_date: "2023-07-03", end_date: "2026-07-10", observations: 757, initial_value: 100_000,
      weights: [{ symbol: "AAA", weight: 0.6 }, { symbol: "BBB", weight: 0.4 }], annual_margin_rate: 0, borrowed_share: 0,
      effective_weights: [], unfinanced_cumulative_return: 0.5, financing_drag: 0, benchmark_outcome: null,
      tear_sheet: { ...data.tear_sheet, metrics: [], daily_points: [] },
    };
    vi.mocked(runWhatIfMix)
      .mockResolvedValueOnce({ ...base, exposure: 2, detail: "Levered." })
      .mockResolvedValueOnce({ ...base, exposure: 1.5, detail: "Half levered." });
    render(<WhatIfMixPanel data={data} />);

    fireEvent.change(screen.getByLabelText("Leverage"), { target: { value: "2" } });
    await act(async () => { vi.advanceTimersByTime(500); });
    fireEvent.change(screen.getByLabelText("Leverage"), { target: { value: "1.5" } });
    await act(async () => { vi.advanceTimersByTime(500); });
    vi.useRealTimers();
    await waitFor(() => expect(runWhatIfMix).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(screen.getByText("Half levered.")).toBeInTheDocument());

    fireEvent.change(screen.getByLabelText("Leverage"), { target: { value: "2" } });
    await waitFor(() => expect(screen.getByText("Levered.")).toBeInTheDocument());
    expect(runWhatIfMix).toHaveBeenCalledTimes(2);
  });

  it("explains an unreachable server in plain language", async () => {
    vi.mocked(runWhatIfMix).mockRejectedValue(new TypeError("Failed to fetch"));
    render(<WhatIfMixPanel data={fixture()} />);
    fireEvent.change(screen.getByLabelText("Leverage"), { target: { value: "2" } });
    await act(async () => {
      vi.advanceTimersByTime(500);
    });
    vi.useRealTimers();
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("local analysis server is not reachable"));
    expect(screen.getByRole("alert")).toHaveTextContent("No market data is fetched");
  });

  it("fills the weights from the search, highlights them, and runs the what-if", async () => {
    const data = fixture();
    vi.mocked(optimizeWhatIfMix).mockResolvedValue({
      available: true,
      detail: "Searched. Not saved.",
      objective: "minimum_ulcer",
      weight_cap: 0.6,
      searched_symbols: ["AAA", "BBB", "GLD"],
      left_out: [{ symbol: "TLT", reason: "No cached history for this window yet." }],
      starts: 8,
      evaluations: 1200,
      converged: true,
      weights: [{ symbol: "AAA", weight: 0.4 }, { symbol: "GLD", weight: 0.6 }],
      found: { ulcer_index: 0.029, return_per_ulcer: 3.9, cagr: 0.11, max_drawdown: -0.09, annualized_volatility: 0.08 },
      stored: { ulcer_index: 0.078, return_per_ulcer: 1.76, cagr: 0.137, max_drawdown: -0.27, annualized_volatility: 0.158 },
      stability: { start_date: "2024-01-02", end_date: "2026-07-10", weights: [{ symbol: "AAA", weight: 0.45 }, { symbol: "GLD", weight: 0.55 }], ulcer_index: 0.031, largest_weight_shift: 0.05 },
      frontier: null,
      mix: null,
    });
    vi.mocked(runWhatIfMix).mockResolvedValue({
      available: true,
      detail: "Simulated. It is not saved.",
      start_date: "2023-07-03",
      end_date: "2026-07-10",
      observations: 757,
      initial_value: 100_000,
      weights: [{ symbol: "AAA", weight: 0.4 }, { symbol: "GLD", weight: 0.6 }],
      exposure: 1,
      annual_margin_rate: 0.06,
      borrowed_share: 0,
      effective_weights: [{ symbol: "AAA", weight: 0.4 }, { symbol: "GLD", weight: 0.6 }],
      unfinanced_cumulative_return: 0.3,
      financing_drag: 0,
      benchmark_outcome: { ulcer_index: 0.104, return_per_ulcer: 1.33, cagr: 0.138, max_drawdown: -0.337, annualized_volatility: 0.201 },
      tear_sheet: {
        ...data.tear_sheet,
        metrics: [
          { key: "cagr", label: "CAGR", group: "Return", value: 0.11, format: "percent", status: "available", detail: "" },
          { key: "ulcer_index", label: "Ulcer index", group: "Drawdown", value: 0.029, format: "percent", status: "available", detail: "" },
        ],
        daily_points: [],
      },
    });
    render(<WhatIfMixPanel data={data} />);
    fireEvent.click(screen.getByRole("button", { name: "Best return per unit of ulcer" }));
    fireEvent.change(screen.getByLabelText("Maximum weight per asset percent"), { target: { value: "60" } });
    fireEvent.click(screen.getByRole("button", { name: "Run the search" }));
    vi.useRealTimers();
    await waitFor(() => expect(optimizeWhatIfMix).toHaveBeenCalledWith(data.portfolio.id, { objective: "return_per_ulcer", weight_cap: 0.6 }, expect.any(AbortSignal)));
    await waitFor(() => expect(screen.getByLabelText("AAA what-if weight percent")).toHaveValue(40));
    expect(screen.getByLabelText("GLD what-if weight percent")).toHaveValue(60);
    expect(screen.getByLabelText("BBB what-if weight percent")).toHaveValue(0);
    expect(screen.getByLabelText("AAA what-if weight percent")).toHaveClass("is-found");
    expect(screen.getByRole("status", { name: "Search result" })).toHaveTextContent("1,200 simulated paths");
    expect(screen.getByRole("status", { name: "Search result" })).toHaveTextContent("moves by up to 5%");
    expect(screen.getByRole("status", { name: "Search result" })).toHaveTextContent("Left out: TLT");
    await waitFor(() => expect(runWhatIfMix).toHaveBeenCalledTimes(1));
    expect(vi.mocked(runWhatIfMix).mock.calls[0][1].weights).toEqual([{ symbol: "AAA", weight: 0.4 }, { symbol: "GLD", weight: 0.6 }]);
    await waitFor(() => expect(screen.getByText("Return per unit of ulcer")).toBeInTheDocument());
    expect(screen.getByText("1.33")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("AAA what-if weight percent"), { target: { value: "41" } });
    expect(screen.getByLabelText("AAA what-if weight percent")).not.toHaveClass("is-found");
  });

  it("rounds prefilled weights so they total exactly 100%", () => {
    const data = fixture();
    data.holdings = [
      { ...data.holdings[0], symbol: "AAA", weight: 0.747 },
      { ...data.holdings[0], symbol: "BBB", weight: 0.099 },
      { ...data.holdings[0], symbol: "CCC", weight: 0.081 },
      { ...data.holdings[0], symbol: "DDD", weight: 0.074 },
    ];
    data.efficient_frontier.candidate_symbols = [];
    render(<WhatIfMixPanel data={data} />);
    expect(screen.getByText("100.0%")).toBeInTheDocument();
    expect(screen.getByText("Matches today's modeled weights")).toBeInTheDocument();
  });

  it("scales weights to 100% without calling the API until they total 100%", () => {
    render(<WhatIfMixPanel data={fixture()} />);
    fireEvent.change(screen.getByLabelText("AAA what-if weight percent"), { target: { value: "30" } });
    fireEvent.change(screen.getByLabelText("BBB what-if weight percent"), { target: { value: "30" } });
    fireEvent.click(screen.getByRole("button", { name: "Scale to 100%" }));
    expect(screen.getByLabelText("AAA what-if weight percent")).toHaveValue(50);
    expect(screen.getByLabelText("BBB what-if weight percent")).toHaveValue(50);
    expect(runWhatIfMix).not.toHaveBeenCalled();
  });
});
