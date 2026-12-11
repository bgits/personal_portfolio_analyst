import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import {
  applyPortfolioUpdate,
  fetchDashboard,
  fetchFullRiskMatrix,
  fetchPortfolios,
  fetchProviderReadiness,
  importFidelityEvidence,
  previewPortfolioUpdate,
  previewFidelityCashFlows,
  refreshSecurityHistory,
  runBenchmarkStress,
  runPassiveLeverage,
} from "./api";
import { AnalysisPreparationBanner } from "./components/AnalysisPreparationBanner";
import { BusyOverlay } from "./components/BusyOverlay";
import { PositionInspector } from "./components/PositionInspector";
import { Shell } from "./components/Shell";
import { UploadDialog } from "./components/UploadDialog";
import {
  buildAppPath,
  parseAppRoute,
  routeForPage,
  type AppRoute,
  type DataSection,
} from "./lib/navigation";
import {
  getLastWorkspaceRoute,
  getPerformanceRange,
  rememberWorkspaceRoute,
  setPerformanceRange,
} from "./lib/workspacePreferences";
import type {
  CashFlowResolution,
  DashboardData,
  HoldingMetric,
  PageKey,
  PerformanceRange,
  PortfolioRecord,
  ProviderReadiness,
  PortfolioUpdatePreview,
  SecurityHistorySyncResult,
} from "./types";

const DataPage = lazy(() => import("./pages/DataPage").then((module) => ({
  default: module.DataPage,
})));
const FactorPage = lazy(() => import("./pages/FactorPage").then((module) => ({
  default: module.FactorPage,
})));
const OverviewPage = lazy(() => import("./pages/OverviewPage").then((module) => ({
  default: module.OverviewPage,
})));
const PassiveComparisonPage = lazy(() => import("./pages/PassiveComparisonPage").then((module) => ({
  default: module.PassiveComparisonPage,
})));
const PerformancePage = lazy(() => import("./pages/PerformancePage").then((module) => ({
  default: module.PerformancePage,
})));
const RebalancePage = lazy(() => import("./pages/RebalancePage").then((module) => ({
  default: module.RebalancePage,
})));
const RiskPage = lazy(() => import("./pages/RiskPage").then((module) => ({
  default: module.RiskPage,
})));

