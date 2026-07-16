import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { runFactorRebalance } from "../api";
import { dashboardFixture } from "../test/dashboardFixture";
import { RebalancePage } from "./RebalancePage";

vi.mock("../api", () => ({ runFactorRebalance: vi.fn() }));

afterEach(cleanup);

function frontierFixture() {
  const data = dashboardFixture();
  data.risk = {
    ...data.risk,
    model: "historical_shrinkage_v1",
    coverage: 0.9,
    evidence: {
      ...data.risk.evidence,
      status: "historical_adjusted_returns",
      confidence: "medium",
      security_return_observations: 504,
      provider: "tiingo",
      estimator: "Ledoit-Wolf shrinkage",
      start_date: "2024-07-01",
      end_date: "2026-06-30",
      annualization_periods: 252,
      shrinkage: 0.12,
      exclusions: [{ symbol: "UNSUPPORTED", reason: "No historical return evidence." }],
    },
  };
  data.efficient_frontier = {
    available: true,
    gate: "ready",
    detail: "Synthetic ex-post frontier; historical arithmetic returns are not forecasts.",
    return_methodology: "Same-window annualized arithmetic mean of Tiingo adjusted-close simple returns",
    risk_free_rate: 0.04,
    weight_cap: 0.55,
    start_date: "2024-07-01",
    end_date: "2026-06-30",
    observations: 504,
    model: "historical_shrinkage_v1",
    points: [
      { volatility: 0.12, annual_return: 0.09, sharpe_ratio: 0.42 },
      { volatility: 0.13, annual_return: 0.105, sharpe_ratio: 0.50 },
      { volatility: 0.15, annual_return: 0.13, sharpe_ratio: 0.60 },
      { volatility: 0.18, annual_return: 0.16, sharpe_ratio: 0.67 },
      { volatility: 0.22, annual_return: 0.19, sharpe_ratio: 0.68 },
    ],
    portfolios: [
      {
        method: "current",
        label: "Current modeled portfolio",
        modeled_volatility: 0.19,
        annual_return: 0.145,
        sharpe_ratio: 0.55,
        turnover: 0,
        solver_success: true,
        solver_message: "Current modeled-universe allocation",
        target_weights: [
          { symbol: "AAA", current_weight: 2 / 3, target_weight: 2 / 3, change_weight: 0, change_value: 0 },
          { symbol: "BBB", current_weight: 1 / 3, target_weight: 1 / 3, change_weight: 0, change_value: 0 },
        ],
      },
      {
        method: "minimum_variance",
        label: "Minimum variance",
        modeled_volatility: 0.12,
        annual_return: 0.09,
        sharpe_ratio: 0.42,
        turnover: 0.2167,
        solver_success: true,
        solver_message: "Optimal",
        target_weights: [
          { symbol: "AAA", current_weight: 2 / 3, target_weight: 0.45, change_weight: -0.2167, change_value: -19_500 },
          { symbol: "BBB", current_weight: 1 / 3, target_weight: 0.55, change_weight: 0.2167, change_value: 19_500 },
        ],
      },
      {
        method: "maximum_sharpe",
        label: "Maximum Sharpe",
        modeled_volatility: 0.22,
        annual_return: 0.19,
        sharpe_ratio: 0.68,
        turnover: 0.1167,
        solver_success: true,
        solver_message: "Optimal",
        target_weights: [
          { symbol: "AAA", current_weight: 2 / 3, target_weight: 0.55, change_weight: -0.1167, change_value: -10_500 },
          { symbol: "BBB", current_weight: 1 / 3, target_weight: 0.45, change_weight: 0.1167, change_value: 10_500 },
        ],
      },
    ],
  };
  return data;
}

