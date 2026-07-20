import type { ReactNode } from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type {
  PassiveLeverageAnalysis,
  PassiveLeverageRequest,
} from "../../types";
import { PassiveLeverageLab } from "./PassiveLeverageLab";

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

function result(request: PassiveLeverageRequest): PassiveLeverageAnalysis {
  const sourceSymbol = request.source === "replica" ? "REPLICA" : "SPY";
  return {
    source: request.source,
    source_symbol: sourceSymbol,
    source_name: request.source === "replica" ? "Replica index" : "S&P 500 ETF proxy",
    source_scope: request.source === "replica" ? "mixed_backcast_holdout" : "observed_proxy",
    exposure: request.exposure,
    annual_margin_rate: request.annual_margin_rate,
    borrowed_share: Math.max(request.exposure - 1, 0),
    portfolio_volatility: 0.18,
    source_volatility: 0.12,
    scenario_volatility: 0.12 * request.exposure,
    volatility_match_exposure: 1.5,
    volatility_match_limited: false,
    portfolio_cumulative_return: 0.3,
    source_cumulative_return: 0.18,
    scenario_cumulative_return: 0.2,
    financing_drag: request.exposure > 1 ? 0.015 : 0,
    portfolio_minus_scenario_return: 0.1,
    maximum_drawdown: -0.16,
    annualized_tracking_error: 0.08,
    start_date: "2024-01-02",
    end_date: "2025-04-02",
    observations: 315,
    phase_boundary_date: request.source === "replica" ? "2025-01-02" : null,
    formula_version: "constant_exposure_margin_v1",
    methodology: "Constant exposure with user-supplied margin cost",
    detail: "Synthetic request-scoped result.",
    limitations: ["Historical what-if only."],
    points: [
      { observation_date: "2024-01-02", portfolio_cumulative_return: 0, source_cumulative_return: 0, scenario_cumulative_return: 0 },
      { observation_date: "2025-01-02", portfolio_cumulative_return: 0.18, source_cumulative_return: 0.12, scenario_cumulative_return: 0.13 },
      { observation_date: "2025-04-02", portfolio_cumulative_return: 0.3, source_cumulative_return: 0.18, scenario_cumulative_return: 0.2 },
    ],
  };
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("PassiveLeverageLab", () => {
  it("does not enter a permanent loading state when no scenario runner is supplied", () => {
    render(
      <PassiveLeverageLab
        portfolioId="portfolio-1"
        benchmarkSymbol="SPY"
        benchmarkName="S&P 500 ETF proxy"
        replicaFundCount={3}
      />,
    );

    fireEvent.change(screen.getByRole("slider", { name: "Passive exposure" }), {
      target: { value: "1.1" },
    });

    expect(screen.queryByText("Updating path")).not.toBeInTheDocument();
    expect(screen.getByText("Scenario unavailable")).toBeInTheDocument();
  });

  it("starts with the replica, matches portfolio volatility, and applies margin edits", async () => {
    const onRun = vi.fn(async (request: PassiveLeverageRequest) => result(request));

    render(
      <PassiveLeverageLab
        portfolioId="portfolio-1"
        benchmarkSymbol="SPY"
        benchmarkName="S&P 500 ETF proxy"
        replicaFundCount={3}
        onRun={onRun}
      />,
    );

    await waitFor(() => expect(onRun).toHaveBeenCalledWith(
      { source: "replica", exposure: 1, annual_margin_rate: 0.06 },
      expect.any(AbortSignal),
    ));
    expect(screen.getByRole("button", { name: /Replica index/i })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(await screen.findByText("Scenario current")).toBeInTheDocument();
    expect(screen.getByText("Historical return gap · not alpha")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Match portfolio volatility/i }));
    await waitFor(() => expect(onRun).toHaveBeenCalledWith(
      { source: "replica", exposure: 1.5, annual_margin_rate: 0.06 },
      expect.any(AbortSignal),
    ));
    expect(screen.getByText("150%")).toBeInTheDocument();

    const margin = screen.getByRole("spinbutton", { name: "Annual margin rate" });
    fireEvent.change(margin, { target: { value: "9" } });
    fireEvent.blur(margin);
    await waitFor(() => expect(onRun).toHaveBeenCalledWith(
      { source: "replica", exposure: 1.5, annual_margin_rate: 0.09 },
      expect.any(AbortSignal),
    ));
  });

  it("coalesces continuous exposure changes into a chart preview before requesting", async () => {
    const frames: FrameRequestCallback[] = [];
    vi.spyOn(window, "requestAnimationFrame").mockImplementation((callback) => {
      frames.push(callback);
      return frames.length;
    });
    vi.spyOn(window, "cancelAnimationFrame").mockImplementation(() => undefined);
    const onRun = vi.fn(async (request: PassiveLeverageRequest) => result(request));

    render(
      <PassiveLeverageLab
        portfolioId="portfolio-1"
        benchmarkSymbol="SPY"
        benchmarkName="S&P 500 ETF proxy"
        replicaFundCount={3}
        onRun={onRun}
      />,
    );
    await screen.findByText("Scenario current");
    onRun.mockClear();

    const exposure = screen.getByRole("slider", { name: "Passive exposure" });
    fireEvent.change(exposure, { target: { value: "1.1" } });
    fireEvent.change(exposure, { target: { value: "1.2" } });
    fireEvent.change(exposure, { target: { value: "1.3" } });

    expect(frames).toHaveLength(1);
    expect(onRun).not.toHaveBeenCalled();
    act(() => frames[0](16));
    expect(screen.getByText("Previewing chart")).toBeInTheDocument();
    expect(screen.getByText("Chart preview · metrics update after check")).toBeInTheDocument();
    expect(screen.getByText("130%")).toBeInTheDocument();
    expect(onRun).not.toHaveBeenCalled();
  });

  it("reconciles the final preview through one debounced authoritative request", async () => {
    let resolveUpdate: ((value: PassiveLeverageAnalysis) => void) | undefined;
    let initial = true;
    const onRun = vi.fn((request: PassiveLeverageRequest) => {
      if (initial) {
        initial = false;
        return Promise.resolve(result(request));
      }
      return new Promise<PassiveLeverageAnalysis>((resolve) => {
        resolveUpdate = resolve;
      });
    });

    render(
      <PassiveLeverageLab
        portfolioId="portfolio-1"
        benchmarkSymbol="SPY"
        benchmarkName="S&P 500 ETF proxy"
        replicaFundCount={3}
        onRun={onRun}
      />,
    );
    await screen.findByText("Scenario current");
    onRun.mockClear();

    const exposure = screen.getByRole("slider", { name: "Passive exposure" });
    fireEvent.change(exposure, { target: { value: "1.1" } });
    fireEvent.change(exposure, { target: { value: "1.2" } });
    fireEvent.change(exposure, { target: { value: "1.3" } });

    await screen.findByText("Previewing chart");
    await waitFor(() => expect(onRun).toHaveBeenCalledTimes(1));
    expect(onRun).toHaveBeenCalledWith(
      { source: "replica", exposure: 1.3, annual_margin_rate: 0.06 },
      expect.any(AbortSignal),
    );
    expect(screen.getByText("Checking preview")).toBeInTheDocument();

    act(() => resolveUpdate?.(result({
      source: "replica",
      exposure: 1.3,
      annual_margin_rate: 0.06,
    })));
    await screen.findByText("Scenario current");
    expect(screen.queryByText("Chart preview · metrics update after check")).not.toBeInTheDocument();
  });

  it("ignores a superseded response while reconciling the latest preview", async () => {
    const updates: Array<{
      request: PassiveLeverageRequest;
      resolve: (value: PassiveLeverageAnalysis) => void;
    }> = [];
    let initial = true;
    const onRun = vi.fn((request: PassiveLeverageRequest) => {
      if (initial) {
        initial = false;
        return Promise.resolve(result(request));
      }
      return new Promise<PassiveLeverageAnalysis>((resolve) => {
        updates.push({ request, resolve });
      });
    });

    render(
      <PassiveLeverageLab
        portfolioId="portfolio-1"
        benchmarkSymbol="SPY"
        benchmarkName="S&P 500 ETF proxy"
        replicaFundCount={3}
        onRun={onRun}
      />,
    );
    await screen.findByText("Scenario current");

    const exposure = screen.getByRole("slider", { name: "Passive exposure" });
    fireEvent.change(exposure, { target: { value: "1.1" } });
    await waitFor(() => expect(updates).toHaveLength(1));
    fireEvent.change(exposure, { target: { value: "1.4" } });

    act(() => updates[0].resolve(result(updates[0].request)));
    expect(screen.queryByText("110% exposure")).not.toBeInTheDocument();

    await waitFor(() => expect(updates).toHaveLength(2));
    act(() => updates[1].resolve(result(updates[1].request)));
    await screen.findByText("Scenario current");
    expect(screen.getByText("140% exposure")).toBeInTheDocument();
  });

  it("switches to the ETF path and rejects an out-of-range margin draft", async () => {
    const onRun = vi.fn(async (request: PassiveLeverageRequest) => result(request));
    render(
      <PassiveLeverageLab
        portfolioId="portfolio-1"
        benchmarkSymbol="SPY"
        benchmarkName="S&P 500 ETF proxy"
        replicaFundCount={3}
        onRun={onRun}
      />,
    );
    await screen.findByText("Scenario current");

    fireEvent.click(screen.getByRole("button", { name: /SPY ETF proxy/i }));
    await waitFor(() => expect(onRun).toHaveBeenCalledWith(
      { source: "benchmark", exposure: 1, annual_margin_rate: 0.06 },
      expect.any(AbortSignal),
    ));
    expect(screen.getByRole("button", { name: /SPY ETF proxy/i })).toHaveAttribute(
      "aria-pressed",
      "true",
    );

    fireEvent.change(screen.getByRole("spinbutton", { name: "Annual margin rate" }), {
      target: { value: "31" },
    });
    expect(screen.getByText("Enter an annual rate from 0% to 30%.")).toBeInTheDocument();
  });
});
