import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { dashboardFixture } from "../test/dashboardFixture";
import { DataPage } from "./DataPage";

vi.mock("../api", () => ({
  fetchPortfolioRevisions: vi.fn().mockResolvedValue([]),
  holdingsExportUrl: vi.fn(() => "/holdings.csv"),
}));

afterEach(cleanup);

it("places the style licensing boundary under Data and assumptions", () => {
  render(<DataPage data={dashboardFixture()} onSectionChange={vi.fn()} />);

  expect(screen.getByText("Data & assumptions")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Assumptions & methods" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Style-exposure methodology" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Licensing and model boundaries" })).toBeInTheDocument();
  expect(screen.getByText(/not licensed MSCI Barra output/i)).toBeInTheDocument();
  expect(screen.getByText(/Missing weight remains explicit/i)).toBeInTheDocument();
  expect(screen.getByText("Available · 3 return observations")).toBeInTheDocument();
  expect(screen.queryByText(/Modified Dietz/i)).not.toBeInTheDocument();
});
