import type { ReactNode } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  fetchDashboard,
  fetchPassiveReplicaCompilation,
  startPassiveReplicaCompilation,
} from "../api";
import { dashboardFixture } from "../test/dashboardFixture";
import type { PassiveLeverageAnalysis, PassiveReplicaCompilation } from "../types";
import { PassiveComparisonPage } from "./PassiveComparisonPage";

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

vi.mock("../api", () => ({
  fetchDashboard: vi.fn(),
  fetchPassiveReplicaCompilation: vi.fn(),
  startPassiveReplicaCompilation: vi.fn(),
}));

function readyCompilation(): PassiveReplicaCompilation {
  return {
    id: "replica-1",
    portfolio_id: "portfolio-1",
    status: "ready",
    stage: "complete",
    provider: "tiingo_french_public",
    catalog_version: "us_equity_index_proxies_v1",
    input_fingerprint: "daily-fingerprint",
    requested_at: "2026-07-15T14:00:00Z",
    started_at: "2026-07-15T14:00:01Z",
    completed_at: "2026-07-15T14:00:02Z",
    issue: null,
    progress: {
      total_symbols: 8,
      completed_symbols: 8,
      cached_symbols: 1,
      fetched_symbols: 7,
      active_symbol: null,
      completed_symbol_ids: ["SPY", "IWM", "IVE", "IVW", "QUAL", "MTUM", "USMV", "VYM"],
    },
    next_retry_at: null,
    prior_result_preserved: false,
    current_result: true,
  };
}

beforeEach(() => {
  vi.mocked(fetchDashboard).mockReset();
  vi.mocked(fetchPassiveReplicaCompilation).mockReset();
  vi.mocked(startPassiveReplicaCompilation).mockReset();
});

afterEach(cleanup);

