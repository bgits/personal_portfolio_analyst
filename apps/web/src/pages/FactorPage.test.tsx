import type { ReactNode } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  fetchDashboard,
  fetchFactorCompilation,
  fetchPassiveReplicaCompilation,
  importFactorModel,
  startFactorCompilation,
  startPassiveReplicaCompilation,
} from "../api";
import { dashboardFixture } from "../test/dashboardFixture";
import type { FactorCompilation, PassiveReplicaCompilation } from "../types";
import { FactorPage } from "./FactorPage";

vi.mock("recharts", () => {
  const Container = ({ children }: { children?: ReactNode }) => <div>{children}</div>;
  const Empty = () => null;
  return {
    CartesianGrid: Empty,
    Legend: Empty,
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
  fetchFactorCompilation: vi.fn(),
  fetchPassiveReplicaCompilation: vi.fn(),
  importFactorModel: vi.fn(),
  startFactorCompilation: vi.fn(),
  startPassiveReplicaCompilation: vi.fn(),
}));

function blockedCompilation(overrides: Partial<FactorCompilation> = {}): FactorCompilation {
  return {
    id: "compilation-1",
    portfolio_id: "portfolio-1",
    status: "blocked",
    stage: "provider_preflight",
    provider: "unconfigured",
    model_id: "style_factor_proxy_v1",
    formula_version: "pending_provider_formula",
    snapshot_fingerprint: "snapshot-fingerprint",
    requested_at: "2026-07-14T18:30:00Z",
    started_at: "2026-07-14T18:30:00Z",
    completed_at: "2026-07-14T18:30:01Z",
    progress: {
      total_holdings: 77,
      completed_holdings: 0,
      covered_holdings: 0,
      coverage: 0,
      direct_estimates: 0,
      returns_based_estimates: 0,
      provided_estimates: 0,
      unavailable_estimates: 0,
      factor_coverage: [],
    },
    issues: [{
      code: "factor_provider_not_configured",
      message: "Configure a governed factor evidence provider before generating analysis.",
      stage: "provider_preflight",
      retryable: false,
      symbol: null,
      scope: "analysis",
    }],
    analysis_ready: false,
    rebalance_ready: false,
    previous_model_preserved: false,
    current_model: false,
    ...overrides,
  };
}

beforeEach(() => {
  vi.mocked(fetchDashboard).mockReset();
  vi.mocked(fetchFactorCompilation).mockReset();
  vi.mocked(fetchPassiveReplicaCompilation).mockReset();
  vi.mocked(importFactorModel).mockReset();
  vi.mocked(startFactorCompilation).mockReset();
  vi.mocked(startPassiveReplicaCompilation).mockReset();
});

afterEach(cleanup);

