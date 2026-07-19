import type { ReactNode } from "react";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { dashboardFixture } from "../test/dashboardFixture";
import { RiskPage } from "./RiskPage";

vi.mock("recharts", () => {
  const Container = ({ children }: { children?: ReactNode }) => <div>{children}</div>;
  const Empty = () => null;
  return {
    Area: Empty,
    AreaChart: Container,
    Bar: Container,
    BarChart: Container,
    CartesianGrid: Empty,
    Cell: Empty,
    Legend: Empty,
    Line: Empty,
    LineChart: Container,
    Pie: Container,
    PieChart: Container,
    ReferenceArea: Empty,
    ReferenceLine: Empty,
    ResponsiveContainer: Container,
    Tooltip: Empty,
    XAxis: Empty,
    YAxis: Empty,
  };
});

afterEach(cleanup);

test("compares modeled capital with modeled risk and supports keyboard drill-down", () => {
  const data = dashboardFixture();
  const onSelect = vi.fn();

  render(<RiskPage data={data} onSelect={onSelect} />);

  const summary = screen.getByRole("region", { name: "Modeled risk summary" });
  expect(within(summary).getByText("18%")).toBeInTheDocument();
  expect(within(summary).getByText("1.7")).toBeInTheDocument();
  expect(within(summary).getByText("2 modeled positions")).toBeInTheDocument();
  expect(within(summary).getByText("AAA · 78%")).toBeInTheDocument();
  expect(within(summary).getByText("90%")).toBeInTheDocument();
  expect(within(summary).getByRole("button", { name: "Explain Modeled annual volatility" }))
    .toHaveAccessibleDescription(/expressed as a yearly rate. Higher means larger swings/);
  expect(within(summary).getByRole("button", { name: "Explain Effective risk contributors" }))
    .toHaveAccessibleDescription(/equally important risk contributors would produce the same concentration/);
  expect(within(summary).getByRole("button", { name: "Explain Largest contributor" }))
    .toHaveAccessibleDescription(/largest share of the portfolio's modeled risk/);
  expect(within(summary).getByRole("button", { name: "Explain Modeled value coverage" }))
    .toHaveAccessibleDescription(/Unsupported holdings are left out rather than estimated/);
  expect(screen.queryByText(/primarily a concentration signal, not company-specific measured risk/i)).not.toBeInTheDocument();

  const table = screen.getByRole("table", { name: "Modeled capital and risk contribution by position" });
  expect(within(table).getByText("Weighted average correlation")).toBeInTheDocument();
  expect(within(table).getByRole("columnheader", { name: "Modeled capital" })).toBeInTheDocument();
  const capitalHelp = within(table).getByRole("button", { name: "Explain Modeled capital" });
  expect(capitalHelp).toHaveAccessibleDescription(
    "The share of the model-covered portfolio invested in this position.",
  );
  expect(within(table).getByRole("button", { name: "Explain Modeled risk" }))
    .toHaveAccessibleDescription("The share of the portfolio's modeled risk coming from this position.");
  expect(within(table).getByRole("button", { name: "Explain Risk − capital" }))
    .toHaveAccessibleDescription(/Positive means its share of risk is larger than its share of capital/);
  expect(within(table).getByRole("button", { name: "Explain Annualized volatility" }))
    .toHaveAccessibleDescription(/Higher means larger swings/);
  expect(within(table).getByRole("button", { name: "Explain Weighted average correlation" }))
    .toHaveAccessibleDescription(/giving more weight to larger holdings/);
  expect(screen.getAllByRole("tooltip")).toHaveLength(10);
  const capitalTooltip = document.getElementById(capitalHelp.getAttribute("aria-describedby")!);
  fireEvent.focus(capitalHelp);
  expect(capitalTooltip).toHaveClass("is-visible");
  fireEvent.blur(capitalHelp);
  expect(capitalTooltip).not.toHaveClass("is-visible");
  const aaaRow = within(table).getByRole("row", { name: /AAA Alpha Industries/i });
  expect(within(aaaRow).getByText("66.7%")).toBeInTheDocument();
  expect(within(aaaRow).getByText("78%")).toBeInTheDocument();
  expect(within(aaaRow).getByText("+11.3 pp")).toBeInTheDocument();
  expect(within(aaaRow).queryByText("60%")).not.toBeInTheDocument();

  fireEvent.click(within(aaaRow).getByRole("button", { name: /AAA Alpha Industries/i }));
  expect(onSelect).toHaveBeenLastCalledWith(data.holdings[0]);
  const bbbRow = within(table).getByRole("row", { name: /BBB Balanced Beta ETF/i });
  fireEvent.click(within(bbbRow).getByRole("button", { name: /BBB Balanced Beta ETF/i }));
  expect(onSelect).toHaveBeenLastCalledWith(data.holdings[1]);
  expect(screen.getByRole("region", { name: "Scrollable modeled position comparison" })).toHaveAttribute("tabindex", "0");

  expect(screen.getByRole("heading", { name: "1 excluded position" })).toBeInTheDocument();
  expect(screen.getByText("Private holdings do not have risk-model support.")).toBeInTheDocument();
});

test("switches among backend stress scenarios and keeps the non-forecast boundary adjacent", () => {
  const data = dashboardFixture();
  render(<RiskPage data={data} onSelect={vi.fn()} />);

  expect(screen.getByRole("button", { name: /Largest modeled non-cash position down 30%/ })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByText("-$18,000")).toBeInTheDocument();
  expect(screen.getByText("$82,000")).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: /All modeled non-cash positions down 15%/i }));

  expect(screen.getByText("-$13,500")).toBeInTheDocument();
  expect(screen.getByText("$86,500")).toBeInTheDocument();
  expect(screen.getByText(/Risk-model coverage is 90% of total positive value/i)).toBeInTheDocument();
  expect(screen.getByText(/Cash and unsupported holdings remain unchanged in all current scenarios/i)).toBeInTheDocument();
  expect(screen.getByText(/not a forecast, probability estimate, or trade instruction/i)).toBeInTheDocument();
});