describe("PassiveComparisonPage", () => {
  it("owns the passive-replica build workflow", async () => {
    const data = dashboardFixture();
    const completed = readyCompilation();
    const refreshed = dashboardFixture();
    refreshed.passive_replica_compilation = completed;
    vi.mocked(startPassiveReplicaCompilation).mockResolvedValue(completed);
    vi.mocked(fetchDashboard).mockResolvedValue(refreshed);
    const onData = vi.fn();

    render(<PassiveComparisonPage data={data} onData={onData} />);

    expect(screen.getByRole("heading", { name: "Could passive do the same job?" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /Build a comparable mix of index funds/i })).toBeInTheDocument();
    expect(screen.getByText(/This mix uses daily portfolio returns and public factor data/i)).toBeInTheDocument();
    const builderHeading = screen.getByRole("heading", { name: /Build a comparable mix of index funds/i });
    const unavailableHeading = screen.getByRole("heading", { name: "No validated passive replica yet" });
    expect(
      builderHeading.compareDocumentPosition(unavailableHeading)
      & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Build passive replica" }));

    await waitFor(() => expect(startPassiveReplicaCompilation).toHaveBeenCalledWith("portfolio-1", expect.any(AbortSignal)));
    await waitFor(() => expect(onData).toHaveBeenCalledWith(refreshed));
  });

  it("shows the completed comparison and its held-out path on the passive page", () => {
    const data = dashboardFixture();
    data.daily_returns.evidence_status = "hypothetical_historical";
    data.passive_replica = {
      ...data.passive_replica,
      available: true,
      gate: "ready",
      compilation_id: "replica-1",
      generated_at: "2026-07-15T14:00:00Z",
      as_of_date: "2026-07-10",
      evidence_status: "hypothetical_historical",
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
        { symbol: "IWM", name: "IWM", category: "U.S. small-cap broad market", weight: 0.65, official_url: "https://example.com/iwm" },
        { symbol: "MTUM", name: "MTUM", category: "U.S. momentum factor", weight: 0.35, official_url: "https://example.com/mtum" },
      ],
      factor_loadings: [
        { key: "market", label: "Market", portfolio_loading: 1.1, replica_loading: 1.02, difference: 0.08 },
        { key: "size", label: "Size", portfolio_loading: 0.25, replica_loading: 0.2, difference: 0.05 },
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
      points: [
        { observation_date: "2025-01-02", portfolio_cumulative_return: 0, replica_cumulative_return: 0, benchmark_cumulative_return: 0, portfolio_volatility_matched_to_replica_cumulative_return: 0 },
        { observation_date: "2025-04-02", portfolio_cumulative_return: 0.12, replica_cumulative_return: 0.1, benchmark_cumulative_return: 0.08, portfolio_volatility_matched_to_replica_cumulative_return: 0.1 },
      ],
      full_points: [
        { observation_date: "2024-01-02", portfolio_cumulative_return: 0, replica_cumulative_return: 0, benchmark_cumulative_return: 0, portfolio_volatility_matched_to_replica_cumulative_return: 0 },
        { observation_date: "2025-01-02", portfolio_cumulative_return: 0.18, replica_cumulative_return: 0.16, benchmark_cumulative_return: 0.12, portfolio_volatility_matched_to_replica_cumulative_return: 0.17 },
        { observation_date: "2025-04-02", portfolio_cumulative_return: 0.32, replica_cumulative_return: 0.28, benchmark_cumulative_return: 0.21, portfolio_volatility_matched_to_replica_cumulative_return: 0.29 },
      ],
    };

    const onRunPassiveLeverage = vi.fn(
      () => new Promise<PassiveLeverageAnalysis>(() => undefined),
    );
    render(
      <PassiveComparisonPage
        data={data}
        onData={vi.fn()}
        onRunPassiveLeverage={onRunPassiveLeverage}
      />,
    );

    const riskTestHeading = screen.getByRole("heading", { name: "How close does passive get at the risk you choose?" });
    const comparisonContext = screen.getByText("About this comparison").closest("details");
    const holdoutMetrics = screen.getByLabelText("Passive replica holdout diagnostics");
    const builderHeading = screen.getByRole("heading", { name: "Demo passive mix" });
    expect(screen.queryByRole("heading", { name: "How much of the portfolio could a small passive mix reproduce?" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Passive replica comparison" })).toHaveClass("sr-only");
    expect(comparisonContext).not.toHaveAttribute("open");
    expect(
      riskTestHeading.compareDocumentPosition(comparisonContext as Node)
      & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      (comparisonContext as Node).compareDocumentPosition(holdoutMetrics)
      & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      holdoutMetrics.compareDocumentPosition(builderHeading)
      & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    fireEvent.click(screen.getByText("About this comparison"));
    expect(comparisonContext).toHaveAttribute("open");
    expect(screen.getByText(/matched to the illustrative portfolio using an earlier period/i)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Selected index proxies" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /IWM.*65%/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Full history" })).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByRole("button", { name: "Holdout only" }));
    expect(screen.getByText(/63 held-out observations, rebased to zero/)).toBeInTheDocument();
  });

  it("keeps durable proxy progress visible while quota-paused", () => {
    const data = dashboardFixture();
    data.passive_replica_compilation = {
      ...readyCompilation(),
      id: "replica-paused",
      status: "paused",
      stage: "market_data",
      completed_at: null,
      issue: {
        code: "provider_rate_limited",
        message: "Tiingo request capacity is paused.",
        stage: "market_data",
        retryable: true,
      },
      progress: {
        total_symbols: 8,
        completed_symbols: 2,
        cached_symbols: 1,
        fetched_symbols: 1,
        active_symbol: "IVE",
        completed_symbol_ids: ["SPY", "IWM"],
      },
      next_retry_at: "2026-07-16T00:00:05Z",
      current_result: false,
    };

    render(<PassiveComparisonPage data={data} onData={vi.fn()} />);

    expect(screen.getByRole("button", { name: "Waiting for quota reset" })).toBeDisabled();
    expect(screen.getByText("2 of 8")).toBeInTheDocument();
    expect(screen.getByText("1 reused · 1 fetched")).toBeInTheDocument();
    expect(screen.getByText(/Resumes automatically after/)).toBeInTheDocument();
  });
});
