import type {
  CashFlowResolution,
  CashFlowReviewPreview,
  DashboardData,
  PortfolioRecord,
  RiskMatrix,
  SecurityHistorySyncResult,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

async function json<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const payload = (await response.json().catch(() => ({ detail: "Request failed" }))) as {
      detail?: string | { message?: string; issue_counts?: Record<string, number> };
    };
    if (typeof payload.detail === "string") throw new Error(payload.detail);
    if (payload.detail?.message) {
      const issueCodes = Object.keys(payload.detail.issue_counts ?? {});
      const suffix = issueCodes.length ? ` (${issueCodes.join(", ")})` : "";
      throw new Error(`${payload.detail.message}${suffix}`);
    }
    throw new Error(`Request failed with ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export async function fetchPortfolios(): Promise<PortfolioRecord[]> {
  return json(await fetch(`${API_BASE}/api/portfolios`));
}

export async function fetchDashboard(portfolioId: string): Promise<DashboardData> {
  return json(await fetch(`${API_BASE}/api/portfolios/${portfolioId}/dashboard`));
}

export async function fetchFullRiskMatrix(portfolioId: string): Promise<RiskMatrix> {
  return json(await fetch(`${API_BASE}/api/portfolios/${portfolioId}/risk-matrix`));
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
  return json(
    await fetch(`${API_BASE}/api/portfolios/import/fidelity-evidence`, {
      method: "POST",
      body,
    }),
  );
}

export async function previewFidelityCashFlows(
  cashFlows: File[],
): Promise<CashFlowReviewPreview> {
  const body = new FormData();
  cashFlows.forEach((file) => body.append("cash_flows_files", file));
  return json(
    await fetch(`${API_BASE}/api/portfolios/import/fidelity-evidence/preview-cash-flows`, {
      method: "POST",
      body,
    }),
  );
}

export function holdingsExportUrl(portfolioId: string): string {
  return `${API_BASE}/api/portfolios/${portfolioId}/holdings.csv`;
}
