import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { dashboardFixture } from "../test/dashboardFixture";
import { DataPage } from "./DataPage";

vi.mock("../api", () => ({
  fetchPortfolioRevisions: vi.fn().mockResolvedValue([]),
  holdingsExportUrl: vi.fn(() => "/holdings.csv"),
}));

afterEach(cleanup);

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
