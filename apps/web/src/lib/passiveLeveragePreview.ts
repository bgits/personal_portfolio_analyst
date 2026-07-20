import type {
  PassiveLeverageAnalysis,
  PassiveLeveragePoint,
  PassiveLeverageRequest,
} from "../types";

const TRADING_PERIODS_PER_YEAR = 252;
const MINIMUM_EXPOSURE = 0.25;
const MAXIMUM_EXPOSURE = 3;
const MINIMUM_MARGIN_RATE = 0;
const MAXIMUM_MARGIN_RATE = 0.3;

export interface PassiveLeveragePreview {
  source: PassiveLeverageRequest["source"];
  exposure: number;
  annualMarginRate: number;
  points: PassiveLeveragePoint[];
}

function finiteInRange(value: number, minimum: number, maximum: number): boolean {
  return Number.isFinite(value) && value >= minimum && value <= maximum;
}

/**
 * Derive a transient chart-only path from the latest authoritative response.
 * Metrics and settled results continue to come exclusively from the backend.
 */
export function buildPassiveLeveragePreview(
  result: PassiveLeverageAnalysis,
  request: PassiveLeverageRequest,
): PassiveLeveragePreview | null {
  if (
    result.formula_version !== "constant_exposure_margin_v1"
    || result.source !== request.source
    || !finiteInRange(request.exposure, MINIMUM_EXPOSURE, MAXIMUM_EXPOSURE)
    || !finiteInRange(request.annual_margin_rate, MINIMUM_MARGIN_RATE, MAXIMUM_MARGIN_RATE)
    || result.points.length < 2
  ) return null;

  const borrowedShare = Math.max(request.exposure - 1, 0);
  const periodicMarginRate = (1 + request.annual_margin_rate)
    ** (1 / TRADING_PERIODS_PER_YEAR) - 1;
  let priorSourceWealth = 1 + result.points[0].source_cumulative_return;
  let scenarioWealth = 1;

  if (!Number.isFinite(priorSourceWealth) || priorSourceWealth <= 0) return null;

  const points: PassiveLeveragePoint[] = [{
    ...result.points[0],
    scenario_cumulative_return: 0,
  }];

  for (const point of result.points.slice(1)) {
    const sourceWealth = 1 + point.source_cumulative_return;
    if (!Number.isFinite(sourceWealth) || sourceWealth <= 0) return null;

    const sourceReturn = sourceWealth / priorSourceWealth - 1;
    const scenarioReturn = request.exposure * sourceReturn
      - borrowedShare * periodicMarginRate;
    if (!Number.isFinite(scenarioReturn) || scenarioReturn <= -1) return null;

    scenarioWealth *= 1 + scenarioReturn;
    if (!Number.isFinite(scenarioWealth) || scenarioWealth <= 0) return null;

    points.push({
      ...point,
      scenario_cumulative_return: scenarioWealth - 1,
    });
    priorSourceWealth = sourceWealth;
  }

  return {
    source: request.source,
    exposure: request.exposure,
    annualMarginRate: request.annual_margin_rate,
    points,
  };
}