describe("RebalancePage efficient frontier", () => {
  it("compares current, minimum variance, and maximum Sharpe with linked allocation changes", () => {
    render(<RebalancePage data={frontierFixture()} />);

    expect(screen.getByRole("heading", { name: "Where your portfolio sits" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /historical efficient frontier/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /Current modeled portfolio/ })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText("504 shared returns")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Current modeled weights" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /Maximum Sharpe/ }));

    expect(screen.getByRole("tab", { name: /Maximum Sharpe/ })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("heading", { name: "What the full target changes" })).toBeInTheDocument();
    expect(screen.getAllByText(/10,500/)).toHaveLength(2);
    expect(screen.getByText("Full target, before costs")).toBeInTheDocument();
    expect(screen.getByText(/Historical security returns are not broker-verified account returns/)).toBeInTheDocument();
  });

  it("lets a keyboard-equivalent range control inspect every sampled frontier point", () => {
    render(<RebalancePage data={frontierFixture()} />);
    const scrubber = screen.getByRole("slider", { name: "Explore the efficient frontier" });

    expect(scrubber).toHaveAttribute("max", "4");
    fireEvent.change(scrubber, { target: { value: "3" } });

    expect(scrubber).toHaveAttribute("aria-valuetext", expect.stringContaining("Frontier portfolio 4 of 5"));
    expect(screen.getByText("16%")).toBeInTheDocument();
    fireEvent.keyDown(scrubber, { key: "Home" });
    expect(scrubber).toHaveAttribute("aria-valuetext", expect.stringContaining("Frontier portfolio 1 of 5"));
    fireEvent.keyDown(scrubber, { key: "ArrowRight" });
    expect(scrubber).toHaveAttribute("aria-valuetext", expect.stringContaining("Frontier portfolio 2 of 5"));
  });

  it("keeps explicit risk-only paths when historical return evidence is unavailable", () => {
    const data = dashboardFixture();
    data.optimizations = [{
      method: "gmv",
      label: "Minimum variance · 27% path",
      modeled_volatility: 0.14,
      turnover: 0.27,
      solver_success: true,
      solver_message: "Optimal",
      target_weights: [
        { symbol: "AAA", current_weight: 2 / 3, target_weight: 0.5, change_weight: -0.1667, change_value: -15_000 },
        { symbol: "BBB", current_weight: 1 / 3, target_weight: 0.5, change_weight: 0.1667, change_value: 15_000 },
      ],
    }];

    render(<RebalancePage data={data} />);

    expect(screen.getByText("Historical frontier unavailable")).toBeInTheDocument();
    expect(screen.getByText("Risk-only paths remain available.")).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "GMV" })).toBeChecked();
    expect(screen.queryByRole("heading", { name: "Where your portfolio sits" })).not.toBeInTheDocument();
  });
});