describe("FactorPage", () => {
  it("shows the completed replica weights and held-out time series on Factors", () => {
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
        { symbol: "IWM", name: "IWM", category: "U.S. small-cap broad market", weight: 0.65, official_url: "https://example.com/iwm" },
        { symbol: "MTUM", name: "MTUM", category: "U.S. momentum factor", weight: 0.35, official_url: "https://example.com/mtum" },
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
      full_period_metrics: [],
      full_points: [
        { observation_date: "2024-01-02", portfolio_cumulative_return: 0, replica_cumulative_return: 0, benchmark_cumulative_return: 0, portfolio_volatility_matched_to_replica_cumulative_return: 0 },
        { observation_date: "2025-01-02", portfolio_cumulative_return: 0.18, replica_cumulative_return: 0.16, benchmark_cumulative_return: 0.12, portfolio_volatility_matched_to_replica_cumulative_return: 0.17 },
        { observation_date: "2025-04-02", portfolio_cumulative_return: 0.32, replica_cumulative_return: 0.28, benchmark_cumulative_return: 0.21, portfolio_volatility_matched_to_replica_cumulative_return: 0.29 },
      ],
    };

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByRole("heading", { name: "Component weights and complete return path" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "2 selected proxies" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /IWM.*65%/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /MTUM.*35%/ })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Portfolio, passive replica, and SPY" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Full history" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText(/Jan 2, 2024 – Apr 2, 2025 · dashed before weights froze, solid afterward/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Holdout only" }));
    expect(screen.getByText(/63 held-out observations, rebased to zero/)).toBeInTheDocument();
  });

  it("explains and explicitly starts the historical passive-replica workflow", async () => {
    const data = dashboardFixture();
    const completed: PassiveReplicaCompilation = {
      id: "replica-1",
      portfolio_id: data.portfolio.id,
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
    const refreshed = dashboardFixture();
    refreshed.passive_replica_compilation = completed;
    vi.mocked(startPassiveReplicaCompilation).mockResolvedValue(completed);
    vi.mocked(fetchDashboard).mockResolvedValue(refreshed);
    const onData = vi.fn();

    render(<FactorPage data={data} onData={onData} />);

    expect(screen.getByRole("heading", { name: /Approximate the portfolio with standard index proxies/i })).toBeInTheDocument();
    expect(screen.getByText(/Current Factors scores describe today/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Build passive replica" }));

    await waitFor(() => expect(startPassiveReplicaCompilation).toHaveBeenCalledWith("portfolio-1", expect.any(AbortSignal)));
    await waitFor(() => expect(onData).toHaveBeenCalledWith(refreshed));
  });

  it("labels the proxy and lets keyboard-accessible rows change the driver rail", () => {
    render(<FactorPage data={dashboardFixture()} onData={vi.fn()} />);

    expect(
      screen.getByText("This is a style-factor proxy, not licensed MSCI Barra output."),
    ).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Growth" })).toBeInTheDocument();
    const valueRow = screen.getByRole("button", { name: /Value/ });
    fireEvent.click(valueRow);
    expect(valueRow).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("heading", { name: "Value" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Refresh factor analysis" })).toBeInTheDocument();
    expect(screen.getByText(/Advanced · Attach external factor evidence/)).toBeInTheDocument();
  });

  it("explains every factor summary metric with accessible tooltips", () => {
    render(<FactorPage data={dashboardFixture()} onData={vi.fn()} />);

    const coverageHelp = screen.getByRole("button", {
      name: "Explain lowest factor coverage",
    });
    const scoresHelp = screen.getByRole("button", { name: "Explain factors with scores" });
    const bandsHelp = screen.getByRole("button", { name: "Explain outside review bands" });
    const sleevesHelp = screen.getByRole("button", { name: "Explain scenario destinations" });

    expect(screen.getByRole("region", { name: "Factor analysis summary" })).toBeInTheDocument();
    expect(screen.getAllByRole("tooltip")).toHaveLength(4);
    expect(coverageHelp).toHaveAccessibleDescription(/smallest share of positive portfolio value/i);
    expect(scoresHelp).toHaveAccessibleDescription(/Partial scores count here/i);
    expect(bandsHelp).toHaveAccessibleDescription(/fully covered factor scores/i);
    expect(sleevesHelp).toHaveAccessibleDescription(/never approved automatically/i);

    const coverageTooltip = document.getElementById(
      coverageHelp.getAttribute("aria-describedby")!,
    );
    fireEvent.focus(coverageHelp);
    expect(coverageTooltip).toHaveClass("is-visible");
    fireEvent.keyDown(coverageHelp, { key: "Escape" });
    expect(coverageTooltip).not.toHaveClass("is-visible");
    fireEvent.click(coverageHelp);
    expect(coverageTooltip).toHaveClass("is-visible");
    fireEvent.blur(coverageHelp);
    expect(coverageTooltip).not.toHaveClass("is-visible");
  });

  it("surfaces versioned source lineage and each source effective date", () => {
    render(<FactorPage data={dashboardFixture()} onData={vi.fn()} />);

    expect(screen.getByRole("region", { name: "Factor source lineage" })).toBeInTheDocument();
    expect(screen.getByText("Synthetic direct characteristics")).toBeInTheDocument();
    expect(screen.getByText(/direct-fixture-v1 · Evidence through Jul 10, 2026/)).toBeInTheDocument();
    expect(screen.getByText("Synthetic return loadings")).toBeInTheDocument();
    expect(screen.getByText(/returns-fixture-v1 · Evidence through Jun 30, 2026/)).toBeInTheDocument();
  });

  it("shows factor-specific direct and returns-based coverage with driver evidence labels", () => {
    render(<FactorPage data={dashboardFixture()} onData={vi.fn()} />);

    expect(screen.getByRole("region", { name: /Growth evidence: Direct characteristic 60%/ })).toBeInTheDocument();
    expect(screen.getByText("Direct characteristic")).toBeInTheDocument();
    expect(screen.getByText("Returns-based estimate")).toBeInTheDocument();
    expect(screen.getByText("60% · 1 holding")).toBeInTheDocument();
    expect(screen.getByText("40% · 1 holding")).toBeInTheDocument();
    expect(screen.getByText("60% weight · Direct")).toBeInTheDocument();
    expect(screen.getByText("40% weight · Returns-based")).toBeInTheDocument();
  });

  it("labels a partial score as covered-holdings-only and omits a policy-band state", () => {
    const data = dashboardFixture();
    const growth = data.factor_analysis.exposures[0];
    data.factor_analysis = {
      ...data.factor_analysis,
      available: true,
      gate: "partial_coverage",
      exposures: [{
        ...growth,
        available: true,
        gate: "partial_coverage",
        score: 0.51,
        score_scope: "covered_holdings_only",
        status: null,
        coverage: {
          covered_weight: 0.85,
          direct_weight: 0.6,
          returns_based_weight: 0.25,
          provided_weight: 0,
          unavailable_weight: 0.15,
          direct_holdings: 1,
          returns_based_holdings: 1,
          provided_holdings: 0,
          unavailable_holdings: 1,
        },
      }],
    };

    render(<FactorPage data={data} onData={vi.fn()} />);

    const row = screen.getByRole("button", { name: /Growth.*Covered holdings only/ });
    expect(row).toHaveClass("factor-row--partial");
    expect(row).not.toHaveTextContent("Above band");
    expect(screen.getByText(/This score describes the 85% of positive portfolio value/)).toBeInTheDocument();
    expect(screen.getByText("15% · 1 holding")).toBeInTheDocument();
  });

  it("keeps an unavailable factor visible without inventing a score", () => {
    const data = dashboardFixture();
    const growth = data.factor_analysis.exposures[0];
    data.factor_analysis = {
      ...data.factor_analysis,
      available: true,
      gate: "partial_coverage",
      exposures: [{
        ...growth,
        available: false,
        gate: "missing_evidence",
        score: null,
        score_scope: "unavailable",
        status: null,
        coverage: {
          covered_weight: 0,
          direct_weight: 0,
          returns_based_weight: 0,
          provided_weight: 0,
          unavailable_weight: 1,
          direct_holdings: 0,
          returns_based_holdings: 0,
          provided_holdings: 0,
          unavailable_holdings: 2,
        },
        positive_drivers: [],
        negative_drivers: [],
      }],
    };

    render(<FactorPage data={data} onData={vi.fn()} />);

    const row = screen.getByRole("button", { name: /Growth.*Unavailable/ });
    expect(row).toHaveClass("factor-row--unavailable");
    expect(row).toHaveTextContent("—");
    expect(screen.getByText(/No score is shown because 100% of positive portfolio value lacks supported growth evidence/)).toBeInTheDocument();
  });

  it("labels legacy attached evidence as a provided model without asserting its method", () => {
    const data = dashboardFixture();
    const growth = data.factor_analysis.exposures[0];
    data.factor_analysis.exposures = [{
      ...growth,
      coverage: {
        covered_weight: 1,
        direct_weight: 0,
        returns_based_weight: 0,
        provided_weight: 1,
        unavailable_weight: 0,
        direct_holdings: 0,
        returns_based_holdings: 0,
        provided_holdings: 2,
        unavailable_holdings: 0,
      },
      positive_drivers: growth.positive_drivers.map((driver) => ({
        ...driver,
        evidence_kind: "provided_model",
      })),
      negative_drivers: [],
    }];

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getAllByText("Provided model").length).toBeGreaterThan(0);
    expect(screen.getByText(/does not assert whether its inputs are direct characteristics or returns-based estimates/)).toBeInTheDocument();
    expect(screen.queryByText("Direct characteristic")).not.toBeInTheDocument();
  });

  it("makes automated generation primary and keeps current model gaps in advanced evidence", () => {
    const data = dashboardFixture();
    data.factor_analysis = {
      ...data.factor_analysis,
      available: false,
      gate: "incomplete_coverage",
      detail: "Weighted scores require complete coverage.",
      coverage: 0.6,
      exposures: [],
      sectors: [],
      themes: [],
      countries: [],
      exclusions: [
        { symbol: "BBB", name: "Beta", weight: 0.4, reason: "No matching profile" },
      ],
    };

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByRole("heading", { name: "Generate factor analysis" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate factor analysis" })).toBeInTheDocument();
    expect(screen.getByText(/Advanced · Attach external factor evidence/).closest("details")).not.toHaveAttribute("open");
    expect(screen.queryByText("Current factor posture")).not.toBeInTheDocument();

    fireEvent.click(screen.getByText(/Advanced · Attach external factor evidence/));
    expect(screen.getByRole("heading", { name: /Attach versioned security exposures/i })).toBeInTheDocument();
    expect(screen.getByText(/BBB · 40% · No matching profile/)).toBeInTheDocument();
  });

  it("shows a preflight blocker without marking unvisited stages complete", () => {
    const data = dashboardFixture();
    data.factor_analysis = { ...data.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    data.factor_compilation = blockedCompilation();

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByRole("heading", { name: "Action required" })).toBeInTheDocument();
    expect(screen.getByText("Source check").closest("li")).toHaveClass("factor-stage--issue");
    expect(screen.getByText("Evidence compilation").closest("li")).toHaveClass("factor-stage--pending");
    expect(screen.getByText("Configure a governed factor evidence provider before generating analysis.")).toBeInTheDocument();
    expect(screen.getByText("Formula not acquired").closest("p")).toHaveTextContent(
      "Formula not acquired · Run stopped before validated provider output.",
    );
    expect(screen.queryByText("pending_provider_formula")).not.toBeInTheDocument();
  });

  it("keeps factor-specific run coverage visible when a compilation cannot attach a model", () => {
    const data = dashboardFixture();
    data.factor_analysis = { ...data.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    data.factor_compilation = blockedCompilation({
      progress: {
        total_holdings: 3,
        completed_holdings: 3,
        covered_holdings: 2,
        coverage: 0.65,
        direct_estimates: 1,
        returns_based_estimates: 1,
        provided_estimates: 0,
        unavailable_estimates: 1,
        factor_coverage: [{
          key: "value",
          available: true,
          gate: "partial_coverage",
          coverage: {
            covered_weight: 0.65,
            direct_weight: 0.4,
            returns_based_weight: 0.25,
            provided_weight: 0,
            unavailable_weight: 0.35,
            direct_holdings: 1,
            returns_based_holdings: 1,
            provided_holdings: 0,
            unavailable_holdings: 1,
          },
        }],
      },
    });

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByRole("region", { name: "Run evidence coverage by factor" })).toBeInTheDocument();
    expect(screen.getByText("Run evidence by factor")).toBeInTheDocument();
    expect(screen.getByText("Holdings with any score")).toBeInTheDocument();
    expect(screen.queryByText("Resolved holdings")).not.toBeInTheDocument();
    expect(screen.getByText("65% resolved")).toBeInTheDocument();
    expect(screen.getByText("40% direct · 25% returns-based · 35% unavailable")).toBeInTheDocument();
  });

  it("does not invent completed stages when a recovered failed job has no failure-stage detail", () => {
    const data = dashboardFixture();
    data.factor_compilation = blockedCompilation({
      status: "failed",
      stage: "complete",
      issues: [{
        code: "service_restarted",
        message: "The API restarted before factor compilation completed.",
        stage: "complete",
        retryable: true,
        symbol: null,
        scope: "run",
      }],
    });

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByText("Queued").closest("li")).toHaveClass("factor-stage--pending");
    expect(screen.getByText("Complete").closest("li")).toHaveClass("factor-stage--issue");
  });

  it("keeps valid analysis visible and says when a failed refresh preserved it", () => {
    const data = dashboardFixture();
    data.factor_compilation = blockedCompilation({
      analysis_ready: true,
      rebalance_ready: true,
      previous_model_preserved: true,
    });

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByText("Previous analysis preserved.")).toBeInTheDocument();
    expect(screen.getByText("Current factor posture")).toBeInTheDocument();
    expect(screen.getAllByText("Ready")).toHaveLength(2);
  });

  it("explains why a ready exposure analysis may not yet support rebalancing", () => {
    const data = dashboardFixture();
    data.factor_compilation = blockedCompilation({
      status: "ready",
      stage: "complete",
      formula_version: "factor_formula_v1",
      issues: [],
      analysis_ready: true,
      rebalance_ready: false,
      current_model: true,
    });

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByText("Exposure analysis is ready.")).toBeInTheDocument();
    expect(screen.getByText(/fully evidenced subset can be configured in Rebalance Lab/i)).toBeInTheDocument();
  });

  it("keeps a completion-sleeve gap under rebalance blockers while analysis stays ready", () => {
    const data = dashboardFixture();
    data.factor_analysis.scenario_configurable = false;
    data.factor_analysis.completion_candidates = [];
    data.factor_compilation = blockedCompilation({
      status: "ready",
      stage: "complete",
      formula_version: "factor_formula_v1",
      analysis_ready: true,
      rebalance_ready: false,
      current_model: true,
      issues: [{
        code: "completion_sleeves_unavailable",
        message: "Expanded factor rebalancing needs at least one governed destination profile.",
        stage: "complete",
        retryable: false,
        symbol: null,
        scope: "rebalance",
      }],
    });

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByRole("heading", { name: "Analysis ready" })).toBeInTheDocument();
    expect(screen.getByText("Rebalance blockers")).toBeInTheDocument();
    expect(screen.queryByText("Analysis blockers")).not.toBeInTheDocument();
    expect(screen.getByText(/Rebalance capability required/)).toBeInTheDocument();
    expect(screen.getByText("Current factor posture")).toBeInTheDocument();
  });

  it("labels unresolved evidence as a gap after analysis is ready", () => {
    const data = dashboardFixture();
    data.factor_compilation = blockedCompilation({
      status: "ready",
      stage: "complete",
      formula_version: "factor_formula_v1",
      analysis_ready: true,
      current_model: true,
      issues: [{
        code: "growth_unavailable",
        message: "Growth evidence is unavailable for 100% of positive portfolio value.",
        stage: "complete",
        retryable: false,
        symbol: null,
        scope: "analysis",
      }],
    });

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByText("Analysis gaps")).toBeInTheDocument();
    expect(screen.getByText(/Current evidence gap/)).toBeInTheDocument();
    expect(screen.queryByText("Analysis blockers")).not.toBeInTheDocument();
  });

  it("states the public-source and normalized-provider privacy boundaries", () => {
    render(<FactorPage data={dashboardFixture()} onData={vi.fn()} />);

    expect(screen.getByText(/Tiingo only a symbol and requested date range/)).toBeInTheDocument();
    expect(screen.getByText(/French factor library receives no portfolio data/)).toBeInTheDocument();
    expect(screen.getByText(/Position values, weights, quantities, and cost basis stay local/)).toBeInTheDocument();
  });

  it("labels a ready compilation as superseded when it is no longer the current model", () => {
    const data = dashboardFixture();
    data.factor_compilation = blockedCompilation({
      status: "ready",
      stage: "complete",
      formula_version: "factor_formula_v1",
      issues: [],
      analysis_ready: true,
      rebalance_ready: true,
      current_model: false,
    });

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByText("Previous run")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Ready run · superseded" })).toBeInTheDocument();
    expect(screen.getByText("Superseded")).toBeInTheDocument();
    expect(screen.getByText("This ready run is no longer the current model.")).toBeInTheDocument();
    expect(screen.queryByText("Latest run")).not.toBeInTheDocument();
  });

  it("locks every manual attachment control while automation is active", () => {
    const data = dashboardFixture();
    data.factor_compilation = blockedCompilation({
      status: "queued",
      stage: "queued",
      started_at: null,
      completed_at: null,
      issues: [],
    });

    render(<FactorPage data={data} onData={vi.fn()} />);
    fireEvent.click(screen.getByText(/Advanced · Attach external factor evidence/));

    expect(screen.getByText(/Manual evidence attachment unlocks when this run finishes/)).toBeInTheDocument();
    expect(screen.getByText("Formula pending provider output")).toBeInTheDocument();
    expect(screen.getByLabelText(/Choose factor profile CSV/i)).toBeDisabled();
    expect(screen.getByDisplayValue("Synthetic factor fixture")).toBeDisabled();
    expect(screen.getByDisplayValue("2026-07-10")).toBeDisabled();
    expect(screen.getByRole("button", { name: "Automated compilation in progress" })).toBeDisabled();
  });

  it("disables automated generation while external evidence is being attached", async () => {
    const data = dashboardFixture();
    data.factor_analysis = { ...data.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    vi.mocked(importFactorModel).mockImplementation(() => new Promise(() => undefined));

    render(<FactorPage data={data} onData={vi.fn()} />);
    fireEvent.click(screen.getByText(/Advanced · Attach external factor evidence/));
    fireEvent.change(screen.getByLabelText(/Choose factor profile CSV/i), {
      target: { files: [new File(["synthetic"], "factor.csv", { type: "text/csv" })] },
    });
    fireEvent.click(screen.getByRole("button", { name: "Attach factor evidence" }));

    await waitFor(() => expect(importFactorModel).toHaveBeenCalledTimes(1));
    expect(screen.getByRole("button", { name: "Attaching external evidence…" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Validating profile…" })).toBeDisabled();
  });

  it("syncs an immediate blocker to the parent dashboard so it survives a remount", async () => {
    const data = dashboardFixture();
    data.factor_analysis = { ...data.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    const blocked = blockedCompilation();
    const refreshed = { ...data, factor_compilation: blocked };
    const onData = vi.fn();
    vi.mocked(startFactorCompilation).mockResolvedValue(blocked);
    vi.mocked(fetchDashboard).mockResolvedValue(refreshed);

    const firstRender = render(<FactorPage data={data} onData={onData} />);
    fireEvent.click(screen.getByRole("button", { name: "Generate factor analysis" }));

    await waitFor(() => expect(startFactorCompilation).toHaveBeenCalledWith("portfolio-1", expect.any(AbortSignal)));
    expect(await screen.findByRole("heading", { name: "Action required" })).toBeInTheDocument();
    expect(fetchFactorCompilation).not.toHaveBeenCalled();
    await waitFor(() => expect(fetchDashboard).toHaveBeenCalledWith("portfolio-1", expect.any(AbortSignal)));
    expect(onData).toHaveBeenCalledWith(refreshed);

    firstRender.unmount();
    render(<FactorPage data={refreshed} onData={vi.fn()} />);
    expect(screen.getByRole("heading", { name: "Action required" })).toBeInTheDocument();
  });

  it("syncs a blocker returned while polling before unlocking replacement controls", async () => {
    const data = dashboardFixture();
    data.factor_analysis = { ...data.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    const queued = blockedCompilation({
      status: "queued",
      stage: "queued",
      started_at: null,
      completed_at: null,
      issues: [],
    });
    const blocked = blockedCompilation();
    const refreshed = { ...data, factor_compilation: blocked };
    const onData = vi.fn();
    vi.mocked(startFactorCompilation).mockResolvedValue(queued);
    vi.mocked(fetchFactorCompilation).mockResolvedValue(blocked);
    vi.mocked(fetchDashboard).mockResolvedValue(refreshed);

    render(<FactorPage data={data} onData={onData} />);
    fireEvent.click(screen.getByRole("button", { name: "Generate factor analysis" }));

    await waitFor(() => expect(fetchFactorCompilation).toHaveBeenCalledWith("compilation-1", expect.any(AbortSignal)), { timeout: 2_000 });
    await waitFor(() => expect(onData).toHaveBeenCalledWith(refreshed));
    expect(screen.getByRole("heading", { name: "Action required" })).toBeInTheDocument();
  });

  it("polls an active run and refreshes the dashboard when it becomes ready", async () => {
    const data = dashboardFixture();
    data.factor_analysis = { ...data.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    const queued = blockedCompilation({
      status: "queued",
      stage: "queued",
      started_at: null,
      completed_at: null,
      issues: [],
    });
    const ready = blockedCompilation({
      status: "ready",
      stage: "complete",
      formula_version: "factor_formula_v1",
      completed_at: "2026-07-14T18:31:00Z",
      progress: {
        total_holdings: 77,
        completed_holdings: 77,
        covered_holdings: 77,
        coverage: 1,
        direct_estimates: 650,
        returns_based_estimates: 120,
        provided_estimates: 0,
        unavailable_estimates: 0,
        factor_coverage: [],
      },
      issues: [],
      analysis_ready: true,
      rebalance_ready: true,
      current_model: true,
    });
    const refreshed = dashboardFixture();
    refreshed.factor_compilation = ready;
    const onData = vi.fn();
    vi.mocked(startFactorCompilation).mockResolvedValue(queued);
    vi.mocked(fetchFactorCompilation).mockResolvedValue(ready);
    vi.mocked(fetchDashboard).mockResolvedValue(refreshed);

    render(<FactorPage data={data} onData={onData} />);
    fireEvent.click(screen.getByRole("button", { name: "Generate factor analysis" }));

    expect(await screen.findByRole("button", { name: "Compiling factor evidence…" })).toBeDisabled();
    await waitFor(() => expect(fetchFactorCompilation).toHaveBeenCalledWith("compilation-1", expect.any(AbortSignal)), { timeout: 2_000 });
    await waitFor(() => expect(fetchDashboard).toHaveBeenCalledWith("portfolio-1", expect.any(AbortSignal)));
    expect(onData).toHaveBeenCalledWith(refreshed);
  });

  it("shows durable proxy progress and locks the action while quota-paused", () => {
    const data = dashboardFixture();
    data.passive_replica_compilation = {
      id: "replica-paused",
      portfolio_id: data.portfolio.id,
      status: "paused",
      stage: "market_data",
      provider: "tiingo_french_public",
      catalog_version: "us_equity_index_proxies_v1",
      input_fingerprint: "daily-fingerprint",
      requested_at: "2026-07-15T23:32:00Z",
      started_at: "2026-07-15T23:32:01Z",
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
      prior_result_preserved: false,
      current_result: false,
    };

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByRole("button", { name: "Waiting for quota reset" })).toBeDisabled();
    expect(screen.getByText("2 of 8")).toBeInTheDocument();
    expect(screen.getByText("1 reused · 1 fetched")).toBeInTheDocument();
    expect(screen.getByText(/Resumes automatically after/)).toBeInTheDocument();
  });

  it("cancels an in-flight generation request when the portfolio changes", async () => {
    const first = dashboardFixture();
    first.factor_analysis = { ...first.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    let requestSignal: AbortSignal | undefined;
    vi.mocked(startFactorCompilation).mockImplementation((_portfolioId, signal) => {
      requestSignal = signal;
      return new Promise<FactorCompilation>(() => undefined);
    });
    const { rerender } = render(<FactorPage data={first} onData={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Generate factor analysis" }));
    await waitFor(() => expect(requestSignal).toBeDefined());

    const second = dashboardFixture();
    second.portfolio = { ...second.portfolio, id: "portfolio-2" };
    rerender(<FactorPage data={second} onData={vi.fn()} />);

    expect(requestSignal?.aborted).toBe(true);
  });

  it("clears a selected private file when the portfolio changes", () => {
    const first = dashboardFixture();
    first.factor_analysis = { ...first.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    const { rerender } = render(<FactorPage data={first} onData={vi.fn()} />);
    fireEvent.click(screen.getByText(/Advanced · Attach external factor evidence/));
    const file = new File(["synthetic"], "portfolio-one.csv", { type: "text/csv" });
    fireEvent.change(screen.getByLabelText(/Choose factor profile CSV/i), {
      target: { files: [file] },
    });
    expect(screen.getByText("portfolio-one.csv")).toBeInTheDocument();

    const second = dashboardFixture();
    second.portfolio = {
      ...second.portfolio,
      id: "portfolio-2",
      snapshot_date: "2026-07-11",
    };
    second.factor_analysis = { ...second.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    rerender(<FactorPage data={second} onData={vi.fn()} />);
    fireEvent.click(screen.getByText(/Advanced · Attach external factor evidence/));

    expect(screen.getByText("Choose factor profile CSV")).toBeInTheDocument();
    expect(screen.getByDisplayValue("2026-07-11")).toBeInTheDocument();
  });
});
