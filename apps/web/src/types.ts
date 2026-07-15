export type PageKey = "overview" | "risk" | "rebalance" | "performance" | "data";

export interface PortfolioRecord {
  id: string;
  name: string;
  source_label: string;
  snapshot_date: string;
  created_at: string;
  is_demo: boolean;
}

export interface Capability {
  key: string;
  label: string;
  available: boolean;
  status: string;
  detail: string;
}

export interface ValidationIssue {
  code: string;
  severity: "critical" | "high" | "medium" | "low";
  message: string;
  field?: string;
  row?: number;
}

export type CashFlowResolution = "deposit" | "withdrawal" | "non_external";

export interface CashFlowReviewCandidate {
  id: string;
  date: string;
  amount: string | null;
  direction: "deposit" | "withdrawal" | "unknown";
  rule: string | null;
}

export interface CashFlowReviewPreview {
  input_kind: "fidelity_activity" | "reviewed_candidates";
  total_candidates: number;
  accepted_external_flows: number;
  resolved_non_external: number;
  review_candidates: CashFlowReviewCandidate[];
}

export interface HoldingMetric {
  symbol: string;
  name: string;
  quantity: number;
  price: number | null;
  market_value: number;
  cost_basis: number | null;
  security_type: string;
  price_as_of: string | null;
  supported: boolean;
  exclusion_reason: string | null;
  weight: number;
  volatility: number | null;
  risk_contribution: number | null;
  modeled_capital_share: number | null;
  risk_share_delta: number | null;
  weighted_average_correlation: number | null;
}

export interface RiskEvidence {
  status: "unavailable" | "assumption_based_proxy" | "historical_adjusted_returns";
  confidence: "low" | "medium" | "high" | null;
  security_return_observations: number;
  provider: string | null;
  estimator: string | null;
  start_date: string | null;
  end_date: string | null;
  annualization_periods: number | null;
  shrinkage: number | null;
  observed_inputs: string[];
  assumed_inputs: string[];
  limitations: string[];
  exclusions: Array<{ symbol: string; reason: string }>;
}

export interface RiskStressScenario {
  key: string;
  label: string;
  kind: "instantaneous_shock";
  shock: number;
  affected_symbols: string[];
  affected_weight: number;
  portfolio_impact: number;
  value_impact: number;
  ending_value: number;
  detail: string;
}

export interface RiskMatrix {
  symbols: string[];
  correlation: number[][];
  covariance: number[][];
  total_modeled_assets: number;
  default_display_asset_count: number;
  default_displayed_modeled_value_share: number;
}

export interface RiskSummary {
  available: boolean;
  model: string;
  modeled_volatility: number | null;
  effective_risk_contributors: number | null;
  coverage: number;
  detail: string;
  largest_contributor_symbol: string | null;
  largest_contributor_share: number | null;
  largest_contributor_delta: number | null;
  diversification_benefit: number | null;
  evidence: RiskEvidence;
  matrix: RiskMatrix | null;
  stress_scenarios: RiskStressScenario[];
}

export interface SecurityHistorySyncResult {
  status: "refreshed" | "cached" | "partial" | "disabled" | "no_assets" | "failed";
  provider: string;
  requested_assets: number;
  refreshed_assets: number;
  cached_assets: number;
  failed_assets: number;
  deferred_assets: number;
  detail: string;
  issue_code: string | null;
}

export interface AllocationSlice {
  label: string;
  value: number;
  weight: number;
}

export interface WeightTarget {
  symbol: string;
  current_weight: number;
  target_weight: number;
  change_weight: number;
  change_value: number;
}

export interface OptimizationResult {
  method: string;
  label: string;
  modeled_volatility: number;
  turnover: number;
  solver_success: boolean;
  solver_message: string;
  target_weights: WeightTarget[];
}

export interface PerformancePoint {
  period_end: string;
  period_return: number;
  cumulative_return: number;
  benchmark_cumulative_return: number | null;
}

export interface DailyReturnPoint {
  valuation_date: string;
  account_value: string | number;
  external_flow: string | number;
  daily_return: number | null;
  cumulative_return: number;
  evidence_status: "initial_value" | "daily_valuation" | "modified_dietz_estimate";
}

export interface DailyReturnSeries {
  available: boolean;
  evidence_status: "unavailable" | "cash_flow_reviewed" | "modified_dietz_estimate";
  methodology: string;
  detail: string;
  observations: number;
  return_observations: number;
  external_flow_dates: number;
  start_date: string | null;
  end_date: string | null;
  annualized_volatility: number | null;
  max_drawdown: number | null;
  points: DailyReturnPoint[];
  issues: ValidationIssue[];
}

export interface BenchmarkReturnPoint {
  valuation_date: string;
  price_as_of: string;
  daily_return: number | null;
  cumulative_return: number;
}

export interface BenchmarkSeries {
  available: boolean;
  symbol: string;
  name: string;
  provider: string;
  methodology: string;
  detail: string;
  observations: number;
  return_observations: number;
  start_date: string | null;
  end_date: string | null;
  points: BenchmarkReturnPoint[];
}

