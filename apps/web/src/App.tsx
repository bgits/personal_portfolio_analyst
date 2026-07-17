import { useCallback, useEffect, useRef, useState } from "react";
import {
  applyPortfolioUpdate,
  fetchDashboard,
  fetchFullRiskMatrix,
  fetchPortfolios,
  importFidelityEvidence,
  previewPortfolioUpdate,
  previewFidelityCashFlows,
  refreshSecurityHistory,
} from "./api";
import { CapabilityStrip } from "./components/CapabilityStrip";
import { PositionInspector } from "./components/PositionInspector";
import { Shell } from "./components/Shell";
import { UploadDialog } from "./components/UploadDialog";
import { DataPage } from "./pages/DataPage";
import { FactorPage } from "./pages/FactorPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PerformancePage } from "./pages/PerformancePage";
import { RebalancePage } from "./pages/RebalancePage";
import { RiskPage } from "./pages/RiskPage";
import type {
  CashFlowResolution,
  DashboardData,
  HoldingMetric,
  PageKey,
  PortfolioRecord,
  PortfolioUpdatePreview,
  SecurityHistorySyncResult,
} from "./types";

export default function App() {
  const [portfolios, setPortfolios] = useState<PortfolioRecord[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [dashboard, setDashboard] = useState<DashboardData>();
  const [page, setPage] = useState<PageKey>("overview");
  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadBusy, setUploadBusy] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [selectedHolding, setSelectedHolding] = useState<HoldingMetric | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [loadingError, setLoadingError] = useState<string | null>(null);
  const [historyRefreshBusy, setHistoryRefreshBusy] = useState(false);
  const [historyRefreshResult, setHistoryRefreshResult] =
    useState<SecurityHistorySyncResult | null>(null);
  const [historyRefreshError, setHistoryRefreshError] = useState<string | null>(null);
  const [lastUpdate, setLastUpdate] = useState<PortfolioUpdatePreview | null>(null);
  const dashboardRequest = useRef(0);
  const selectedIdRef = useRef("");

  useEffect(() => {
    selectedIdRef.current = selectedId;
  }, [selectedId]);

  const loadDashboard = useCallback(async (id: string) => {
    const request = ++dashboardRequest.current;
    setDashboard(undefined);
    setLoadingError(null);
    try {
      const next = await fetchDashboard(id);
      if (request === dashboardRequest.current && next.portfolio.id === selectedIdRef.current) {
        setDashboard(next);
      }
    } catch (error) {
      if (request === dashboardRequest.current) {
        setLoadingError(error instanceof Error ? error.message : "Could not load portfolio");
      }
    }
  }, []);

  const acceptDashboard = useCallback((next: DashboardData) => {
    if (next.portfolio.id === selectedIdRef.current) setDashboard(next);
  }, []);

  function handlePortfolioChange(id: string) {
    dashboardRequest.current += 1;
    selectedIdRef.current = id;
    setDashboard(undefined);
    setSelectedHolding(null);
    setLastUpdate(null);
    setSelectedId(id);
  }

  useEffect(() => {
    void fetchPortfolios()
      .then((items) => {
        setPortfolios(items);
        if (items[0]) setSelectedId(items[0].id);
      })
      .catch((error: Error) => setLoadingError(error.message));
  }, []);

  useEffect(() => {
    setHistoryRefreshResult(null);
    setHistoryRefreshError(null);
    if (selectedId) void loadDashboard(selectedId);
  }, [loadDashboard, selectedId]);

  async function handleHistoryRefresh() {
    if (!selectedId || historyRefreshBusy) return;
    setHistoryRefreshBusy(true);
    setHistoryRefreshResult(null);
    setHistoryRefreshError(null);
    try {
      const result = await refreshSecurityHistory(selectedId);
      setHistoryRefreshResult(result);
      await loadDashboard(selectedId);
    } catch (error) {
      setHistoryRefreshError(
        error instanceof Error ? error.message : "Could not refresh security history",
      );
    } finally {
      setHistoryRefreshBusy(false);
    }
  }

  async function handleImport(
    name: string,
    positions: File[],
    balanceHistoryPayload: string,
    cashFlows: File[],
    cashFlowResolutions: Record<string, CashFlowResolution>,
  ) {
    setUploadBusy(true);
    setUploadError(null);
    try {
      const imported = await importFidelityEvidence(
        name,
        positions,
        balanceHistoryPayload,
        cashFlows,
        cashFlowResolutions,
      );
      const items = await fetchPortfolios();
      dashboardRequest.current += 1;
      selectedIdRef.current = imported.portfolio.id;
      setPortfolios(items);
      setSelectedId(imported.portfolio.id);
      setDashboard(imported);
      setUploadOpen(false);
      setPage("overview");
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : "Import failed");
    } finally {
      setUploadBusy(false);
    }
  }

  async function handlePreviewUpdate(
    name: string,
    positions: File[],
    balanceHistoryPayload: string,
    cashFlows: File[],
    cashFlowResolutions: Record<string, CashFlowResolution>,
  ) {
    if (!selectedId) throw new Error("Choose a portfolio before updating it");
    return previewPortfolioUpdate(
      selectedId,
      name,
      positions,
      balanceHistoryPayload,
      cashFlows,
      cashFlowResolutions,
    );
  }

  async function handleUpdate(
    name: string,
    positions: File[],
    balanceHistoryPayload: string,
    cashFlows: File[],
    cashFlowResolutions: Record<string, CashFlowResolution>,
    preview: PortfolioUpdatePreview,
  ) {
    if (!selectedId) return;
    setUploadBusy(true);
    setUploadError(null);
    try {
      const result = await applyPortfolioUpdate(
        selectedId,
        name,
        positions,
        balanceHistoryPayload,
        cashFlows,
        cashFlowResolutions,
        preview,
      );
      const items = await fetchPortfolios();
      setPortfolios(items);
      setDashboard(result.dashboard);
      setLastUpdate(result.changes);
      setUploadOpen(false);
      setPage("overview");
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : "Update failed");
    } finally {
      setUploadBusy(false);
    }
  }

  return (
    <Shell
      page={page}
      onPageChange={setPage}
      portfolios={portfolios}
      selectedId={selectedId}
      onPortfolioChange={handlePortfolioChange}
      onUpload={() => setUploadOpen(true)}
      onRefresh={() => selectedId && loadDashboard(selectedId)}
      mobileOpen={mobileOpen}
      onMobileOpen={setMobileOpen}
    >
      {loadingError && <div className="fatal-error">{loadingError}</div>}
      {!dashboard && !loadingError && <div className="loading-state"><span />Loading private workspace…</div>}
      {dashboard && (
        <>
          {page !== "performance" && page !== "overview" && <CapabilityStrip capabilities={dashboard.capabilities} />}
          {page === "overview" && <OverviewPage data={dashboard} onSelect={setSelectedHolding} onUpload={() => setUploadOpen(true)} updateSummary={lastUpdate?.portfolio_id === dashboard.portfolio.id ? lastUpdate : null} onDismissUpdateSummary={() => setLastUpdate(null)} />}
          {page === "risk" && (
            <RiskPage
              data={dashboard}
              onSelect={setSelectedHolding}
              onRefreshHistory={handleHistoryRefresh}
              onLoadFullRiskMatrix={() => fetchFullRiskMatrix(dashboard.portfolio.id)}
              historyRefreshBusy={historyRefreshBusy}
              historyRefreshResult={historyRefreshResult}
              historyRefreshError={historyRefreshError}
            />
          )}
          {page === "factors" && <FactorPage data={dashboard} onData={acceptDashboard} />}
          {page === "rebalance" && <RebalancePage data={dashboard} />}
          {page === "performance" && <PerformancePage data={dashboard} onUpload={() => setUploadOpen(true)} />}
          {page === "data" && <DataPage data={dashboard} />}
        </>
      )}
      <UploadDialog
        open={uploadOpen}
        busy={uploadBusy}
        error={uploadError}
        onClose={() => setUploadOpen(false)}
        selectedPortfolio={portfolios.find((portfolio) => portfolio.id === selectedId)}
        onPreviewCashFlows={(cashFlows, reusePriorDecisions) => previewFidelityCashFlows(
          cashFlows,
          reusePriorDecisions ? selectedId : undefined,
        )}
        onImport={handleImport}
        onPreviewUpdate={handlePreviewUpdate}
        onUpdate={handleUpdate}
      />
      <PositionInspector holding={selectedHolding} onClose={() => setSelectedHolding(null)} risk={dashboard?.risk} />
    </Shell>
  );
}