test("runs a benchmark decline preset and explains the current-holdings response", async () => {
  const data = dashboardFixture();
  const next = structuredClone(data.risk.benchmark_stress!);
  next.shock = -0.4;
  next.portfolio_impact = -0.384;
  next.relative_impact = 0.016;
  next.value_impact = -38_400;
  next.ending_value = 61_600;
  next.drivers[0].estimated_return = -0.48;
  next.drivers[0].value_impact = -28_800;
  next.drivers[1].estimated_return = -0.32;
  next.drivers[1].value_impact = -9_600;
  const onRunBenchmarkStress = vi.fn().mockResolvedValue(next);

  render(
    <RiskPage
      data={data}
      onSelect={vi.fn()}
      onRunBenchmarkStress={onRunBenchmarkStress}
    />,
  );

  expect(screen.getByRole("heading", { name: "If SPY falls 30%" })).toBeInTheDocument();
  expect(screen.getByText("1.2 pp less downside than SPY")).toBeInTheDocument();
  expect(screen.getByRole("table", { name: "Holding drivers of benchmark stress" })).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "40%" }));

  await waitFor(() => expect(onRunBenchmarkStress).toHaveBeenCalledWith(-0.4, expect.any(AbortSignal)));
  expect(await screen.findByRole("heading", { name: "If SPY falls 40%" })).toBeInTheDocument();
  expect(screen.getByText("-38.4%")).toBeInTheDocument();
  expect(screen.getByText("1.6 pp less downside than SPY")).toBeInTheDocument();
  expect(screen.getByText("-$38,400")).toBeInTheDocument();
  const stressSection = screen.getByRole("heading", { name: "Estimate the response to a market decline" }).closest("section");
  expect(stressSection).not.toBeNull();
  expect(within(stressSection!).getByText("90%")).toBeInTheDocument();
});

