import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { resetHistoryWindow, updateHistoryWindow } from "../api";
import { dashboardFixture } from "../test/dashboardFixture";
import { HistoryWindowControl } from "./HistoryWindowControl";

vi.mock("../api", () => ({
  resetHistoryWindow: vi.fn(),
  updateHistoryWindow: vi.fn(),
}));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

function adjustableFixture() {
  const data = dashboardFixture();
  data.portfolio.is_demo = true;
  data.tear_sheet = { ...data.tear_sheet, start_date: "2023-07-03", end_date: "2026-07-10" };
  data.history_window = {
    adjustable: true,
    is_default: true,
    start_date: "2023-07-03",
    end_date: "2026-07-10",
    default_start_date: "2023-07-03",
    default_end_date: "2026-07-10",
    requested_start_date: null,
    requested_end_date: null,
    observations: 758,
    detail: "Fixed bundled span of 758 trading days.",
  };
  return data;
}

describe("HistoryWindowControl", () => {
  it("shows a read-only period chip when the window cannot change", () => {
    const data = dashboardFixture();
    data.tear_sheet = { ...data.tear_sheet, start_date: "2023-07-03", end_date: "2026-07-10" };
    render(<HistoryWindowControl data={data} />);
    expect(screen.getByLabelText(/Report period/)).toBeInTheDocument();
    expect(screen.queryByLabelText("Analysis window start date")).not.toBeInTheDocument();
  });

  it("applies a new span through the API and hands back the refreshed dashboard", async () => {
    const data = adjustableFixture();
    const refreshed = adjustableFixture();
    refreshed.history_window = {
      ...refreshed.history_window!,
      is_default: false,
      start_date: "2020-01-02",
      end_date: "2026-07-10",
      requested_start_date: "2020-01-01",
      requested_end_date: "2026-07-10",
      observations: 1_640,
      detail: "1640 shared trading days from locally cached fund history. The span was trimmed.",
    };
    vi.mocked(updateHistoryWindow).mockResolvedValue(refreshed);
    const onDashboardChange = vi.fn();
    const { rerender } = render(<HistoryWindowControl data={data} onDashboardChange={onDashboardChange} />);

    expect(screen.getByRole("button", { name: "Apply" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Analysis window start date"), { target: { value: "2020-01-01" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply" }));

    await waitFor(() => expect(onDashboardChange).toHaveBeenCalledWith(refreshed));
    expect(updateHistoryWindow).toHaveBeenCalledWith(
      data.portfolio.id,
      { start_date: "2020-01-01", end_date: "2026-07-10" },
      expect.any(AbortSignal),
    );

    rerender(<HistoryWindowControl data={refreshed} onDashboardChange={onDashboardChange} />);
    expect(screen.getByRole("status")).toHaveTextContent("Jan 2, 2020 – Jul 10, 2026 · 1640 shared trading days");
    expect(screen.getByRole("status")).toHaveTextContent("The span was trimmed.");
    vi.mocked(resetHistoryWindow).mockResolvedValue(data);
    fireEvent.click(screen.getByRole("button", { name: /Reset to/ }));
    await waitFor(() => expect(resetHistoryWindow).toHaveBeenCalledWith(data.portfolio.id, expect.any(AbortSignal)));
  });

  it("rejects an inverted span before calling the API", () => {
    render(<HistoryWindowControl data={adjustableFixture()} />);
    fireEvent.change(screen.getByLabelText("Analysis window end date"), { target: { value: "2023-01-01" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply" }));
    expect(screen.getByRole("alert")).toHaveTextContent("The end date must come after the start date.");
    expect(updateHistoryWindow).not.toHaveBeenCalled();
  });
});
