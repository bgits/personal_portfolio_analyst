import type { TearSheetAvailabilityStatus, TearSheetMetric } from "../types";

const DECISION_METRIC_ORDER = [
  // Did active management add value, and what did that edge cost in risk?
  "active_return",
  "alpha",
  "sharpe",
  "max_drawdown",
  "annualized_volatility",
  "information_ratio",
  "beta",
  // What absolute result and supporting efficiency accompanied that edge?
  "cagr",
  "cumulative_return",
  "calmar_ratio",
  // How benchmark-like was the strategy, and is the result persistent?
  "correlation",
  "r_squared",
  "treynor_ratio",
  "probabilistic_sharpe",
  "rolling_sharpe",
  "rolling_beta",
  // Supporting downside, distribution, and period diagnostics.
  "current_drawdown",
  "recovery_factor",
  "ulcer_index",
  "average_drawdown",
  "longest_drawdown_days",
  "average_drawdown_days",
  "historical_expected_shortfall_95",
  "historical_var_95",
  "tail_ratio",
  "skew",
  "excess_kurtosis",
  "expected_yearly_return",
  "expected_monthly_return",
  "expected_daily_return",
  "positive_year_rate",
  "positive_quarter_rate",
  "positive_month_rate",
  "positive_day_rate",
  "average_up_month",
  "average_down_month",
  "monthly_gain_to_pain_ratio",
  "gain_to_pain_ratio",
  "payoff_ratio",
  "profit_factor",
  "common_sense_ratio",
  "cpc_index",
  "outlier_win_ratio",
  "outlier_loss_ratio",
  "max_consecutive_positive_days",
  "max_consecutive_negative_days",
  // Assumptions and unsupported metrics remain visible but do not lead the decision.
  "risk_free_rate_assumption",
  "sortino",
  "omega",
  "rolling_sortino",
  "time_in_market",
  "kelly_criterion",
  "risk_of_ruin",
] as const;

const DECISION_METRIC_RANK = new Map<string, number>(
  DECISION_METRIC_ORDER.map((key, index) => [key, index]),
);

const CORE_DECISION_METRICS = new Set<string>(DECISION_METRIC_ORDER.slice(0, 7));

const STATUS_LABELS: Record<TearSheetAvailabilityStatus, string> = {
  available: "Available",
  insufficient_history: "Insufficient history",
  missing_benchmark: "Aligned benchmark unavailable",
  missing_risk_free: "Risk-free series not attached",
  missing_target: "Target return not attached",
  not_derivable: "Not derivable",
};

export function tearSheetStatusLabel(status: TearSheetAvailabilityStatus): string {
  return STATUS_LABELS[status];
}

export function orderTearSheetMetrics(metrics: TearSheetMetric[]): TearSheetMetric[] {
  return metrics
    .map((metric, sourceIndex) => ({ metric, sourceIndex }))
    .sort((left, right) => {
      const leftRank = DECISION_METRIC_RANK.get(left.metric.key) ?? Number.MAX_SAFE_INTEGER;
      const rightRank = DECISION_METRIC_RANK.get(right.metric.key) ?? Number.MAX_SAFE_INTEGER;
      return leftRank - rightRank || left.sourceIndex - right.sourceIndex;
    })
    .map(({ metric }) => metric);
}

export function isCoreDecisionMetric(key: string): boolean {
  return CORE_DECISION_METRICS.has(key);
}