test("rejects a benchmark decline outside the governed input range in the browser", () => {
  const data = dashboardFixture();
  const onRunBenchmarkStress = vi.fn();
  render(
    <RiskPage
      data={data}
      onSelect={vi.fn()}
      onRunBenchmarkStress={onRunBenchmarkStress}
    />,
  );

  const input = screen.getByLabelText(/If the benchmark falls/);
  fireEvent.change(input, { target: { value: "75" } });

  expect(screen.getByText("Enter a decline from 1% to 60%.")).toBeInTheDocument();
  expect(input).toHaveAttribute("aria-invalid", "true");
  expect(onRunBenchmarkStress).not.toHaveBeenCalled();
});

test("keeps a slower benchmark response from replacing the latest selected shock", async () => {
  const data = dashboardFixture();
  const pending = new Map<number, (value: NonNullable<typeof data.risk.benchmark_stress>) => void>();
  const onRunBenchmarkStress = vi.fn((shock: number) => new Promise<NonNullable<typeof data.risk.benchmark_stress>>((resolve) => {
    pending.set(shock, resolve);
  }));
  render(
    <RiskPage
      data={data}
      onSelect={vi.fn()}
      onRunBenchmarkStress={onRunBenchmarkStress}
    />,
  );

  fireEvent.click(screen.getByRole("button", { name: "10%" }));
  fireEvent.click(screen.getByRole("button", { name: "20%" }));
  const latest = structuredClone(data.risk.benchmark_stress!);
  latest.shock = -0.2;
  latest.portfolio_impact = -0.192;
  const stale = structuredClone(data.risk.benchmark_stress!);
  stale.shock = -0.1;
  stale.portfolio_impact = -0.096;

  await act(async () => pending.get(-0.2)!(latest));
  expect(await screen.findByRole("heading", { name: "If SPY falls 20%" })).toBeInTheDocument();
  await act(async () => pending.get(-0.1)!(stale));

  await waitFor(() => {
    expect(screen.getByRole("heading", { name: "If SPY falls 20%" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "If SPY falls 10%" })).not.toBeInTheDocument();
  });
});

test("keeps a custom benchmark shock through same-revision dashboard refreshes", async () => {
  const data = dashboardFixture();
  const custom = structuredClone(data.risk.benchmark_stress!);
  custom.shock = -0.5;
  custom.portfolio_impact = -0.48;
  custom.relative_impact = 0.02;
  custom.value_impact = -48_000;
  custom.ending_value = 52_000;
  const onRunBenchmarkStress = vi.fn().mockResolvedValue(custom);
  const view = render(
    <RiskPage
      data={data}
      onSelect={vi.fn()}
      onRunBenchmarkStress={onRunBenchmarkStress}
    />,
  );

  const input = screen.getByLabelText(/If the benchmark falls/);
  fireEvent.change(input, { target: { value: "50" } });
  fireEvent.blur(input);

  expect(await screen.findByRole("heading", { name: "If SPY falls 50%" })).toBeInTheDocument();
  expect(input).toHaveValue(50);

  const refreshed = structuredClone(data);
  refreshed.risk.benchmark_stress!.detail = "Same portfolio revision refreshed in the background.";
  view.rerender(
    <RiskPage
      data={refreshed}
      onSelect={vi.fn()}
      onRunBenchmarkStress={onRunBenchmarkStress}
    />,
  );

  expect(screen.getByRole("heading", { name: "If SPY falls 50%" })).toBeInTheDocument();
  expect(input).toHaveValue(50);
  expect(onRunBenchmarkStress).toHaveBeenCalledTimes(1);
});

