import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fetchDashboard, fetchPortfolios, fetchProviderReadiness } from "./api";
import App from "./App";
import { rememberWorkspaceRoute } from "./lib/workspacePreferences";
import { dashboardFixture } from "./test/dashboardFixture";

vi.mock("./api", () => ({
  fetchDashboard: vi.fn(),
  fetchFullRiskMatrix: vi.fn(),
  fetchPortfolios: vi.fn(),
  fetchProviderReadiness: vi.fn(),
  importFidelityEvidence: vi.fn(),
  previewFidelityCashFlows: vi.fn(),
  refreshSecurityHistory: vi.fn(),
}));
vi.mock("./components/CapabilityStrip", () => ({
  CapabilityStrip: () => <div role="region" aria-label="Analysis availability" />,
}));
vi.mock("./components/PositionInspector", () => ({
  PositionInspector: ({ holding }: { holding?: { symbol: string } | null }) => (
    holding ? <div>Inspector {holding.symbol}</div> : null
  ),
}));
vi.mock("./components/UploadDialog", () => ({ UploadDialog: () => null }));
vi.mock("./pages/OverviewPage", () => ({ OverviewPage: () => <h1>Home view</h1> }));
vi.mock("./pages/PerformancePage", () => ({ PerformancePage: () => <h1>Performance view</h1> }));
vi.mock("./pages/RiskPage", () => ({ RiskPage: () => <h1>Risk view</h1> }));
vi.mock("./pages/FactorPage", () => ({ FactorPage: () => <h1>Exposure view</h1> }));
vi.mock("./pages/PassiveComparisonPage", () => ({ PassiveComparisonPage: () => <h1>Passive view</h1> }));
vi.mock("./pages/RebalancePage", () => ({ RebalancePage: () => <h1>Transition view</h1> }));
vi.mock("./pages/DataPage", () => ({ DataPage: () => <h1>Data view</h1> }));

const portfolios = [
  { id: "one", name: "First", source_label: "test", snapshot_date: "2026-07-10", created_at: "2026-07-10T12:00:00Z", updated_at: "2026-07-10T12:00:00Z", revision_number: 1, is_demo: false },
  { id: "two", name: "Second", source_label: "test", snapshot_date: "2026-07-11", created_at: "2026-07-11T12:00:00Z", updated_at: "2026-07-11T12:00:00Z", revision_number: 1, is_demo: false },
];

function dashboard(portfolioId: string) {
  const data = dashboardFixture();
  data.portfolio = { ...data.portfolio, id: portfolioId, name: portfolioId === "one" ? "First" : "Second" };
  return data;
}

describe("App route state", () => {
  beforeEach(() => {
    vi.spyOn(window, "scrollTo").mockImplementation(() => undefined);
    vi.mocked(fetchPortfolios).mockResolvedValue(portfolios);
    vi.mocked(fetchProviderReadiness).mockResolvedValue({
      market_data_configured: true,
      factor_source_configured: true,
      detail: "Provider-backed analysis is configured.",
      unavailable_capabilities: [],
    });
    vi.mocked(fetchDashboard).mockImplementation(async (portfolioId) => dashboard(portfolioId));
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("loads a deep link, pushes navigation, changes portfolio in the path, and handles popstate", async () => {
    window.history.replaceState(null, "", "/portfolios/one/risk?holding=AAA");
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Risk view" })).toBeInTheDocument();
    expect(await screen.findByText("Inspector AAA")).toBeInTheDocument();
    expect(window.location.pathname).toBe("/portfolios/one/risk");
    expect(window.location.search).toBe("?holding=AAA");

    fireEvent.click(screen.getByRole("link", { name: "Strategy Tear Sheet" }));
    expect(
      await screen.findByRole("heading", { name: "Performance view" }),
    ).toBeInTheDocument();
    expect(window.location.pathname).toBe("/portfolios/one/performance");

    fireEvent.change(screen.getByRole("combobox", { name: "Portfolio" }), {
      target: { value: "two" },
    });
    await waitFor(() => expect(fetchDashboard).toHaveBeenLastCalledWith("two"));
    expect(window.location.pathname).toBe("/portfolios/two/performance");

    window.history.pushState(null, "", "/portfolios/two/data?section=exclusions");
    window.dispatchEvent(new PopStateEvent("popstate"));
    await waitFor(() => expect(screen.getByRole("heading", { name: "Data view" })).toBeInTheDocument());
    expect(window.location.search).toBe("?section=exclusions");
  });

  it("restores the last valid portfolio and view only from the unscoped root", async () => {
    rememberWorkspaceRoute("two", "passive-comparison");
    window.history.replaceState(null, "", "/");
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Passive view" })).toBeInTheDocument();
    expect(window.location.pathname).toBe("/portfolios/two/passive-comparison");
    expect(fetchDashboard).toHaveBeenCalledWith("two");
  });

  it("keeps the analysis availability strip off the Factors page", async () => {
    window.history.replaceState(null, "", "/portfolios/one/exposures");
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Exposure view" })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Analysis availability" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("link", { name: "Portfolio" }));
    expect(screen.getByRole("region", { name: "Analysis availability" })).toBeInTheDocument();
  });
});
