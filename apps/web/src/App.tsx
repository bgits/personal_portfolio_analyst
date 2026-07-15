import { useCallback, useEffect, useState } from "react";
import {
  fetchDashboard,
  fetchFullRiskMatrix,
  fetchPortfolios,
  importFidelityEvidence,
  previewFidelityCashFlows,
  refreshSecurityHistory,
} from "./api";
import { CapabilityStrip } from "./components/CapabilityStrip";
import { PositionInspector } from "./components/PositionInspector";
import { Shell } from "./components/Shell";
import { UploadDialog } from "./components/UploadDialog";
import { DataPage } from "./pages/DataPage";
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

  const loadDashboard = useCallback(async (id: string) => {
    setLoadingError(null);
    try {
      setDashboard(await fetchDashboard(id));
    } catch (error) {
      setLoadingError(error instanceof Error ? error.message : "Could not load portfolio");
    }
  }, []);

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

  return (
    <Shell
      page={page}
      onPageChange={setPage}
      portfolios={portfolios}
      selectedId={selectedId}
      onPortfolioChange={setSelectedId}
      onUpload={() => setUploadOpen(true)}
      onRefresh={() => selectedId && loadDashboard(selectedId)}
      mobileOpen={mobileOpen}
      onMobileOpen={setMobileOpen}
    >
      {loadingError && <div className="fatal-error">{loadingError}</div>}
      {!dashboard && !loadingError && <div className="loading-state"><span />Loading private workspace…</div>}
      {dashboard && (
        <>
          <CapabilityStrip capabilities={dashboard.capabilities} />
          {page === "overview" && <OverviewPage data={dashboard} onSelect={setSelectedHolding} />}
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
          {page === "rebalance" && <RebalancePage data={dashboard} />}
          {page === "performance" && <PerformancePage data={dashboard} onUpload={() => setUploadOpen(true)} />}
          {page === "data" && <DataPage data={dashboard} />}
        </>
      )}
      <UploadDialog open={uploadOpen} busy={uploadBusy} error={uploadError} onClose={() => setUploadOpen(false)} onPreviewCashFlows={previewFidelityCashFlows} onImport={handleImport} />
      <PositionInspector holding={selectedHolding} onClose={() => setSelectedHolding(null)} risk={dashboard?.risk} />
    </Shell>
  );
}