test("inspects proxy correlation by default and switches to exact annual covariance", () => {
  const data = dashboardFixture();
  render(<RiskPage data={data} onSelect={vi.fn()} />);

  expect(screen.getByRole("heading", { name: "How your holdings move together" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Correlation" })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByRole("button", { name: "Covariance" })).toHaveAttribute("aria-pressed", "false");
  expect(screen.getByRole("table", { name: "Proxy correlation by modeled asset" })).toBeInTheDocument();
  expect(screen.getByRole("cell", { name: "AAA and BBB: correlation 25%" })).toHaveTextContent("25%");
  expect(screen.getByText("Top 2 of 2 modeled assets")).toBeInTheDocument();
  expect(screen.getByText("100% of modeled capital represented here. All 2 remain in calculations.")).toBeInTheDocument();
  expect(screen.queryByText(/0 historical security-return observations/i)).not.toBeInTheDocument();
  expect(screen.getByRole("scrollbar", { name: "Compact matrix horizontal scrollbar" }))
    .toHaveAttribute("aria-orientation", "horizontal");
  expect(screen.getByRole("scrollbar", { name: "Compact matrix vertical scrollbar" }))
    .toHaveAttribute("aria-orientation", "vertical");

  const diagonal = screen.getByRole("cell", { name: "AAA with itself: correlation 100%" });
  fireEvent.keyDown(diagonal, { key: "ArrowRight" });
  expect(screen.getByText("AAA × BBB")).toBeInTheDocument();
  expect(screen.getByText("Correlation · 25%")).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Covariance" }));

  expect(screen.getByRole("button", { name: "Covariance" })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByRole("table", { name: "Proxy covariance by modeled asset" })).toBeInTheDocument();
  expect(screen.getByRole("cell", { name: "AAA and BBB: annual decimal-return covariance 0.0220" })).toHaveAttribute("tabindex", "0");
  expect(screen.getByText("Annual decimal-return covariance · 0.0220")).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Scrollable covariance matrix" })).not.toHaveAttribute("tabindex");
});

test("keeps matrix truncation scope in the compact header", () => {
  const { data, fullMatrix } = expandedMatrixFixture();
  const onLoadFullRiskMatrix = vi.fn().mockResolvedValue(fullMatrix);
  render(
    <RiskPage
      data={data}
      onSelect={vi.fn()}
      onLoadFullRiskMatrix={onLoadFullRiskMatrix}
    />,
  );

  expect(screen.getByText("Top 2 of 24 modeled assets")).toBeInTheDocument();
  expect(screen.getByText("82% of modeled capital represented here. All 24 remain in calculations.")).toBeInTheDocument();
  expect(screen.queryByText(/smaller modeled positions are omitted from this view/i)).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Show all 24" })).toBeInTheDocument();
});

test("opens, searches, switches, and closes the virtualized full matrix", async () => {
  const { data, fullMatrix } = expandedMatrixFixture();
  const onLoadFullRiskMatrix = vi.fn().mockResolvedValue(fullMatrix);
  render(
    <RiskPage
      data={data}
      onSelect={vi.fn()}
      onLoadFullRiskMatrix={onLoadFullRiskMatrix}
    />,
  );

  const trigger = screen.getByRole("button", { name: "Show all 24" });
  trigger.focus();
  fireEvent.click(trigger);

  expect(onLoadFullRiskMatrix).toHaveBeenCalledOnce();
  const dialog = await screen.findByRole("dialog", { name: "Proxy correlation & covariance" });
  expect(dialog).toHaveAttribute("aria-modal", "true");
  expect(within(dialog).getByText("24 modeled assets · 576 pair relationships")).toBeInTheDocument();
  expect(within(dialog).queryByText(/virtualized/i)).not.toBeInTheDocument();
  const grid = within(dialog).getByRole("grid", { name: "Complete proxy correlation matrix" });
  expect(grid).toHaveAttribute("aria-rowcount", "25");
  expect(grid).toHaveAttribute("aria-colcount", "25");
  expect(within(grid).getAllByRole("gridcell").length).toBeLessThan(24 * 24);
  expect(within(dialog).getByRole("scrollbar", { name: "Complete matrix horizontal scrollbar" }))
    .toHaveAttribute("aria-controls", grid.id);
  expect(within(dialog).getByRole("scrollbar", { name: "Complete matrix vertical scrollbar" }))
    .toHaveAttribute("aria-controls", grid.id);

  fireEvent.change(within(dialog).getByRole("combobox", { name: "Find ticker" }), {
    target: { value: "ASSET-24" },
  });
  fireEvent.click(within(dialog).getByRole("button", { name: "Go" }));
  expect(within(dialog).getByText("ASSET-24 × ASSET-24")).toBeInTheDocument();
  expect(within(grid).getByRole("gridcell", { name: "ASSET-24 with itself: correlation 100%" })).toBeInTheDocument();

  fireEvent.click(within(dialog).getByRole("button", { name: "Covariance" }));
  expect(within(dialog).getByRole("grid", { name: "Complete proxy covariance matrix" })).toBeInTheDocument();
  expect(within(dialog).getByText("Annual decimal-return covariance · 0.1600")).toBeInTheDocument();

  fireEvent.keyDown(document, { key: "Escape" });
  expect(screen.queryByRole("dialog", { name: "Proxy correlation & covariance" })).not.toBeInTheDocument();
  expect(trigger).toHaveFocus();
});

test("keeps the compact matrix available when the full-matrix request fails", async () => {
  const { data } = expandedMatrixFixture();
  const onLoadFullRiskMatrix = vi.fn().mockRejectedValue(new Error("Full matrix unavailable"));
  render(
    <RiskPage
      data={data}
      onSelect={vi.fn()}
      onLoadFullRiskMatrix={onLoadFullRiskMatrix}
    />,
  );

  fireEvent.click(screen.getByRole("button", { name: "Show all 24" }));

  expect(await screen.findByRole("alert")).toHaveTextContent("Full matrix unavailable");
  expect(screen.getByRole("table", { name: "Proxy correlation by modeled asset" })).toBeInTheDocument();
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Show all 24" })).not.toBeDisabled();
});

test("leads with evidence quality and material limits before technical calculation detail", () => {
  const { container } = render(<RiskPage data={dashboardFixture()} onSelect={vi.fn()} />);

  expect(screen.getByText("Evidence quality · Low")).toBeInTheDocument();
  expect(screen.getByText("Asset-type risk estimate")).toBeInTheDocument();
  expect(container.querySelector(".risk-heading-meta")).not.toHaveTextContent("proxy_covariance_v1");
  expect(screen.getByText("Jul 10, 2026")).toBeInTheDocument();
  expect(screen.getByText("No security-level return history")).toBeInTheDocument();
  expect(screen.getByText("12%")).toBeInTheDocument();
  expect(screen.getByText(/reduction versus perfect co-movement using the same asset volatilities/i)).toBeInTheDocument();

  const summary = screen.getByText("How risk is calculated").closest("summary");
  const disclosure = summary?.closest("details");
  expect(disclosure).not.toHaveAttribute("open");
  fireEvent.click(summary!);
  expect(disclosure).toHaveAttribute("open");
  expect(screen.getByText("Price-return observations")).toBeInTheDocument();
  expect(screen.getByText(/Annual volatility priors: stocks and other holdings 40%/)).toBeInTheDocument();
  expect(screen.getByText(/Constant correlations: same non-cash type 35%/)).toBeInTheDocument();
});

function expandedMatrixFixture() {
  const data = dashboardFixture();
  const symbols = ["AAA", "BBB", ...Array.from(
    { length: 22 },
    (_, index) => `ASSET-${String(index + 3).padStart(2, "0")}`,
  )];
  const fullMatrix = {
    symbols,
    correlation: symbols.map((_, row) => symbols.map((__, column) => row === column ? 1 : 0.25)),
    covariance: symbols.map((_, row) => symbols.map((__, column) => row === column ? 0.16 : 0.04)),
    total_modeled_assets: symbols.length,
    default_display_asset_count: 2,
    default_displayed_modeled_value_share: 0.82,
  };
  data.risk.matrix = {
    ...fullMatrix,
    symbols: symbols.slice(0, 2),
    correlation: fullMatrix.correlation.slice(0, 2).map((row) => row.slice(0, 2)),
    covariance: fullMatrix.covariance.slice(0, 2).map((row) => row.slice(0, 2)),
  };
  return { data, fullMatrix };
}

test("labels and explains a historical shrinkage matrix", () => {
  const data = dashboardFixture();
  data.risk.model = "historical_shrinkage_v1";
  data.risk.detail = "Synthetic historical risk fixture.";
  data.risk.evidence = {
    status: "historical_adjusted_returns",
    confidence: "medium",
    security_return_observations: 1_259,
    provider: "tiingo",
    estimator: "Ledoit-Wolf shrinkage",
    start_date: "2021-07-13",
    end_date: "2026-07-10",
    annualization_periods: 252,
    shrinkage: 0.18,
    observed_inputs: ["Tiingo adjusted daily closes"],
    assumed_inputs: ["Simple daily returns"],
    limitations: ["Security returns are not account returns."],
    exclusions: [{ symbol: "CASH", reason: "Cash has no governed EOD return series." }],
    history_exceptions: [{
      symbol: "AAA",
      reason: "Included because it is material and retains enough shared history.",
      portfolio_weight: 0.6,
      price_observations: 730,
      standard_price_observations: 757,
      shared_price_observations: 725,
    }],
  };

  const { container } = render(<RiskPage data={data} onSelect={vi.fn()} />);

  expect(container.querySelector(".model-callout--risk")).not.toBeInTheDocument();
  expect(screen.queryByText("Historical adjusted-return covariance.")).not.toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "How your holdings move together" })).toBeInTheDocument();
  expect(screen.getByRole("table", { name: "Historical correlation by modeled asset" })).toBeInTheDocument();
  expect(screen.getByText(/CASH — Cash is excluded because this app does not have daily return history for it/i)).toBeInTheDocument();
  expect(screen.getByText(/AAA — Included because it is material/i)).toBeInTheDocument();

  const summary = screen.getByText("How risk is calculated").closest("summary");
  const disclosure = summary?.closest("details");
  expect(disclosure).not.toHaveAttribute("open");
  fireEvent.click(summary!);
  expect(disclosure).toHaveAttribute("open");
  expect(screen.getByText("Price-return observations")).toBeInTheDocument();
  expect(screen.getByText("1,259")).toBeInTheDocument();
  expect(screen.getByText("Ledoit-Wolf shrinkage")).toBeInTheDocument();
  expect(screen.getByText("252 return periods")).toBeInTheDocument();
  expect(within(disclosure!).getByText("18%")).toBeInTheDocument();
});

