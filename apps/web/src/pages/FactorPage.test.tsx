import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { dashboardFixture } from "../test/dashboardFixture";
import { FactorPage } from "./FactorPage";

afterEach(cleanup);

describe("FactorPage", () => {
  it("labels the proxy and lets keyboard-accessible rows change the driver rail", () => {
    render(<FactorPage data={dashboardFixture()} onData={vi.fn()} />);

    expect(
      screen.getByText("This is a style-factor proxy, not licensed MSCI Barra output."),
    ).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Growth" })).toBeInTheDocument();
    const valueRow = screen.getByRole("button", { name: /Value/ });
    fireEvent.click(valueRow);
    expect(valueRow).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("heading", { name: "Value" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Update evidence" }));
    expect(screen.getByRole("heading", { name: /Attach versioned security exposures/i })).toBeInTheDocument();
  });

  it("shows the evidence boundary and uncovered holdings instead of factor scores", () => {
    const data = dashboardFixture();
    data.factor_analysis = {
      ...data.factor_analysis,
      available: false,
      gate: "incomplete_coverage",
      detail: "Weighted scores require complete coverage.",
      coverage: 0.6,
      exposures: [],
      sectors: [],
      themes: [],
      countries: [],
      exclusions: [
        { symbol: "BBB", name: "Beta", weight: 0.4, reason: "No matching profile" },
      ],
    };

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByRole("heading", { name: /Attach versioned security exposures/i })).toBeInTheDocument();
    expect(screen.getByText(/BBB · 40% · No matching profile/)).toBeInTheDocument();
    expect(screen.queryByText("Current factor posture")).not.toBeInTheDocument();
  });

  it("clears a selected private file when the portfolio changes", () => {
    const first = dashboardFixture();
    first.factor_analysis = { ...first.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    const { rerender } = render(<FactorPage data={first} onData={vi.fn()} />);
    const file = new File(["synthetic"], "portfolio-one.csv", { type: "text/csv" });
    fireEvent.change(screen.getByLabelText(/Choose factor profile CSV/i), {
      target: { files: [file] },
    });
    expect(screen.getByText("portfolio-one.csv")).toBeInTheDocument();

    const second = dashboardFixture();
    second.portfolio = {
      ...second.portfolio,
      id: "portfolio-2",
      snapshot_date: "2026-07-11",
    };
    second.factor_analysis = { ...second.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    rerender(<FactorPage data={second} onData={vi.fn()} />);

    expect(screen.getByText("Choose factor profile CSV")).toBeInTheDocument();
    expect(screen.getByDisplayValue("2026-07-11")).toBeInTheDocument();
  });
});
