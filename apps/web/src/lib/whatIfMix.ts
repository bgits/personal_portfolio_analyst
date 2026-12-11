import type { EfficientFrontierPoint, TearSheetMetric, WhatIfMixOutcome } from "../types";

/** Round weights to one decimal so that they total exactly 100 (largest remainder). */
export function roundWeightsToHundred(weights: number[]): string[] {
  const total = weights.reduce((sum, value) => sum + value, 0);
  if (total <= 0) return weights.map(() => "0");
  const scaled = weights.map((value) => (value / total) * 1000);
  const floors = scaled.map((value) => Math.floor(value));
  let remainder = 1000 - floors.reduce((sum, value) => sum + value, 0);
  const order = scaled
    .map((value, index) => ({ index, fraction: value - floors[index] }))
    .sort((a, b) => b.fraction - a.fraction);
  for (const { index } of order) {
    if (remainder <= 0) break;
    floors[index] += 1;
    remainder -= 1;
  }
  return floors.map((value) => (value / 10).toString());
}

/** The simulation runs on the local analysis server from cached prices; no market data is fetched. */
export function simulationErrorMessage(reason: unknown): string {
  if (reason instanceof TypeError || (reason instanceof Error && /failed to fetch|networkerror|load failed/i.test(reason.message))) {
    return "The local analysis server is not reachable, so the mix could not be re-simulated. No market data is fetched for this; restart the app and try again.";
  }
  return reason instanceof Error && reason.message ? reason.message : "Could not simulate that mix";
}

/** Return per unit of ulcer index: CAGR divided by the ulcer index, both over the same window. */
export function returnPerUlcer(cagr: number | null | undefined, ulcer: number | null | undefined): number | null {
  if (cagr == null || ulcer == null || !Number.isFinite(cagr) || !Number.isFinite(ulcer) || ulcer <= 1e-12) return null;
  return cagr / ulcer;
}

export function outcomeFromMetrics(metrics: TearSheetMetric[]): WhatIfMixOutcome {
  const byKey = new Map(metrics.map((metric) => [metric.key, metric.value]));
  const ulcer = byKey.get("ulcer_index") ?? null;
  const cagr = byKey.get("cagr") ?? null;
  return {
    ulcer_index: ulcer,
    return_per_ulcer: returnPerUlcer(cagr, ulcer),
    cagr,
    max_drawdown: byKey.get("max_drawdown") ?? null,
    annualized_volatility: byKey.get("annualized_volatility") ?? null,
  };
}

export function interpolateFrontierReturn(points: EfficientFrontierPoint[], volatility: number): number | null {
  const sorted = points.filter((point) => point.kind === "frontier").slice().sort((a, b) => a.volatility - b.volatility);
  if (!sorted.length) return null;
  if (volatility <= sorted[0].volatility) return sorted[0].annual_return;
  const last = sorted[sorted.length - 1];
  if (volatility >= last.volatility) return last.annual_return;
  for (let index = 1; index < sorted.length; index += 1) {
    const left = sorted[index - 1];
    const right = sorted[index];
    if (volatility <= right.volatility) {
      const span = right.volatility - left.volatility;
      const t = span > 0 ? (volatility - left.volatility) / span : 0;
      return left.annual_return + t * (right.annual_return - left.annual_return);
    }
  }
  return last.annual_return;
}
