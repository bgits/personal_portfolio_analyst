export type PageKey =
  | "home"
  | "performance"
  | "risk"
  | "exposures"
  | "passive-comparison"
  | "transition"
  | "data";

export type PerformanceRange = "all" | "1y" | "3y" | "5y";

export interface PortfolioRecord {
  id: string;
  name: string;
  source_label: string;
  snapshot_date: string;
  created_at: string;
  is_demo: boolean;
  revision_number: number;
  updated_at: string | null;
}

export interface ProviderReadiness {
  market_data_configured: boolean;
  factor_source_configured: boolean;
  detail: string;
  unavailable_capabilities: string[];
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
  reused_resolution?: CashFlowResolution;
}

export interface CashFlowReviewPreview {
  input_kind: "fidelity_activity" | "reviewed_candidates";
  total_candidates: number;
  accepted_external_flows: number;
  resolved_non_external: number;
  review_candidates: CashFlowReviewCandidate[];
}

export interface PortfolioUpdatePreview {
  portfolio_id: string;
  portfolio_name: string;
  current_revision_number: number;
  next_revision_number: number;
  preview_fingerprint: string;
  current_date_range: { start_date: string | null; end_date: string | null };
  proposed_date_range: { start_date: string | null; end_date: string | null };
  overlapping_valuation_dates: number;
  added_valuation_dates: number;
  holdings_added: string[];
  holdings_removed: string[];
  holdings_changed: string[];
  reused_cash_flow_decisions: number;
  new_cash_flow_decisions: number;
  factor_analysis_invalidated: boolean;
  passive_replica_invalidated: boolean;
}

export interface PortfolioUpdateResult {
  dashboard: DashboardData;
  changes: PortfolioUpdatePreview;
}

export interface PortfolioRevisionSummary {
  revision_number: number;
  snapshot_date: string;
  accepted_at: string;
  current: boolean;
}

