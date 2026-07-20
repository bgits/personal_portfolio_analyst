import { describe, expect, it } from "vitest";
import type { PassiveLeverageAnalysis } from "../types";
import { buildPassiveLeveragePreview } from "./passiveLeveragePreview";

function authoritativeResult(): PassiveLeverageAnalysis {
  return {
    source: "replica",
    source_symbol: "REPLICA",
    source_name: "Replica index",
    source_scope: "mixed_backcast_holdout",
    exposure: 1,
    annual_margin_rate: 0.06,
    borrowed_share: 0,
    portfolio_volatility: 0.18,
    source_volatility: 0.12,
    scenario_volatility: 0.12,
    volatility_match_exposure: 1.5,
    volatility_match_limited: false,
    portfolio_cumulative_return: 0.08,
    source_cumulative_return: 0.045,
    scenario_cumulative_return: 0.045,
    financing_drag: 0,
    portfolio_minus_scenario_return: 0.035,
    maximum_drawdown: -0.05,
    annualized_tracking_error: 0.06,
    start_date: "2024-01-02",
    end_date: "2024-01-04",
    observations: 2,
    phase_boundary_date: "2024-01-03",
    formula_version: "constant_exposure_margin_v1",
    methodology: "Constant exposure with user-supplied margin cost",
    detail: "Authoritative fixture.",
    limitations: [],
    points: [
      { observation_date: "2024-01-02", portfolio_cumulative_return: 0, source_cumulative_return: 0, scenario_cumulative_return: 0 },
      { observation_date: "2024-01-03", portfolio_cumulative_return: 0.06, source_cumulative_return: 0.1, scenario_cumulative_return: 0.1 },
      { observation_date: "2024-01-04", portfolio_cumulative_return: 0.08, source_cumulative_return: 0.045, scenario_cumulative_return: 0.045 },
    ],
  };
}

describe("buildPassiveLeveragePreview", () => {
  it.each([
    [0.75, 0.03468749999999998],
    [1, 0.04499999999999993],
    [1.5, 0.06351008883777198],
  ])("matches the backend formula at %s exposure", (exposure, expectedEndingReturn) => {
    const preview = buildPassiveLeveragePreview(authoritativeResult(), {
      source: "replica",
      exposure,
      annual_margin_rate: 0.06,
    });

    expect(preview).not.toBeNull();
    expect(preview?.points.at(-1)?.scenario_cumulative_return).toBeCloseTo(
      expectedEndingReturn,
      14,
    );
  });

  it("fails closed when the selected source does not match the authoritative basis", () => {
    expect(buildPassiveLeveragePreview(authoritativeResult(), {
      source: "benchmark",
      exposure: 1.5,
      annual_margin_rate: 0.06,
    })).toBeNull();
  });

  it("fails closed when the authoritative formula version is unsupported", () => {
    const result = authoritativeResult() as unknown as { formula_version: string };
    result.formula_version = "constant_exposure_margin_v2";

    expect(buildPassiveLeveragePreview(
      result as unknown as PassiveLeverageAnalysis,
      { source: "replica", exposure: 1.5, annual_margin_rate: 0.06 },
    )).toBeNull();
  });

  it("fails closed for invalid bounds, source wealth, and scenario wealth", () => {
    const result = authoritativeResult();
    expect(buildPassiveLeveragePreview(result, {
      source: "replica",
      exposure: 3.01,
      annual_margin_rate: 0.06,
    })).toBeNull();

    result.points[1].source_cumulative_return = -1;
    expect(buildPassiveLeveragePreview(result, {
      source: "replica",
      exposure: 1,
      annual_margin_rate: 0.06,
    })).toBeNull();

    result.points[1].source_cumulative_return = -0.9;
    expect(buildPassiveLeveragePreview(result, {
      source: "replica",
      exposure: 3,
      annual_margin_rate: 0.06,
    })).toBeNull();
  });
});
