import type {
  BenchmarkStressAnalysis,
  BenchmarkStressRequest,
  BlackLittermanAnalysis,
  BlackLittermanRequest,
  CashFlowResolution,
  CashFlowReviewPreview,
  DashboardData,
  FactorCompilation,
  FactorPolicy,
  FactorTransitionResult,
  FrontierCandidateRequest,
  HistoryWindowRequest,
  WhatIfMixOptimizeRequest,
  WhatIfMixOptimizeResult,
  WhatIfMixRequest,
  WhatIfMixResult,
  PassiveLeverageAnalysis,
  PassiveLeverageRequest,
  PassiveReplicaCompilation,
  PortfolioRecord,
  PortfolioRevisionSummary,
  PortfolioUpdatePreview,
  PortfolioUpdateResult,
  ProviderReadiness,
  ReturnViewHandoffCreateResult,
  ReturnViewHandoffStatus,
  ReturnViewImportResult,
  RiskMatrix,
  SecurityHistorySyncResult,
} from "./types";
import {
  validateDashboardData,
  validateFactorCompilation,
  validatePassiveReplicaCompilation,
} from "./contracts/validate";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

type ValidationIssue = { msg?: string; loc?: Array<string | number> };
type ApiErrorPayload = {
  detail?:
    | string
    | { message?: string; issue_counts?: Record<string, number> }
    | ValidationIssue[];
};

function validationErrorMessage(issues: ValidationIssue[], status: number): string {
  const details = issues
    .map((issue) => {
      const field = issue.loc?.filter((item) => item !== "body").join(".");
      return `${field ? `${field}: ` : ""}${issue.msg ?? "Invalid value"}`;
    })
    .join("; ");
  return details || `Request failed with ${status}`;
}

function apiErrorMessage(payload: ApiErrorPayload, status: number): string {
  if (typeof payload.detail === "string") return payload.detail;
  if (Array.isArray(payload.detail)) return validationErrorMessage(payload.detail, status);
  if (payload.detail?.message) {
    const issueCodes = Object.keys(payload.detail.issue_counts ?? {});
    const suffix = issueCodes.length ? ` (${issueCodes.join(", ")})` : "";
    return `${payload.detail.message}${suffix}`;
  }
  return `Request failed with ${status}`;
}

async function errorPayload(response: Response): Promise<ApiErrorPayload> {
  try {
    return await response.json() as ApiErrorPayload;
  } catch {
    return { detail: "Request failed" };
  }
}

async function json<T>(response: Response): Promise<T> {
  if (!response.ok) {
    throw new Error(apiErrorMessage(await errorPayload(response), response.status));
  }
  return response.json() as Promise<T>;
}

export async function fetchPortfolios(): Promise<PortfolioRecord[]> {
  return json(await fetch(`${API_BASE}/api/portfolios`));
}

export async function fetchProviderReadiness(): Promise<ProviderReadiness> {
  return json(await fetch(`${API_BASE}/api/provider-readiness`));
}

export async function fetchDashboard(
  portfolioId: string,
  signal?: AbortSignal,
): Promise<DashboardData> {
  return validateDashboardData(
    await json(await fetch(`${API_BASE}/api/portfolios/${portfolioId}/dashboard`, { signal })),
  );
}

export async function fetchPortfolioRevisions(
  portfolioId: string,
  signal?: AbortSignal,
): Promise<PortfolioRevisionSummary[]> {
  return json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/revisions`, { signal }),
  );
}

export async function startFactorCompilation(
  portfolioId: string,
  signal?: AbortSignal,
): Promise<FactorCompilation> {
  return validateFactorCompilation(await json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/factor-compilations`, {
      method: "POST",
      signal,
    }),
  ));
}

export async function fetchLatestFactorCompilation(
  portfolioId: string,
  signal?: AbortSignal,
): Promise<FactorCompilation | null> {
  const payload = await json<unknown>(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/factor-compilations/latest`, {
      signal,
    }),
  );
  return payload === null ? null : validateFactorCompilation(payload);
}

export async function fetchFactorCompilation(
  compilationId: string,
  signal?: AbortSignal,
): Promise<FactorCompilation> {
  return validateFactorCompilation(await json(
    await fetch(`${API_BASE}/api/factor-compilations/${compilationId}`, { signal }),
  ));
}

export async function startPassiveReplicaCompilation(
  portfolioId: string,
  signal?: AbortSignal,
): Promise<PassiveReplicaCompilation> {
  return validatePassiveReplicaCompilation(await json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/passive-replica-compilations`, {
      method: "POST",
      signal,
    }),
  ));
}