export interface HoldingMetric {
  symbol: string;
  name: string;
  quantity: number;
  price: number | null;
  market_value: number;
  cost_basis: number | null;
  security_type: string;
  source_security_type: string | null;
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
  history_exceptions: Array<{
    symbol: string;
    reason: string;
    portfolio_weight: number;
    price_observations: number;
    standard_price_observations: number;
    shared_price_observations: number;
  }>;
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

export type BenchmarkStressGate =
  | "ready"
  | "partial_coverage"
  | "insufficient_coverage"
  | "missing_benchmark"
  | "no_non_cash"
  | "invalid_portfolio";

export interface BenchmarkStressRequest {
  shock: number;
}

export interface BenchmarkStressHolding {
  symbol: string;
  name: string;
  market_value: number;
  portfolio_weight: number;
  beta: number;
  estimated_return: number;
  value_impact: number;
  portfolio_impact: number;
  observations: number;
  observation_start_date: string;
  observation_end_date: string;
  loss_floor_applied: boolean;
}

export interface BenchmarkStressExclusion {
  symbol: string;
  name: string;
  portfolio_weight: number;
  reason: string;
}

export interface BenchmarkStressAnalysis {
  available: boolean;
  gate: BenchmarkStressGate;
  benchmark_symbol: string;
  benchmark_name: string;
  benchmark_provider: string;
  shock: number;
  methodology: string;
  detail: string;
  beta_coverage: number;
  modeled_weight: number;
  unchanged_weight: number;
  cash_weight: number;
  portfolio_beta: number | null;
  portfolio_impact: number | null;
  relative_impact: number | null;
  value_impact: number | null;
  ending_value: number | null;
  minimum_observations: number;
  drivers: BenchmarkStressHolding[];
  exclusions: BenchmarkStressExclusion[];
  limitations: string[];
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
  benchmark_stress: BenchmarkStressAnalysis | null;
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

export interface EfficientFrontierPoint {
  id: string;
  kind: "frontier" | "feasible";
  volatility: number;
  annual_return: number;
  sharpe_ratio: number | null;
  turnover: number;
  weights: number[];
}

export interface EfficientFrontierPortfolio {
  method: "current" | "minimum_variance" | "maximum_sharpe" | "risk_parity";
  label: string;
  modeled_volatility: number;
  annual_return: number;
  sharpe_ratio: number | null;
  turnover: number;
  solver_success: boolean;
  solver_message: string;
  target_weights: WeightTarget[];
}

export interface EfficientFrontierAnalysis {
  available: boolean;
  gate:
    | "ready"
    | "missing_historical_returns"
    | "insufficient_return_dispersion"
    | "solver_failed"
    | "risk_unavailable";
  detail: string;
  return_methodology: string;
  risk_free_rate: number;
  weight_cap: number | null;
  start_date: string | null;
  end_date: string | null;
  observations: number;
  model: string | null;
  symbols: string[];
  current_weights: number[];
  modeled_value: number;
  points: EfficientFrontierPoint[];
  feasible_portfolios: EfficientFrontierPoint[];
  portfolios: EfficientFrontierPortfolio[];
  candidate_symbols: string[];
  candidate_exclusions: Array<{ symbol: string; reason: string }>;
}

export interface FrontierCandidateRequest {
  symbols: string[];
}

export interface BlackLittermanView {
  symbol: string;
  expected_return: number;
  confidence: number;
}

export interface BlackLittermanRequest {
  views: BlackLittermanView[];
}

export interface ReturnViewImportResult {
  row_count: number;
  view_count: number;
  views: BlackLittermanView[];
  warnings: string[];
}

export interface ReturnViewHandoffCreateResult {
  handoff_id: string;
  status: "pending";
  codex_url: string;
  expires_at: string;
  row_count: number;
  view_count: number;
}

export interface ReturnViewHandoffStatus {
  handoff_id: string;
  status: "pending" | "completed";
  expires_at: string;
  row_count: number;
  view_count: number;
  views: BlackLittermanView[];
  warnings: string[];
  detail: string;
}

export interface BlackLittermanAllocationRow {
  symbol: string;
  current_weight: number;
  prior_return: number;
  view_return: number | null;
  confidence: number | null;
  posterior_return: number;
  target_weight: number;
  change_weight: number;
  change_value: number;
}

export interface BlackLittermanAnalysis {
  available: boolean;
  gate:
    | "ready"
    | "missing_historical_returns"
    | "insufficient_view_signal"
    | "solver_failed";
  detail: string;
  methodology: string;
  risk_free_rate: number;
  tau: number;
  weight_cap: number | null;
  start_date: string | null;
  end_date: string | null;
  observations: number;
  model: string | null;
  modeled_value: number;
  view_count: number;
  posterior_expected_return: number | null;
  modeled_volatility: number | null;
  sharpe_ratio: number | null;
  turnover: number;
  solver_success: boolean;
  solver_message: string;
  frontier: EfficientFrontierAnalysis | null;
  allocations: BlackLittermanAllocationRow[];
  exclusions: RiskEvidence["exclusions"];
  history_exceptions: RiskEvidence["history_exceptions"];
}

export type FactorKey =
  | "beta"
  | "size"
  | "momentum"
  | "residual_volatility"
  | "liquidity"
  | "value"
  | "growth"
  | "quality"
  | "leverage"
  | "dividend_yield";

export type FactorBandStatus = "inside_band" | "above_band" | "below_band";

export type FactorGate =
  | "ready"
  | "partial_coverage"
  | "missing_evidence"
  | "incomplete_coverage"
  | "stale_evidence"
  | "long_only_scope"
  | "invalid_portfolio";

export type FactorEvidenceKind =
  | "direct_characteristic"
  | "returns_based"
  | "provided_model"
  | "unavailable";

export interface FactorEvidenceCoverage {
  covered_weight: number;
  direct_weight: number;
  returns_based_weight: number;
  provided_weight: number;
  unavailable_weight: number;
  direct_holdings: number;
  returns_based_holdings: number;
  provided_holdings: number;
  unavailable_holdings: number;
}

export interface FactorBand {
  key: FactorKey;
  label: string;
  direction: string;
  lower_bound: number;
  upper_bound: number;
}

export interface FactorDriver {
  symbol: string;
  name: string;
  portfolio_weight: number;
  security_exposure: number;
  contribution: number;
  evidence_kind: FactorEvidenceKind;
}

export interface FactorExposure extends FactorBand {
  available: boolean;
  gate: FactorGate;
  score: number | null;
  score_scope: "full_portfolio" | "covered_holdings_only" | "unavailable";
  status: FactorBandStatus | null;
  coverage: FactorEvidenceCoverage;
  positive_drivers: FactorDriver[];
  negative_drivers: FactorDriver[];
}

export interface FactorGroupExposure {
  label: string;
  weight: number;
}

export interface FactorExclusion {
  symbol: string;
  name: string;
  weight: number;
  reason: string;
}

export interface FactorPolicy {
  label: string;
  max_position_weight: number;
  max_sector_weight: number;
  max_theme_weight: number;
  min_completion_weight: number;
  max_completion_sleeve_weight: number;
  turnover_limit: number;
  enabled_factor_keys: FactorKey[];
  completion_destination_symbols: string[];
  sector_constraint_enabled: boolean;
  theme_constraint_enabled: boolean;
  factor_bands: FactorBand[];
}

export interface FactorCompletionCandidate {
  symbol: string;
  name: string;
  profile_kind: "holding" | "completion_sleeve";
  instrument_kind: "equity" | "fund" | "cash" | "fixed_income" | "derivative" | "unknown";
  current_weight: number;
  approval_kind: "current_holding" | "reviewed_completion_profile";
  available_factor_keys: FactorKey[];
}

export interface FactorSourceReference {
  source_label: string;
  source_version: string;
  as_of_date: string | null;
  retrieved_at: string | null;
}

export interface FactorAnalysis {
  available: boolean;
  gate: FactorGate;
  model_id: string;
  methodology: string;
  detail: string;
  source_label: string;
  as_of_date: string | null;
  benchmark: string;
  centering: string;
  coverage: number;
  profile_count: number;
  completion_sleeves: number;
  rebalance_ready: boolean;
  rebalance_detail: string;
  scenario_configurable: boolean;
  scenario_detail: string;
  sector_constraint_available: boolean;
  theme_constraint_available: boolean;
  completion_candidates: FactorCompletionCandidate[];
  source_manifest: FactorSourceReference[];
  exposures: FactorExposure[];
  sectors: FactorGroupExposure[];
  themes: FactorGroupExposure[];
  countries: FactorGroupExposure[];
  exclusions: FactorExclusion[];
  risk_attribution_available: boolean;
  risk_attribution_detail: string;
  default_policy: FactorPolicy;
}

export type FactorCompilationStatus = "queued" | "running" | "paused" | "ready" | "blocked" | "failed";

export type FactorCompilationStage =
  | "queued"
  | "provider_preflight"
  | "provider_request"
  | "validation"
  | "persistence"
  | "complete";

export interface FactorCompilationProgress {
  total_holdings: number;
  completed_holdings: number;
  covered_holdings: number;
  coverage: number;
  direct_estimates: number;
  returns_based_estimates: number;
  provided_estimates: number;
  unavailable_estimates: number;
  factor_coverage: FactorCoverage[];
  cached_holdings?: number;
  fetched_holdings?: number;
  completed_symbol_ids?: string[];
}

export interface FactorCoverage {
  key: FactorKey;
  available: boolean;
  gate: FactorGate;
  coverage: FactorEvidenceCoverage;
}

export interface FactorCompilationIssue {
  code: string;
  message: string;
  stage: FactorCompilationStage;
  retryable: boolean;
  symbol: string | null;
  scope: "analysis" | "rebalance" | "run";
}

export interface FactorCompilation {
  id: string;
  portfolio_id: string;
  status: FactorCompilationStatus;
  stage: FactorCompilationStage;
  provider: string;
  model_id: string;
  formula_version: string;
  snapshot_fingerprint: string;
  requested_at: string;
  started_at: string | null;
  completed_at: string | null;
  next_retry_at: string | null;
  progress: FactorCompilationProgress;
  issues: FactorCompilationIssue[];
  analysis_ready: boolean;
  rebalance_ready: boolean;
  previous_model_preserved: boolean;
  current_model: boolean;
}

export type ReplicaFactorKey =
  | "market"
  | "size"
  | "value"
  | "profitability"
  | "investment"
  | "momentum";

export type PassiveReplicaGate =
  | "not_generated"
  | "ready"
  | "missing_daily_returns"
  | "insufficient_history"
  | "source_unavailable"
  | "solver_failed";

export type PassiveReplicaCompilationStatus =
  | "queued"
  | "running"
  | "paused"
  | "ready"
  | "blocked"
  | "failed";

export type PassiveReplicaCompilationStage =
  | "queued"
  | "market_data"
  | "factor_alignment"
  | "replica_fit"
  | "holdout_validation"
  | "persistence"
  | "complete";

export interface PassiveReplicaCatalogItem {
  symbol: string;
  name: string;
  category: string;
  sponsor: string;
  tracked_exposure: string;
  official_url: string;
}

export interface PassiveReplicaWeight {
  symbol: string;
  name: string;
  category: string;
  weight: number;
  official_url: string;
}

export interface PassiveReplicaFactorLoading {
  key: ReplicaFactorKey;
  label: string;
  portfolio_loading: number;
  replica_loading: number;
  difference: number;
}

export interface PassiveReplicaPoint {
  observation_date: string;
  portfolio_cumulative_return: number;
  replica_cumulative_return: number;
  benchmark_cumulative_return: number | null;
  portfolio_volatility_matched_to_replica_cumulative_return: number | null;
}

export interface PassiveReplicaDiagnostics {
  training_tracking_error: number;
  holdout_tracking_error: number;
  holdout_correlation: number;
  holdout_r_squared: number;
  holdout_portfolio_return: number;
  holdout_replica_return: number;
  holdout_residual_return: number;
  factor_loading_rmse: number;
}

export interface PassiveReplicaComparisonMetric {
  key:
    | "cumulative_return"
    | "annualized_volatility"
    | "maximum_drawdown"
    | "correlation_to_portfolio";
  label: string;
  format: "percent" | "ratio";
  benchmark_value: number | null;
  replica_value: number | null;
  portfolio_value: number | null;
  detail: string;
}

export interface PassiveReplicaAnalysis {
  available: boolean;
  gate: PassiveReplicaGate;
  methodology: string;
  detail: string;
  model_id: string;
  formula_version: string;
  catalog_version: string;
  compilation_id: string | null;
  generated_at: string | null;
  as_of_date: string | null;
  evidence_status: DailyReturnSeries["evidence_status"];
  source_label: string;
  factor_source_version: string | null;
  training_start_date: string | null;
  training_end_date: string | null;
  training_observations: number;
  holdout_start_date: string | null;
  holdout_end_date: string | null;
  holdout_observations: number;
  full_start_date: string | null;
  full_end_date: string | null;
  full_observations: number;
  return_convention: "constant_weight_daily_rebalanced";
  weights: PassiveReplicaWeight[];
  factor_loadings: PassiveReplicaFactorLoading[];
  diagnostics: PassiveReplicaDiagnostics | null;
  comparison_metrics: PassiveReplicaComparisonMetric[];
  points: PassiveReplicaPoint[];
  full_period_metrics: TearSheetMetric[];
  full_period_portfolio_metrics: TearSheetMetric[];
  full_period_benchmark_metrics: TearSheetMetric[];
  full_points: PassiveReplicaPoint[];
}

export type PassiveLeverageSource = "benchmark" | "replica";

export interface PassiveLeverageRequest {
  source: PassiveLeverageSource;
  exposure: number;
  annual_margin_rate: number;
}

export interface PassiveLeveragePoint {
  observation_date: string;
  portfolio_cumulative_return: number;
  source_cumulative_return: number;
  scenario_cumulative_return: number;
}

export interface PassiveLeverageAnalysis {
  source: PassiveLeverageSource;
  source_symbol: string;
  source_name: string;
  source_scope: "observed_proxy" | "mixed_backcast_holdout";
  exposure: number;
  annual_margin_rate: number;
  borrowed_share: number;
  portfolio_volatility: number;
  source_volatility: number;
  scenario_volatility: number;
  volatility_match_exposure: number;
  volatility_match_limited: boolean;
  portfolio_cumulative_return: number;
  source_cumulative_return: number;
  scenario_cumulative_return: number;
  financing_drag: number;
  portfolio_minus_scenario_return: number;
  maximum_drawdown: number;
  annualized_tracking_error: number;
  start_date: string;
  end_date: string;
  observations: number;
  phase_boundary_date: string | null;
  formula_version: "constant_exposure_margin_v1";
  methodology: string;
  detail: string;
  limitations: string[];
  points: PassiveLeveragePoint[];
}

export interface PassiveReplicaCompilationIssue {
  code: string;
  message: string;
  stage: PassiveReplicaCompilationStage;
  retryable: boolean;
}

export interface PassiveReplicaCompilationProgress {
  total_symbols: number;
  completed_symbols: number;
  cached_symbols: number;
  fetched_symbols: number;
  active_symbol: string | null;
  completed_symbol_ids: string[];
}

export interface PassiveReplicaCompilation {
  id: string;
  portfolio_id: string;
  status: PassiveReplicaCompilationStatus;
  stage: PassiveReplicaCompilationStage;
  provider: string;
  catalog_version: string;
  input_fingerprint: string;
  requested_at: string;
  started_at: string | null;
  completed_at: string | null;
  issue: PassiveReplicaCompilationIssue | null;
  progress: PassiveReplicaCompilationProgress;
  next_retry_at: string | null;
  prior_result_preserved: boolean;
  current_result: boolean;
}

export type AnalysisPreparationStatus =
  | "not_started"
  | "queued"
  | "running"
  | "paused"
  | "ready"
  | "partial"
  | "action_required"
  | "failed";

export type AnalysisPreparationTaskKey =
  | "benchmark"
  | "passive_replica"
  | "style_factors"
  | "security_history";

export type AnalysisPreparationTaskStatus =
  | "queued"
  | "running"
  | "paused"
  | "ready"
  | "not_eligible"
  | "action_required"
  | "failed";

export interface AnalysisPreparationTask {
  key: AnalysisPreparationTaskKey;
  label: string;
  status: AnalysisPreparationTaskStatus;
  detail: string;
  completed_units: number;
  total_units: number;
  cached_units: number;
  fetched_units: number;
  next_retry_at: string | null;
  estimated_ready_at: string | null;
}

export interface AnalysisPreparation {
  status: AnalysisPreparationStatus;
  detail: string;
  market_data_configured: boolean;
  factor_source_configured: boolean;
  requested_at: string | null;
  estimated_ready_at: string | null;
  estimate_detail: string;
  tasks: AnalysisPreparationTask[];
}

export interface FactorWeightTarget {
  symbol: string;
  name: string;
  profile_kind: "holding" | "completion_sleeve";
  current_weight: number;
  target_weight: number;
  change_weight: number;
  change_value: number;
  estimated_gain: number | null;
}

export interface FactorScenarioExposure {
  key: FactorKey;
  label: string;
  current_score: number;
  target_score: number;
  lower_bound: number;
  upper_bound: number;
  status: FactorBandStatus;
}

export interface FactorConstraintCheck {
  key: string;
  label: string;
  target_value: number;
  limit: number;
  relation: "at_most" | "at_least";
  passed: boolean;
}

export interface FactorTransitionResult {
  available: boolean;
  solver_success: boolean;
  solver_message: string;
  policy: FactorPolicy;
  turnover: number;
  estimated_sales: number;
  estimated_gain: number | null;
  gain_estimate_coverage: number;
  target_weights: FactorWeightTarget[];
  exposures: FactorScenarioExposure[];
  constraint_checks: FactorConstraintCheck[];
  fixed_symbols: string[];
  remaining_violations: string[];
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
  evidence_status: "initial_value" | "daily_valuation" | "modified_dietz_estimate" | "hypothetical_historical";
}

export interface DailyReturnSeries {
  available: boolean;
  evidence_status: "unavailable" | "cash_flow_reviewed" | "modified_dietz_estimate" | "hypothetical_historical";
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
  evidence_status: "unavailable" | "cash_flow_reviewed" | "modified_dietz_estimate" | "hypothetical_historical";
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

export interface HistoryWindow {
  adjustable: boolean;
  is_default: boolean;
  start_date: string | null;
  end_date: string | null;
  default_start_date: string;
  default_end_date: string;
  requested_start_date: string | null;
  requested_end_date: string | null;
  observations: number;
  detail: string;
}

export interface WhatIfMixWeight {
  symbol: string;
  weight: number;
}

export interface WhatIfMixRequest {
  weights: WhatIfMixWeight[];
  exposure: number;
  annual_margin_rate: number;
}

export interface WhatIfMixResult {
  available: boolean;
  detail: string;
  start_date: string | null;
  end_date: string | null;
  observations: number;
  initial_value: number;
  weights: WhatIfMixWeight[];
  exposure: number;
  annual_margin_rate: number;
  borrowed_share: number;
  effective_weights: WhatIfMixWeight[];
  unfinanced_cumulative_return: number | null;
  financing_drag: number | null;
  benchmark_outcome: WhatIfMixOutcome | null;
  tear_sheet: TearSheet;
}

export type WhatIfMixObjective = "minimum_ulcer" | "return_per_ulcer";

export interface WhatIfMixOptimizeRequest {
  objective: WhatIfMixObjective;
  weight_cap: number;
}

export interface WhatIfMixOutcome {
  ulcer_index: number | null;
  return_per_ulcer: number | null;
  cagr: number | null;
  max_drawdown: number | null;
  annualized_volatility: number | null;
}

export interface WhatIfMixStability {
  start_date: string;
  end_date: string;
  weights: WhatIfMixWeight[];
  ulcer_index: number | null;
  largest_weight_shift: number | null;
}

export interface WhatIfMixFrontierPoint {
  symbols: string[];
  weights: number[];
  modeled_volatility: number;
  annual_return: number;
  sharpe_ratio: number | null;
  turnover: number;
  frontier_annual_return_at_volatility: number | null;
  frontier_ulcer_index_at_volatility: number | null;
}

export interface WhatIfMixOptimizeResult {
  available: boolean;
  detail: string;
  objective: WhatIfMixObjective;
  weight_cap: number;
  searched_symbols: string[];
  left_out: Array<{ symbol: string; reason: string }>;
  starts: number;
  evaluations: number;
  converged: boolean;
  weights: WhatIfMixWeight[];
  found: WhatIfMixOutcome | null;
  stored: WhatIfMixOutcome | null;
  stability: WhatIfMixStability | null;
  frontier: WhatIfMixFrontierPoint | null;
  mix: WhatIfMixResult | null;
}

export interface HistoryWindowRequest {
  start_date: string;
  end_date: string;
}

export interface DashboardData {
  portfolio: PortfolioRecord;
  history_window: HistoryWindow | null;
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
  efficient_frontier: EfficientFrontierAnalysis;
  factor_analysis: FactorAnalysis;
  factor_compilation: FactorCompilation | null;
  passive_replica: PassiveReplicaAnalysis;
  passive_replica_compilation: PassiveReplicaCompilation | null;
  passive_replica_catalog: PassiveReplicaCatalogItem[];
  analysis_preparation: AnalysisPreparation | null;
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
