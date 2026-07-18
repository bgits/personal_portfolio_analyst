import type {
  DashboardData,
  FactorCompilation,
  PassiveReplicaCompilation,
} from "../types";

type JsonObject = Record<string, unknown>;

function object(value: unknown, label: string): JsonObject {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    throw new Error(`${label} response is not an object`);
  }
  return value as JsonObject;
}

function string(value: unknown, label: string): string {
  if (typeof value !== "string" || !value) throw new Error(`${label} is missing`);
  return value;
}

function finite(value: unknown, label: string): number {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error(`${label} must be finite`);
  }
  return value;
}

const durableStatuses = new Set(["queued", "running", "paused", "ready", "blocked", "failed"]);
const preparationStatuses = new Set([
  "not_started",
  "queued",
  "running",
  "paused",
  "ready",
  "partial",
  "action_required",
  "failed",
]);

function validateDurableCompilation(value: unknown, label: string): JsonObject {
  const compilation = object(value, label);
  string(compilation.id, `${label}.id`);
  string(compilation.portfolio_id, `${label}.portfolio_id`);
  if (!durableStatuses.has(String(compilation.status))) {
    throw new Error(`${label}.status is invalid`);
  }
  object(compilation.progress, `${label}.progress`);
  return compilation;
}

export function validateFactorCompilation(value: unknown): FactorCompilation {
  return validateDurableCompilation(value, "Factor compilation") as unknown as FactorCompilation;
}

export function validatePassiveReplicaCompilation(value: unknown): PassiveReplicaCompilation {
  return validateDurableCompilation(
    value,
    "Passive-replica compilation",
  ) as unknown as PassiveReplicaCompilation;
}

export function validateDashboardData(value: unknown): DashboardData {
  const dashboard = object(value, "Dashboard");
  const portfolio = object(dashboard.portfolio, "Dashboard.portfolio");
  string(portfolio.id, "Dashboard.portfolio.id");
  const holdings = dashboard.holdings;
  if (!Array.isArray(holdings) || holdings.length === 0) {
    throw new Error("Dashboard.holdings must contain normalized holdings");
  }
  const symbols = new Set<string>();
  let positiveValue = 0;
  for (const [index, rawHolding] of holdings.entries()) {
    const holding = object(rawHolding, `Dashboard.holdings[${index}]`);
    const symbol = string(holding.symbol, `Dashboard.holdings[${index}].symbol`).toUpperCase();
    if (symbols.has(symbol)) throw new Error(`Dashboard contains duplicate holding ${symbol}`);
    symbols.add(symbol);
    const marketValue = finite(
      holding.market_value,
      `Dashboard.holdings[${index}].market_value`,
    );
    if (marketValue > 0) positiveValue += marketValue;
  }
  if (positiveValue <= 0) throw new Error("Dashboard requires positive holding value");
  const concentration = object(dashboard.concentration, "Dashboard.concentration");
  finite(concentration.total_value, "Dashboard.concentration.total_value");
  if (dashboard.analysis_preparation !== null && dashboard.analysis_preparation !== undefined) {
    const preparation = object(dashboard.analysis_preparation, "Dashboard.analysis_preparation");
    if (!preparationStatuses.has(String(preparation.status))) {
      throw new Error("Dashboard.analysis_preparation.status is invalid");
    }
    if (!Array.isArray(preparation.tasks)) {
      throw new Error("Dashboard.analysis_preparation.tasks must be an array");
    }
  }
  return dashboard as unknown as DashboardData;
}
