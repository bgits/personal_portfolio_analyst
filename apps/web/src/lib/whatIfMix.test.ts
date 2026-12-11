import { describe, expect, it } from "vitest";
import { interpolateFrontierReturn, outcomeFromMetrics, returnPerUlcer, roundWeightsToHundred, simulationErrorMessage } from "./whatIfMix";

describe("roundWeightsToHundred", () => {
  it("rounds to one decimal and totals exactly 100", () => {
    const rounded = roundWeightsToHundred([0.747, 0.099, 0.081, 0.074]).map(Number);
    expect(rounded.reduce((sum, value) => sum + value, 0)).toBe(100);
    expect(rounded).toEqual([74.6, 9.9, 8.1, 7.4]);
  });

  it("rescales weights that do not total one", () => {
    expect(roundWeightsToHundred([30, 30])).toEqual(["50", "50"]);
    expect(roundWeightsToHundred([0, 0])).toEqual(["0", "0"]);
  });
});

describe("simulationErrorMessage", () => {
  it("explains a network failure without implying a data download", () => {
    expect(simulationErrorMessage(new TypeError("Failed to fetch"))).toMatch(/local analysis server is not reachable/);
    expect(simulationErrorMessage(new Error("Weights must sum to 100%"))).toBe("Weights must sum to 100%");
    expect(simulationErrorMessage("x")).toBe("Could not simulate that mix");
  });
});

describe("ulcer helpers", () => {
  it("divides CAGR by the ulcer index and guards zero", () => {
    expect(returnPerUlcer(0.12, 0.06)).toBeCloseTo(2);
    expect(returnPerUlcer(0.12, 0)).toBeNull();
    expect(returnPerUlcer(null, 0.06)).toBeNull();
    const outcome = outcomeFromMetrics([
      { key: "cagr", label: "CAGR", group: "return", value: 0.1, format: "percent", status: "available", detail: "" },
      { key: "ulcer_index", label: "Ulcer index", group: "drawdown", value: 0.05, format: "percent", status: "available", detail: "" },
    ]);
    expect(outcome.return_per_ulcer).toBeCloseTo(2);
    expect(outcome.max_drawdown).toBeNull();
  });

  it("interpolates the frontier return at a volatility", () => {
    const points = [
      { id: "a", kind: "frontier" as const, volatility: 0.1, annual_return: 0.05, sharpe_ratio: null, turnover: 0, weights: [] },
      { id: "b", kind: "frontier" as const, volatility: 0.2, annual_return: 0.15, sharpe_ratio: null, turnover: 0, weights: [] },
    ];
    expect(interpolateFrontierReturn(points, 0.15)).toBeCloseTo(0.1);
    expect(interpolateFrontierReturn(points, 0.05)).toBeCloseTo(0.05);
    expect(interpolateFrontierReturn([], 0.1)).toBeNull();
  });
});
