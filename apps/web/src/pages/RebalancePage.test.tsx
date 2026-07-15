import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { runFactorRebalance } from "../api";
import { dashboardFixture } from "../test/dashboardFixture";
import { RebalancePage } from "./RebalancePage";

vi.mock("../api", () => ({ runFactorRebalance: vi.fn() }));

afterEach(cleanup);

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

  it("locks factor scenarios when exposure analysis is useful but rebalance evidence is incomplete", () => {
    const data = dashboardFixture();
    data.factor_analysis.gate = "partial_coverage";
    data.factor_analysis.completion_sleeves = 0;
    data.factor_analysis.rebalance_ready = false;
    data.factor_analysis.rebalance_detail = "Factor scenarios remain locked until every constrained factor has complete current-holding evidence.";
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

    expect(screen.getByText("Rebalance inputs incomplete")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Exposure analysis is available, but this portfolio is not scenario-ready." })).toBeInTheDocument();
    expect(screen.getByText(/Complete factor evidence exists for 1 of 2 constrained factors/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Run factor scenario" })).not.toBeInTheDocument();
    expect(runFactorRebalance).not.toHaveBeenCalled();
  });
});