export async function fetchPassiveReplicaCompilation(
  compilationId: string,
  signal?: AbortSignal,
): Promise<PassiveReplicaCompilation> {
  return validatePassiveReplicaCompilation(await json(
    await fetch(`${API_BASE}/api/passive-replica-compilations/${compilationId}`, { signal }),
  ));
}

export async function importFactorModel(
  portfolioId: string,
  profile: File,
  metadata: {
    sourceLabel: string;
    asOfDate: string;
    benchmark: string;
    centering: string;
  },
): Promise<DashboardData> {
  const body = new FormData();
  body.append("profile_file", profile);
  body.append("model_id", "style_factor_proxy_v1");
  body.append("source_label", metadata.sourceLabel);
  body.append("as_of_date", metadata.asOfDate);
  body.append("benchmark", metadata.benchmark);
  body.append("centering", metadata.centering);
  return validateDashboardData(await json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/factor-model`, {
      method: "POST",
      body,
    }),
  ));
}

export async function runFactorRebalance(
  portfolioId: string,
  policy: FactorPolicy,
): Promise<FactorTransitionResult> {
  return json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/factor-rebalance`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(policy),
    }),
  );
}

export async function runBlackLitterman(
  portfolioId: string,
  request: BlackLittermanRequest,
  signal?: AbortSignal,
): Promise<BlackLittermanAnalysis> {
  return json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/black-litterman`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal,
    }),
  );
}

export async function runWhatIfMix(
  portfolioId: string,
  request: WhatIfMixRequest,
  signal?: AbortSignal,
): Promise<WhatIfMixResult> {
  return json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/what-if-mix`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal,
    }),
  );
}

export async function optimizeWhatIfMix(
  portfolioId: string,
  request: WhatIfMixOptimizeRequest,
  signal?: AbortSignal,
): Promise<WhatIfMixOptimizeResult> {
  return json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/what-if-mix/optimize`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal,
    }),
  );
}

export async function updateHistoryWindow(
  portfolioId: string,
  request: HistoryWindowRequest,
  signal?: AbortSignal,
): Promise<DashboardData> {
  return json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/history-window`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal,
    }),
  );
}

export async function resetHistoryWindow(
  portfolioId: string,
  signal?: AbortSignal,
): Promise<DashboardData> {
  return json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/history-window`, {
      method: "DELETE",
      signal,
    }),
  );
}

export async function replaceFrontierCandidates(
  portfolioId: string,
  request: FrontierCandidateRequest,
  signal?: AbortSignal,
): Promise<DashboardData> {
  return json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/frontier-candidates`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal,
    }),
  );
}

export async function importBlackLittermanViews(
  portfolioId: string,
  file: File,
): Promise<ReturnViewImportResult> {
  const body = new FormData();
  body.append("file", file);
  return json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/black-litterman/views/import`, {
      method: "POST",
      body,
    }),
  );
}

export async function createReturnViewHandoff(
  portfolioId: string,
  request: BlackLittermanRequest & { browser_origin: string },
): Promise<ReturnViewHandoffCreateResult> {
  return json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/black-litterman/handoffs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    }),
  );
}

export async function fetchReturnViewHandoff(
  portfolioId: string,
  handoffId: string,
  signal?: AbortSignal,
): Promise<ReturnViewHandoffStatus> {
  return json(
    await fetch(
      `${API_BASE}/api/portfolios/${portfolioId}/black-litterman/handoffs/${handoffId}`,
      { signal },
    ),
  );
}

export async function fetchFullRiskMatrix(portfolioId: string): Promise<RiskMatrix> {
  return json(await fetch(`${API_BASE}/api/portfolios/${portfolioId}/risk-matrix`));
}

export async function runBenchmarkStress(
  portfolioId: string,
  request: BenchmarkStressRequest,
  signal?: AbortSignal,
): Promise<BenchmarkStressAnalysis> {
  return json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/benchmark-stress`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal,
    }),
  );
}

export async function runPassiveLeverage(
  portfolioId: string,
  request: PassiveLeverageRequest,
  signal?: AbortSignal,
): Promise<PassiveLeverageAnalysis> {
  return json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/passive-leverage`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal,
    }),
  );
}

export async function refreshSecurityHistory(
  portfolioId: string,
): Promise<SecurityHistorySyncResult> {
  return json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/security-history/refresh`, {
      method: "POST",
    }),
  );
}