test("presents synthetic demo provenance without an internal provider identifier", () => {
  const data = dashboardFixture();
  data.risk.model = "historical_shrinkage_v1";
  data.risk.evidence.status = "historical_adjusted_returns";
  data.risk.evidence.provider = "synthetic_demo";

  render(<RiskPage data={data} onSelect={vi.fn()} />);

  expect(screen.getByText("Synthetic demo")).toBeInTheDocument();
  expect(screen.queryByText("synthetic_demo")).not.toBeInTheDocument();
});

test("labels observed prices as a hypothetical portfolio for the historical demo", () => {
  const data = dashboardFixture();
  data.portfolio.is_demo = true;
  data.risk.model = "historical_shrinkage_v1";
  data.risk.evidence.status = "historical_adjusted_returns";
  data.risk.evidence.provider = "tiingo_demo_snapshot";
  data.risk.benchmark_stress!.benchmark_provider = "tiingo_demo_snapshot";

  render(<RiskPage data={data} onSelect={vi.fn()} />);

  expect(screen.getByText("Observed prices · hypothetical portfolio")).toBeInTheDocument();
  expect(screen.getByText(/Set a decline for the bundled SPY return history/)).toBeInTheDocument();
  expect(screen.queryByText("Synthetic demo")).not.toBeInTheDocument();
});

