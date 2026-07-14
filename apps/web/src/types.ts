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
  risk: {
    available: boolean;
    model: string;
    modeled_volatility: number | null;
    effective_risk_contributors: number | null;
    coverage: number;
    detail: string;
  };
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
  capabilities: Capability[];
  validation_issues: ValidationIssue[];
  generated_at: string;
}