export async function importFidelityEvidence(
  name: string,
  positions: File[],
  balanceHistoryPayload: string,
  cashFlows: File[],
  cashFlowResolutions: Record<string, CashFlowResolution>,
): Promise<DashboardData> {
  const body = new FormData();
  body.append("name", name);
  positions.forEach((file) => body.append("positions_files", file));
  body.append("balance_history_payload", balanceHistoryPayload);
  cashFlows.forEach((file) => body.append("cash_flows_files", file));
  body.append("flow_review_complete", "true");
  body.append("cash_flow_resolutions", JSON.stringify(cashFlowResolutions));
  return validateDashboardData(await json(
    await fetch(`${API_BASE}/api/portfolios/import/fidelity-evidence`, {
      method: "POST",
      body,
    }),
  ));
}

function fidelityEvidenceBody(
  name: string,
  positions: File[],
  balanceHistoryPayload: string,
  cashFlows: File[],
  cashFlowResolutions: Record<string, CashFlowResolution>,
): FormData {
  const body = new FormData();
  body.append("name", name);
  positions.forEach((file) => body.append("positions_files", file));
  body.append("balance_history_payload", balanceHistoryPayload);
  cashFlows.forEach((file) => body.append("cash_flows_files", file));
  body.append("flow_review_complete", "true");
  body.append("cash_flow_resolutions", JSON.stringify(cashFlowResolutions));
  return body;
}

export async function previewPortfolioUpdate(
  portfolioId: string,
  name: string,
  positions: File[],
  balanceHistoryPayload: string,
  cashFlows: File[],
  cashFlowResolutions: Record<string, CashFlowResolution>,
): Promise<PortfolioUpdatePreview> {
  return json(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/updates/fidelity-evidence/preview`, {
      method: "POST",
      body: fidelityEvidenceBody(
        name,
        positions,
        balanceHistoryPayload,
        cashFlows,
        cashFlowResolutions,
      ),
    }),
  );
}

export async function applyPortfolioUpdate(
  portfolioId: string,
  name: string,
  positions: File[],
  balanceHistoryPayload: string,
  cashFlows: File[],
  cashFlowResolutions: Record<string, CashFlowResolution>,
  preview: PortfolioUpdatePreview,
): Promise<PortfolioUpdateResult> {
  const body = fidelityEvidenceBody(
    name,
    positions,
    balanceHistoryPayload,
    cashFlows,
    cashFlowResolutions,
  );
  body.append("expected_revision_number", String(preview.current_revision_number));
  body.append("preview_fingerprint", preview.preview_fingerprint);
  const result = await json<PortfolioUpdateResult>(
    await fetch(`${API_BASE}/api/portfolios/${portfolioId}/updates/fidelity-evidence`, {
      method: "POST",
      body,
    }),
  );
  return { ...result, dashboard: validateDashboardData(result.dashboard) };
}

export async function previewFidelityCashFlows(
  cashFlows: File[],
  portfolioId?: string,
): Promise<CashFlowReviewPreview> {
  const body = new FormData();
  cashFlows.forEach((file) => body.append("cash_flows_files", file));
  return json(
    await fetch(`${API_BASE}${portfolioId
      ? `/api/portfolios/${portfolioId}/updates/fidelity-evidence/preview-cash-flows`
      : "/api/portfolios/import/fidelity-evidence/preview-cash-flows"}`, {
      method: "POST",
      body,
    }),
  );
}

export function holdingsExportUrl(portfolioId: string): string {
  return `${API_BASE}/api/portfolios/${portfolioId}/holdings.csv`;
}

export function accountBalancesExportUrl(portfolioId: string): string {
  return `${API_BASE}/api/portfolios/${portfolioId}/account-balances.csv`;
}

export function dailyPerformanceExportUrl(portfolioId: string): string {
  return `${API_BASE}/api/portfolios/${portfolioId}/daily-performance.csv`;
}

export function analysisExportUrl(portfolioId: string, revisionNumber?: number): string {
  return revisionNumber == null
    ? `${API_BASE}/api/portfolios/${portfolioId}/analysis-export.zip`
    : `${API_BASE}/api/portfolios/${portfolioId}/revisions/${revisionNumber}/analysis-export.zip`;
}