export type TearSheetMetricFormat = "percent" | "ratio" | "count" | "days";

export type TearSheetAvailabilityStatus =
  | "available"
  | "insufficient_history"
  | "missing_benchmark"
  | "missing_risk_free"
  | "missing_target"
  | "not_derivable";

export interface TearSheetMetric {
  key: string;
  label: string;
  group: string;
  value: number | null;
  format: TearSheetMetricFormat;
  status: TearSheetAvailabilityStatus;
  detail: string;
}

export interface TearSheetTrailingReturn {
  key: string;
  label: string;
  start_date: string | null;
  end_date: string | null;
  return_value: number | null;
  observations: number;
  annualized: boolean;
  status: TearSheetAvailabilityStatus;
  detail: string;
}

export interface TearSheetDailyPoint {
  valuation_date: string;
  cumulative_return: number;
  drawdown: number;
  benchmark_cumulative_return: number | null;
  benchmark_drawdown: number | null;
  active_daily_return: number | null;
  cumulative_active_return: number | null;
  volatility_matched_cumulative_return: number | null;
  rolling_beta_126: number | null;
  rolling_beta_252: number | null;
  rolling_return_252: number | null;
  rolling_volatility_63: number | null;
  rolling_volatility_126: number | null;
  benchmark_rolling_volatility_126: number | null;
  rolling_sharpe_126: number | null;
  benchmark_rolling_sharpe_126: number | null;
}

export interface TearSheetCalendarReturn {
  period_end: string;
  year: number;
  month: number | null;
  return_value: number;
  observations: number;
  is_partial: boolean;
}

export interface TearSheetDrawdown {
  started: string;
  trough: string;
  recovered: string | null;
  depth: number;
  days_to_trough: number;
  recovery_days: number | null;
  total_days: number;
  ongoing: boolean;
}

export interface TearSheetDistribution {
  horizon: string;
  label: string;
  observations: number;
  status: "available" | "insufficient_history";
  detail: string;
  minimum: number | null;
  q1: number | null;
  median: number | null;
  q3: number | null;
  maximum: number | null;
}

export interface TearSheetHistogramBin {
  lower_bound: number;
  upper_bound: number;
  count: number;
}

export interface TearSheetCalendarComparison {
  period_end: string;
  year: number;
  month: number | null;
  strategy_return: number;
  benchmark_return: number;
  arithmetic_active_return: number;
  geometric_active_return: number;
  multiplier: number | null;
  outcome: "won" | "lost" | "tied";
  observations: number;
  is_partial: boolean;
}

export interface TearSheetComparisonHistogramBin {
  lower_bound: number;
  upper_bound: number;
  strategy_count: number;
  benchmark_count: number;
}

export interface TearSheetExtreme {
  horizon: string;
  direction: "best" | "worst";
  period_end: string;
  return_value: number;
  is_partial: boolean;
}

export interface TearSheetGate {
  key: string;
  label: string;
  available: boolean;
  detail: string;
  affected_metrics: string[];
}

export interface TearSheet {
  available: boolean;
  comparison_available: boolean;
  comparison_detail: string;
  evidence_status: "unavailable" | "cash_flow_reviewed" | "modified_dietz_estimate";
  methodology: string;
  detail: string;
  start_date: string | null;
  end_date: string | null;
  observations: number;
  metrics: TearSheetMetric[];
  benchmark_metrics: TearSheetMetric[];
  trailing_returns: TearSheetTrailingReturn[];
  benchmark_trailing_returns: TearSheetTrailingReturn[];
  daily_points: TearSheetDailyPoint[];
  monthly_returns: TearSheetCalendarReturn[];
  annual_returns: TearSheetCalendarReturn[];
  monthly_comparisons: TearSheetCalendarComparison[];
  annual_comparisons: TearSheetCalendarComparison[];
  worst_drawdowns: TearSheetDrawdown[];
  distributions: TearSheetDistribution[];
  monthly_histogram: TearSheetHistogramBin[];
  comparison_monthly_histogram: TearSheetComparisonHistogramBin[];
  extremes: TearSheetExtreme[];
  gates: TearSheetGate[];
}

export interface DashboardData {
  portfolio: PortfolioRecord;
  concentration: {
    total_value: number;
    holding_count: number;
    largest_symbol: string;
    largest_weight: number;
    top_five_weight: number;
    effective_holdings: number;
  };
  risk: RiskSummary;
  holdings: HoldingMetric[];
  allocation: AllocationSlice[];
  optimizations: OptimizationResult[];
  performance: {
    available: boolean;
    methodology: string;
    detail: string;
    periods: number;
    cumulative_return: number | null;
    annualized_return: number | null;
    annualized_volatility: number | null;
    max_drawdown: number | null;
    benchmark_return: number | null;
    points: PerformancePoint[];
  };
  daily_returns: DailyReturnSeries;
  benchmark: BenchmarkSeries;
  tear_sheet: TearSheet;
  capabilities: Capability[];
  validation_issues: ValidationIssue[];
  generated_at: string;
}
