import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { fetchPortfolioRevisions } from "../api";
import { dashboardFixture } from "../test/dashboardFixture";
import { DataPage } from "./DataPage";

vi.mock("../api", () => ({
  accountBalancesExportUrl: vi.fn(() => "/account-balances.csv"),
  analysisExportUrl: vi.fn((_portfolioId: string, revision?: number) => (
    revision == null ? "/analysis-export.zip" : `/revisions/${revision}/analysis-export.zip`
  )),
  dailyPerformanceExportUrl: vi.fn(() => "/daily-performance.csv"),
  fetchPortfolioRevisions: vi.fn().mockResolvedValue([]),
  holdingsExportUrl: vi.fn(() => "/holdings.csv"),
}));

afterEach(cleanup);

it("offers a balance-history CSV for an imported daily account history", async () => {
  const data = dashboardFixture();
  data.portfolio.is_demo = false;

  render(<DataPage data={data} onSectionChange={vi.fn()} />);

  expect(screen.getByRole("link", { name: "Export balance history" })).toHaveAttribute(
    "href",
    "/account-balances.csv",
  );
  expect(screen.getByRole("link", { name: "Export daily performance" })).toHaveAttribute(
    "href",
    "/daily-performance.csv",
  );
  expect(screen.getByRole("link", { name: "Export holdings data" })).toHaveAttribute(
    "href",
    "/holdings.csv",
  );
  expect(screen.getByRole("link", { name: "Download full analysis" })).toHaveAttribute(
    "href",
    "/analysis-export.zip",
  );
  expect(
    await screen.findByRole("link", { name: "Download revision 1 analysis package" }),
  ).toHaveAttribute("href", "/revisions/1/analysis-export.zip");
});

it("shows revision placeholders while loading and a visible failure with retry", async () => {
  let reject: (reason: Error) => void = () => undefined;
  vi.mocked(fetchPortfolioRevisions).mockImplementationOnce(() => new Promise((_resolve, rejectPromise) => { reject = rejectPromise; }));
  vi.mocked(fetchPortfolioRevisions).mockResolvedValueOnce([
    { revision_number: 1, snapshot_date: "2026-06-30", accepted_at: "2026-07-01T00:00:00Z", current: true },
  ]);
  render(<DataPage data={dashboardFixture()} onSectionChange={vi.fn()} />);

  expect(screen.getByRole("status")).toHaveTextContent("Loading earlier revisions…");
  expect(screen.getByLabelText("Revision history loading")).toHaveAttribute("aria-busy", "true");
  reject(new Error("The local analysis server did not answer."));
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("Earlier revisions could not be loaded.");
  expect(screen.getByText("Revision 1")).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  await waitFor(() => expect(vi.mocked(fetchPortfolioRevisions).mock.calls.length).toBeGreaterThanOrEqual(2));
  await screen.findByRole("link", { name: "Download revision 1 analysis package" });
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

it("prepares an export in place instead of a dead click", async () => {
  let resolveFetch: (response: Response) => void = () => undefined;
  const fetchMock = vi.fn(() => new Promise<Response>((resolve) => { resolveFetch = resolve; }));
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("URL", { ...URL, createObjectURL: vi.fn(() => "blob:export"), revokeObjectURL: vi.fn() });
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
  render(<DataPage data={dashboardFixture()} onSectionChange={vi.fn()} />);

  const link = screen.getByRole("link", { name: "Download full analysis" });
  fireEvent.click(link);
  expect(fetchMock).toHaveBeenCalledWith("/analysis-export.zip");
  expect(screen.getByRole("link", { name: "Preparing…" })).toHaveAttribute("aria-busy", "true");
  expect(screen.getByText(/Packaging the CSV files/)).toBeInTheDocument();

  resolveFetch(new Response(new Blob(["zip"]), { status: 200, headers: { "content-disposition": "attachment; filename=\"demo-analysis.zip\"" } }));
  await screen.findByRole("link", { name: "Download full analysis" });
  expect(click).toHaveBeenCalledTimes(1);
  vi.unstubAllGlobals();
  click.mockRestore();
});

it("explains a failed export on the button", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("", { status: 500 })));
  render(<DataPage data={dashboardFixture()} onSectionChange={vi.fn()} />);
  fireEvent.click(screen.getByRole("link", { name: "Export holdings data" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("could not be prepared (status 500)");
  vi.unstubAllGlobals();
});

it("does not present account balances from an illustrative demo as user history", () => {
  render(<DataPage data={dashboardFixture()} onSectionChange={vi.fn()} />);

  expect(screen.queryByRole("link", { name: "Export balance history" })).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Export daily performance" })).toBeInTheDocument();
});

it("places the style licensing boundary under Data and assumptions", () => {
  const data = dashboardFixture();
  data.capabilities = [
    {
      key: "performance",
      label: "Performance estimate",
      available: true,
      status: "Modified Dietz estimate",
      detail: "Synthetic monthly estimate.",
    },
    {
      key: "tax",
      label: "Tax-aware transition",
      available: false,
      status: "Needs tax lots",
      detail: "Aggregate cost basis is insufficient for lot-aware trade analysis.",
    },
  ];
  render(<DataPage data={data} onSectionChange={vi.fn()} />);

  expect(screen.getByText("Data & assumptions")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Availability" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Assumptions & methods" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Estimated" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Unavailable" })).toBeInTheDocument();
  expect(screen.getByText(/cash flows are assumed to occur halfway through each period/i)).toBeInTheDocument();
  expect(screen.getByText(/add purchase date, quantity, and cost basis for each tax lot/i)).toBeInTheDocument();
  expect(screen.queryByText("Needs tax lots")).not.toBeInTheDocument();
  expect(screen.getByText("Available · 3 return observations")).toBeInTheDocument();

  const styleSummary = screen.getByText("How style exposures are calculated").closest("summary");
  const styleDisclosure = styleSummary?.closest("details");
  expect(styleDisclosure).not.toHaveAttribute("open");
  fireEvent.click(styleSummary!);
  expect(styleDisclosure).toHaveAttribute("open");
  expect(screen.getByText(/not licensed MSCI Barra output/i)).toBeInTheDocument();
  expect(screen.getByText(/Missing weight remains explicit/i)).toBeInTheDocument();

  const performanceSummary = screen.getByText("How performance is calculated").closest("summary");
  fireEvent.click(performanceSummary!);
  expect(performanceSummary?.closest("details")).toHaveAttribute("open");
  expect(screen.getByText(/using the Modified Dietz method/i)).toBeInTheDocument();
});