export default function App() {
  const [portfolios, setPortfolios] = useState<PortfolioRecord[]>([]);
  const [providerReadiness, setProviderReadiness] = useState<ProviderReadiness | null>(null);
  const [route, setRoute] = useState<AppRoute | null>(() => (
    parseAppRoute(window.location.pathname, window.location.search)
  ));
  const [dashboard, setDashboard] = useState<DashboardData>();
  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadBusy, setUploadBusy] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [selectedHolding, setSelectedHolding] = useState<HoldingMetric | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [loadingError, setLoadingError] = useState<string | null>(null);
  const [dashboardLoading, setDashboardLoading] = useState<{ portfolioId: string; label: string } | null>(null);
  const [historyRefreshBusy, setHistoryRefreshBusy] = useState(false);
  const [historyRefreshResult, setHistoryRefreshResult] =
    useState<SecurityHistorySyncResult | null>(null);
  const [historyRefreshError, setHistoryRefreshError] = useState<string | null>(null);
  const [lastUpdate, setLastUpdate] = useState<PortfolioUpdatePreview | null>(null);
  const [routeNotice, setRouteNotice] = useState<string | null>(null);
  const [analysisReadyNotice, setAnalysisReadyNotice] = useState<{
    label: string;
    page: PageKey;
  } | null>(null);
  const dashboardRequest = useRef(0);
  const portfoliosRef = useRef<PortfolioRecord[]>([]);
  const selectedIdRef = useRef("");
  const preparationStatusRef = useRef<Record<string, string>>({});
  const selectedId = route?.portfolioId ?? "";
  const page = route?.page ?? "home";

  const navigate = useCallback((next: AppRoute, replace = false) => {
    const portfolioChanged = selectedIdRef.current !== next.portfolioId;
    const path = buildAppPath(next);
    if (replace) window.history.replaceState(null, "", path);
    else window.history.pushState(null, "", path);
    if (portfolioChanged) {
      dashboardRequest.current += 1;
      setDashboard(undefined);
    }
    selectedIdRef.current = next.portfolioId;
    setSelectedHolding(null);
    setRoute(next);
  }, []);

  useEffect(() => {
    selectedIdRef.current = selectedId;
  }, [selectedId]);
  useEffect(() => {
    portfoliosRef.current = portfolios;
  }, [portfolios]);

  const loadDashboard = useCallback(async (id: string) => {
    const request = ++dashboardRequest.current;
    const label = portfoliosRef.current.find((portfolio) => portfolio.id === id)?.name ?? "portfolio";
    setDashboardLoading({ portfolioId: id, label });
    setLoadingError(null);
    try {
      const next = await fetchDashboard(id);
      if (request === dashboardRequest.current && next.portfolio.id === selectedIdRef.current) {
        setDashboard(next);
      }
    } catch (error) {
      if (request === dashboardRequest.current) {
        setDashboard(undefined);
        setLoadingError(error instanceof Error ? error.message : "Could not load portfolio");
      }
    } finally {
      if (request === dashboardRequest.current) setDashboardLoading(null);
    }
  }, []);

  const acceptDashboard = useCallback((next: DashboardData) => {
    if (next.portfolio.id === selectedIdRef.current) setDashboard(next);
  }, []);

  function handlePortfolioChange(id: string) {
    setLastUpdate(null);
    const range = page === "performance" ? getPerformanceRange(id) : "all";
    setRouteNotice(null);
    navigate(routeForPage(id, page, range));
  }

  useEffect(() => {
    void fetchProviderReadiness().then(setProviderReadiness).catch(() => setProviderReadiness(null));
    void fetchPortfolios()
      .then((items) => {
        setPortfolios(items);
        if (!items[0]) return;
        const requested = parseAppRoute(window.location.pathname, window.location.search);
        const requestedPortfolio = requested
          ? items.find((portfolio) => portfolio.id === requested.portfolioId)
          : undefined;
        const saved = getLastWorkspaceRoute();
        const savedPortfolio = saved.portfolioId
          ? items.find((portfolio) => portfolio.id === saved.portfolioId)
          : undefined;
        const portfolio = requestedPortfolio ?? savedPortfolio ?? items[0];
        const requestedPage = requested?.page ?? saved.page;
        const next = requestedPortfolio && requested
          ? requested
          : routeForPage(
            portfolio.id,
            requestedPage,
            requestedPage === "performance" ? getPerformanceRange(portfolio.id) : "all",
          );
        if (next.page === "performance" && next.performanceRange === undefined) {
          next.performanceRange = getPerformanceRange(portfolio.id);
        }
        if (requested && !requestedPortfolio) {
          setRouteNotice("The portfolio in this link is no longer available. Showing your most recent portfolio instead.");
        } else if (!requested && window.location.pathname !== "/") {
          setRouteNotice("That analysis link was not recognized. Showing your most recent workspace instead.");
        }
        navigate(next, true);
      })
      .catch((error: Error) => setLoadingError(error.message));
  }, [navigate]);

  useEffect(() => {
    function handlePopState() {
      const next = parseAppRoute(window.location.pathname, window.location.search);
      if (!next) return;
      const portfolioChanged = selectedIdRef.current !== next.portfolioId;
      if (portfolioChanged) {
        dashboardRequest.current += 1;
        setDashboard(undefined);
      }
      selectedIdRef.current = next.portfolioId;
      setSelectedHolding(null);
      setRouteNotice(null);
      setRoute(next);
    }
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  useEffect(() => {
    if (!route || !portfolios.some((portfolio) => portfolio.id === route.portfolioId)) return;
    rememberWorkspaceRoute(route.portfolioId, route.page);
    if (route.page === "performance") {
      setPerformanceRange(route.portfolioId, route.performanceRange ?? "all");
    }
    const canonicalPath = buildAppPath(route);
    if (`${window.location.pathname}${window.location.search}` !== canonicalPath) {
      window.history.replaceState(null, "", canonicalPath);
    }
  }, [portfolios, route]);

  useEffect(() => {
    if (!route || !portfolios.length) return;
    if (portfolios.some((portfolio) => portfolio.id === route.portfolioId)) return;
    const saved = getLastWorkspaceRoute();
    const fallback = portfolios.find((portfolio) => portfolio.id === saved.portfolioId)
      ?? portfolios[0];
    setRouteNotice("The portfolio in this history entry is no longer available. Showing your most recent portfolio instead.");
    navigate(routeForPage(
      fallback.id,
      route.page,
      route.page === "performance" ? getPerformanceRange(fallback.id) : "all",
    ), true);
  }, [navigate, portfolios, route]);

  useEffect(() => {
    setHistoryRefreshResult(null);
    setHistoryRefreshError(null);
    setAnalysisReadyNotice(null);
    preparationStatusRef.current = {};
    if (selectedId && portfolios.some((portfolio) => portfolio.id === selectedId)) {
      setDashboard(undefined);
      void loadDashboard(selectedId);
    }
  }, [loadDashboard, portfolios, selectedId]);

  useEffect(() => {
    const preparation = dashboard?.analysis_preparation;
    if (!preparation) return;
    const prior = preparationStatusRef.current;
    for (const task of preparation.tasks) {
      const destination = task.key === "style_factors"
        ? "exposures"
        : task.key === "passive_replica"
          ? "passive-comparison"
          : task.key === "security_history"
            ? "risk"
            : task.key === "benchmark"
              ? "performance"
              : null;
      if (destination && task.status === "ready" && ["queued", "running", "paused"].includes(prior[task.key] ?? "")) {
        setAnalysisReadyNotice({ label: task.label, page: destination });
      }
    }
    preparationStatusRef.current = Object.fromEntries(
      preparation.tasks.map((task) => [task.key, task.status]),
    );
  }, [dashboard?.analysis_preparation]);

  useEffect(() => {
    const preparation = dashboard?.analysis_preparation;
    if (!preparation) return;
    const recentlyRequested = preparation.requested_at
      ? Date.now() - new Date(preparation.requested_at).getTime() < 10 * 60_000
      : false;
    const shouldPoll = ["queued", "running", "paused"].includes(preparation.status)
      || (preparation.status === "partial" && recentlyRequested);
    if (!shouldPoll) return;
    if (page === "exposures" || page === "passive-comparison") return;
    const controller = new AbortController();
    const delay = preparation.status === "paused" ? 15_000 : 1_500;
    const timer = window.setTimeout(() => {
      void fetchDashboard(dashboard.portfolio.id, controller.signal)
        .then((next) => {
          if (next.portfolio.id === selectedIdRef.current) setDashboard(next);
        })
        .catch((error: unknown) => {
          if (!(error instanceof DOMException && error.name === "AbortError")) {
            setLoadingError(error instanceof Error ? error.message : "Could not refresh preparation status");
          }
        });
    }, delay);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [dashboard, page]);

  useEffect(() => {
    if (!dashboard || page !== "risk" || !route?.riskHolding) return;
    const holding = dashboard.holdings.find(
      (item) => item.symbol.toUpperCase() === route.riskHolding,
    );
    if (holding) {
      setSelectedHolding(holding);
      return;
    }
    setRouteNotice(`${route.riskHolding} is not in this portfolio. The holding filter was removed.`);
    navigate({ portfolioId: route.portfolioId, page: "risk" }, true);
  }, [dashboard, navigate, page, route]);

  function handlePageChange(nextPage: PageKey) {
    if (!selectedId) return;
    setRouteNotice(null);
    navigate(routeForPage(
      selectedId,
      nextPage,
      nextPage === "performance" ? getPerformanceRange(selectedId) : "all",
    ));
  }

  function handlePerformanceRangeChange(range: PerformanceRange) {
    if (!route || route.page !== "performance") return;
    setPerformanceRange(route.portfolioId, range);
    navigate({ ...route, performanceRange: range });
  }

  function handleDataSectionChange(section: DataSection) {
    if (!route || route.page !== "data") return;
    navigate({ ...route, dataSection: section });
  }

  function handleRiskHoldingSelect(holding: HoldingMetric) {
    if (!route || route.page !== "risk") {
      setSelectedHolding(holding);
      return;
    }
    navigate({ ...route, riskHolding: holding.symbol.toUpperCase() });
    setSelectedHolding(holding);
  }

  function closePositionInspector() {
    setSelectedHolding(null);
    if (route?.page === "risk" && route.riskHolding) {
      navigate({ portfolioId: route.portfolioId, page: "risk" }, true);
    }
  }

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
      setDashboard(imported);
      setUploadOpen(false);
      navigate({ portfolioId: imported.portfolio.id, page: "home" });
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
      navigate({ portfolioId: result.dashboard.portfolio.id, page: "home" });
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : "Update failed");
    } finally {
      setUploadBusy(false);
    }
  }

  return (
    <Shell
      page={page}
      onPageChange={handlePageChange}
      pageHref={(nextPage) => selectedId
        ? buildAppPath(routeForPage(
          selectedId,
          nextPage,
          nextPage === "performance" ? getPerformanceRange(selectedId) : "all",
        ))
        : "#"}
      portfolios={portfolios}
      selectedId={selectedId}
      onPortfolioChange={handlePortfolioChange}
      onUpload={() => setUploadOpen(true)}
      onRefresh={() => selectedId && !dashboardLoading && loadDashboard(selectedId)}
      refreshBusy={dashboardLoading !== null}
      mobileOpen={mobileOpen}
      onMobileOpen={setMobileOpen}
    >
      {analysisReadyNotice && (
        <div className="analysis-ready-notice" role="status" aria-live="polite">
          <span><strong>{analysisReadyNotice.label} is ready</strong><small>The result is available for the current portfolio revision.</small></span>
          <button type="button" onClick={() => handlePageChange(analysisReadyNotice.page)}>Review now</button>
          <button type="button" aria-label="Dismiss analysis ready notification" onClick={() => setAnalysisReadyNotice(null)}>×</button>
        </div>
      )}
      {dashboard?.analysis_preparation && (
        <AnalysisPreparationBanner
          preparation={dashboard.analysis_preparation}
          onNavigate={handlePageChange}
        />
      )}
      {routeNotice && <div className="route-notice" role="status">{routeNotice}</div>}
      {loadingError && <div className="fatal-error">{loadingError}</div>}
      {!dashboard && !loadingError && <div className="loading-state"><span />Loading private workspace…</div>}
      {dashboard && dashboardLoading && (
        <>
          <div className="busy-bar busy-bar--top" role="progressbar" aria-label={`Loading ${dashboardLoading.label}`} />
          <BusyOverlay
            page
            title={dashboardLoading.portfolioId === dashboard.portfolio.id ? "Refreshing the analysis" : `Loading ${dashboardLoading.label}`}
            detail="Reading cached history and rebuilding the analysis. Nothing is fetched from the market-data provider."
          />
        </>
      )}
      {dashboard && (
        <div className={`busy-region__content${dashboardLoading ? " is-dimmed" : ""}`} aria-busy={dashboardLoading !== null}>
        <Suspense fallback={<div className="loading-state"><span />Loading analysis…</div>}>
          {page === "home" && <OverviewPage data={dashboard} onSelect={setSelectedHolding} onUpload={() => setUploadOpen(true)} updateSummary={lastUpdate?.portfolio_id === dashboard.portfolio.id ? lastUpdate : null} onDismissUpdateSummary={() => setLastUpdate(null)} onDashboardChange={acceptDashboard} />}
          {page === "risk" && (
            <RiskPage
              data={dashboard}
              onSelect={handleRiskHoldingSelect}
              onRefreshHistory={handleHistoryRefresh}
              onLoadFullRiskMatrix={() => fetchFullRiskMatrix(dashboard.portfolio.id)}
              historyRefreshBusy={historyRefreshBusy}
              historyRefreshResult={historyRefreshResult}
              historyRefreshError={historyRefreshError}
              onRunBenchmarkStress={(shock, signal) => runBenchmarkStress(
                dashboard.portfolio.id,
                { shock },
                signal,
              )}
            />
          )}
          {page === "exposures" && <FactorPage data={dashboard} onData={acceptDashboard} />}
          {page === "passive-comparison" && (
            <PassiveComparisonPage
              data={dashboard}
              onData={acceptDashboard}
              onRunPassiveLeverage={(request, signal) => runPassiveLeverage(
                dashboard.portfolio.id,
                request,
                signal,
              )}
            />
          )}
          {page === "transition" && (
            <RebalancePage data={dashboard} onDashboardChange={acceptDashboard} />
          )}
          {page === "performance" && (
            <PerformancePage
              data={dashboard}
              onUpload={() => setUploadOpen(true)}
              range={route?.performanceRange ?? getPerformanceRange(selectedId)}
              onRangeChange={handlePerformanceRangeChange}
              onDashboardChange={acceptDashboard}
            />
          )}
          {page === "data" && (
            <DataPage
              data={dashboard}
              section={route?.dataSection}
              onSectionChange={handleDataSectionChange}
            />
          )}
        </Suspense>
        </div>
      )}
      <UploadDialog
        open={uploadOpen}
        busy={uploadBusy}
        error={uploadError}
        onClose={() => setUploadOpen(false)}
        selectedPortfolio={portfolios.find((portfolio) => portfolio.id === selectedId)}
        providerReadiness={providerReadiness}
        onPreviewCashFlows={(cashFlows, reusePriorDecisions) => previewFidelityCashFlows(
          cashFlows,
          reusePriorDecisions ? selectedId : undefined,
        )}
        onImport={handleImport}
        onPreviewUpdate={handlePreviewUpdate}
        onUpdate={handleUpdate}
      />
      <PositionInspector holding={selectedHolding} onClose={closePositionInspector} risk={dashboard?.risk} />
    </Shell>
  );
}
