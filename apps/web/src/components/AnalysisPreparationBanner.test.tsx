import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import type { AnalysisPreparation } from "../types";
import { AnalysisPreparationBanner } from "./AnalysisPreparationBanner";

function preparation(): AnalysisPreparation {
  return {
    status: "running",
    detail: "Your account is ready while its supporting analysis finishes in the background.",
    market_data_configured: true,
    factor_source_configured: true,
    requested_at: "2026-07-18T14:00:00Z",
    estimated_ready_at: "2026-07-18T15:05:00Z",
    estimate_detail: "Conservative estimate based on remaining work and local provider limits.",
    tasks: [
      {
        key: "benchmark",
        label: "Broad benchmark",
        status: "ready",
        detail: "Ready.",
        completed_units: 1,
        total_units: 1,
        cached_units: 1,
        fetched_units: 0,
        next_retry_at: null,
        estimated_ready_at: null,
      },
      {
        key: "passive_replica",
        label: "Passive comparison",
        status: "paused",
        detail: "Waiting for capacity.",
        completed_units: 4,
        total_units: 8,
        cached_units: 2,
        fetched_units: 2,
        next_retry_at: "2026-07-18T15:00:00Z",
        estimated_ready_at: "2026-07-18T15:05:00Z",
      },
      {
        key: "style_factors",
        label: "Style exposures",
        status: "running",
        detail: "Preparing holdings.",
        completed_units: 12,
        total_units: 20,
        cached_units: 8,
        fetched_units: 4,
        next_retry_at: null,
        estimated_ready_at: "2026-07-18T15:05:00Z",
      },
      {
        key: "security_history",
        label: "Historical risk inputs",
        status: "running",
        detail: "Preparing histories.",
        completed_units: 0,
        total_units: 20,
        cached_units: 0,
        fetched_units: 0,
        next_retry_at: null,
        estimated_ready_at: "2026-07-18T15:05:00Z",
      },
    ],
  };
}

test("summarizes automatic progress and routes to the detailed analysis", () => {
  const onNavigate = vi.fn();
  render(<AnalysisPreparationBanner preparation={preparation()} onNavigate={onNavigate} />);

  expect(screen.getByRole("heading", { name: "Preparing your analysis" })).toBeInTheDocument();
  expect(screen.getByText("Waiting for capacity")).toBeInTheDocument();
  expect(screen.getByText("12 of 20 prepared")).toBeInTheDocument();
  expect(screen.getByText(/Conservative estimate/)).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: /Style exposures/ }));
  expect(onNavigate).toHaveBeenCalledWith("exposures");
});

test("makes missing market-data configuration explicit without collecting a key", () => {
  const blocked = preparation();
  blocked.status = "action_required";
  blocked.market_data_configured = false;
  blocked.estimated_ready_at = null;
  blocked.tasks = blocked.tasks.map((task) => ({
    ...task,
    status: task.key === "style_factors" ? "action_required" : task.status,
  }));
  render(<AnalysisPreparationBanner preparation={blocked} onNavigate={vi.fn()} />);

  expect(screen.getByRole("heading", { name: "Some analysis needs setup" })).toBeInTheDocument();
  expect(screen.getByText("Not connected")).toBeInTheDocument();
  expect(screen.queryByLabelText(/API key/i)).not.toBeInTheDocument();
});