test("resumes missing security history and reports the aggregate outcome", () => {
  const data = dashboardFixture();
  const onRefreshHistory = vi.fn();
  data.risk.evidence.exclusions = [
    {
      symbol: "UNSUPPORTED",
      reason: "No cached Tiingo adjusted-close history is available.",
    },
  ];
  const { rerender } = render(
    <RiskPage
      data={data}
      onSelect={vi.fn()}
      onRefreshHistory={onRefreshHistory}
    />,
  );

  fireEvent.click(screen.getByRole("button", { name: "Fetch missing history" }));
  expect(onRefreshHistory).toHaveBeenCalledOnce();

  rerender(
    <RiskPage
      data={data}
      onSelect={vi.fn()}
      onRefreshHistory={onRefreshHistory}
      historyRefreshBusy
    />,
  );
  expect(screen.getByRole("button", { name: "Fetching history…" })).toBeDisabled();

  data.risk.evidence.exclusions = [];
  rerender(
    <RiskPage
      data={data}
      onSelect={vi.fn()}
      onRefreshHistory={onRefreshHistory}
      historyRefreshResult={{
        status: "refreshed",
        provider: "tiingo",
        requested_assets: 77,
        refreshed_assets: 32,
        cached_assets: 45,
        failed_assets: 0,
        deferred_assets: 0,
        detail: "Synthetic completion.",
        issue_code: null,
      }}
    />,
  );

  expect(screen.queryByRole("button", { name: "Fetch missing history" })).not.toBeInTheDocument();
  const status = screen.getByRole("status");
  expect(status).toHaveTextContent("Security history refresh complete");
  expect(status).toHaveTextContent("32 fetched · 45 reused · 0 failed · 0 deferred");
});