describe("RebalancePage factor guardrails", () => {
  beforeEach(() => vi.mocked(runFactorRebalance).mockReset());

  it("submits edited policy only on explicit run and preserves solver failure", async () => {
    const data = dashboardFixture();
    vi.mocked(runFactorRebalance).mockResolvedValue({
      available: false,
      solver_success: false,
      solver_message: "The policy is infeasible under the turnover budget.",
      policy: data.factor_analysis.default_policy,
      turnover: 0,
      estimated_sales: 0,
      estimated_gain: null,
      gain_estimate_coverage: 0,
      target_weights: [],
      exposures: [],
      constraint_checks: [],
      fixed_symbols: [],
      remaining_violations: [],
    });

    render(<RebalancePage data={data} />);
    fireEvent.click(screen.getByRole("radio", { name: "Factor guardrails" }));
    fireEvent.change(screen.getByLabelText("Maximum position weight percent"), {
      target: { value: "4" },
    });
    expect(runFactorRebalance).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Run factor scenario" }));

    await waitFor(() => expect(runFactorRebalance).toHaveBeenCalledTimes(1));
    expect(vi.mocked(runFactorRebalance).mock.calls[0][1].max_position_weight).toBe(0.04);
    expect(screen.getByText("No feasible target was returned.")).toBeInTheDocument();
    expect(screen.getByText(/infeasible under the turnover budget/i)).toBeInTheDocument();
    expect(screen.queryByText("Illustrative deltas")).not.toBeInTheDocument();
  });

  it("shows auditable constraints and sleeve target percentages on success", async () => {
    const data = dashboardFixture();
    vi.mocked(runFactorRebalance).mockResolvedValue({
      available: true,
      solver_success: true,
      solver_message: "Optimal",
      policy: data.factor_analysis.default_policy,
      turnover: 0.25,
      estimated_sales: 25_000,
      estimated_gain: null,
      gain_estimate_coverage: 0.6,
      target_weights: [
        {
          symbol: "CORE",
          name: "Diversified completion sleeve",
          profile_kind: "completion_sleeve",
          current_weight: 0,
          target_weight: 0.25,
          change_weight: 0.25,
          change_value: 25_000,
          estimated_gain: 0,
        },
      ],
      exposures: [
        {
          key: "growth",
          label: "Growth",
          current_score: 0.82,
          target_score: 0.25,
          lower_bound: -0.3,
          upper_bound: 0.3,
          status: "inside_band",
        },
      ],
      constraint_checks: [
        {
          key: "direct_security",
          label: "Largest direct-security position",
          target_value: 0.05,
          limit: 0.05,
          relation: "at_most",
          passed: true,
        },
      ],
      fixed_symbols: [],
      remaining_violations: [],
    });

    render(<RebalancePage data={data} />);
    fireEvent.click(screen.getByRole("radio", { name: "Factor guardrails" }));
    fireEvent.click(screen.getByRole("button", { name: "Run factor scenario" }));

    expect(await screen.findByRole("heading", { name: "Every enforced concentration check" })).toBeInTheDocument();
    expect(screen.getByText("Largest direct-security position")).toBeInTheDocument();
    expect(screen.getByText(/0% → 25% · Diversified completion sleeve/)).toBeInTheDocument();
    expect(screen.getByText("Unavailable")).toBeInTheDocument();
  });

  it("locks factor scenarios only when no fully evidenced scoped configuration exists", () => {
    const data = dashboardFixture();
    data.factor_analysis.gate = "partial_coverage";
    data.factor_analysis.completion_sleeves = 0;
    data.factor_analysis.rebalance_ready = false;
    data.factor_analysis.scenario_configurable = false;
    data.factor_analysis.scenario_detail = "No eligible completion destination has compatible evidence.";
    data.factor_analysis.completion_candidates = [];
    data.factor_analysis.default_policy.enabled_factor_keys = ["value"];
    data.factor_analysis.default_policy.completion_destination_symbols = [];
    data.factor_analysis.exposures[0] = {
      ...data.factor_analysis.exposures[0],
      gate: "partial_coverage",
      score_scope: "covered_holdings_only",
      status: null,
      coverage: {
        ...data.factor_analysis.exposures[0].coverage,
        covered_weight: 0.8,
        direct_weight: 0.6,
        returns_based_weight: 0.2,
        unavailable_weight: 0.2,
        unavailable_holdings: 1,
      },
    };

    render(<RebalancePage data={data} />);
    fireEvent.click(screen.getByRole("radio", { name: "Factor guardrails" }));

    expect(screen.getByText("Scoped scenario unavailable")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "The current evidence cannot support a fully specified factor scenario." })).toBeInTheDocument();
    expect(screen.getByText(/Complete factor evidence exists for 1 of 2 factors/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Run factor scenario" })).not.toBeInTheDocument();
    expect(runFactorRebalance).not.toHaveBeenCalled();
  });

  it("lets the user approve a compatible current fund for a partial-model scenario", async () => {
    const data = dashboardFixture();
    data.factor_analysis.gate = "partial_coverage";
    data.factor_analysis.rebalance_ready = false;
    data.factor_analysis.scenario_configurable = true;
    data.factor_analysis.default_policy.enabled_factor_keys = ["value"];
    data.factor_analysis.default_policy.completion_destination_symbols = [];
    data.factor_analysis.default_policy.sector_constraint_enabled = false;
    data.factor_analysis.default_policy.theme_constraint_enabled = false;
    data.factor_analysis.sector_constraint_available = false;
    data.factor_analysis.theme_constraint_available = false;
    data.factor_analysis.exposures[0] = {
      ...data.factor_analysis.exposures[0],
      gate: "missing_evidence",
      available: false,
      score: null,
      score_scope: "unavailable",
      status: null,
      coverage: {
        ...data.factor_analysis.exposures[0].coverage,
        covered_weight: 0,
        direct_weight: 0,
        returns_based_weight: 0,
        unavailable_weight: 1,
      },
    };
    data.factor_analysis.completion_candidates = [
      {
        symbol: "BBB",
        name: "Broad fund",
        profile_kind: "holding",
        instrument_kind: "fund",
        current_weight: 0.4,
        approval_kind: "current_holding",
        available_factor_keys: ["value"],
      },
    ];
    vi.mocked(runFactorRebalance).mockResolvedValue({
      available: false,
      solver_success: false,
      solver_message: "Synthetic infeasible result",
      policy: data.factor_analysis.default_policy,
      turnover: 0,
      estimated_sales: 0,
      estimated_gain: null,
      gain_estimate_coverage: 0,
      target_weights: [],
      exposures: [],
      constraint_checks: [],
      fixed_symbols: [],
      remaining_violations: [],
    });

    render(<RebalancePage data={data} />);
    fireEvent.click(screen.getByRole("radio", { name: "Factor guardrails" }));

    expect(screen.getByRole("checkbox", { name: "Constrain Growth" })).toBeDisabled();
    expect(screen.getByRole("checkbox", { name: "Enforce direct sector cap" })).toBeDisabled();
    const runButton = screen.getByRole("button", { name: "Run factor scenario" });
    expect(runButton).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox", { name: "Approve BBB as a completion destination" }));
    expect(runButton).toBeEnabled();
    fireEvent.click(runButton);

    await waitFor(() => expect(runFactorRebalance).toHaveBeenCalledTimes(1));
    expect(vi.mocked(runFactorRebalance).mock.calls[0][1]).toMatchObject({
      enabled_factor_keys: ["value"],
      completion_destination_symbols: ["BBB"],
      sector_constraint_enabled: false,
      theme_constraint_enabled: false,
    });
  });
});