test("shows an explicit unavailable state without leaking modeled figures or stresses", () => {
  const data = dashboardFixture();
  data.risk.available = false;
  data.risk.model = "Unavailable";
  data.risk.detail = "At least two supported positive-value holdings are required.";
  data.risk.evidence.status = "unavailable";
  data.risk.evidence.confidence = null;
  data.risk.evidence.observed_inputs = [];
  data.risk.evidence.assumed_inputs = [];
  data.risk.evidence.limitations = [data.risk.detail];
  data.risk.modeled_volatility = null;
  data.risk.effective_risk_contributors = null;
  data.risk.largest_contributor_symbol = null;
  data.risk.largest_contributor_share = null;
  data.risk.largest_contributor_delta = null;
  data.risk.diversification_benefit = null;
  data.risk.matrix = null;
  data.risk.stress_scenarios = [];

  render(<RiskPage data={data} onSelect={vi.fn()} />);

  const unavailableHeading = screen.getByRole("heading", { name: "Risk analysis is unavailable for this snapshot" });
  const unavailableSection = unavailableHeading.closest("section");
  expect(unavailableSection).not.toBeNull();
  expect(within(unavailableSection!).getByText("At least two supported positive-value holdings are required.")).toBeInTheDocument();
  const excludedItem = screen.getByText("UNSUPPORTED").closest("li");
  expect(excludedItem).toHaveTextContent("Private holdings do not have risk-model support.");
  expect(screen.queryByRole("region", { name: "Modeled risk summary" })).not.toBeInTheDocument();
  expect(screen.queryByRole("table", { name: "Modeled capital and risk contribution by position" })).not.toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Estimate the response to a market decline" })).not.toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "See what a fixed shock would change" })).not.toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "How your holdings move together" })).not.toBeInTheDocument();
  expect(screen.queryByText("12%")).not.toBeInTheDocument();
  expect(screen.getByText("Evidence quality unavailable")).toBeInTheDocument();
  expect(screen.getByText("Not rated")).toBeInTheDocument();
});
