import { fireEvent, render, screen, within } from "@testing-library/react";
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
  expect(screen.getByText("4 of 8 processed · waiting")).toBeInTheDocument();
  expect(screen.getByText("12 of 20 processed")).toBeInTheDocument();
  expect(screen.getByText("Waiting for capacity.")).toBeVisible();
  expect(screen.getByText(/Resumes automatically/)).toBeVisible();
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

test("distinguishes completed collection from a historical-risk model gate", () => {
  const gated = preparation();
  gated.status = "partial";
  gated.estimated_ready_at = null;
  gated.tasks = gated.tasks.map((task) => task.key === "security_history" ? {
    ...task,
    status: "not_eligible",
    detail: "Only one security has the required exact shared dates.",
    completed_units: 20,
    cached_units: 12,
    fetched_units: 8,
    estimated_ready_at: null,
  } : { ...task, status: "ready", estimated_ready_at: null });
  const { container } = render(
    <AnalysisPreparationBanner preparation={gated} onNavigate={vi.fn()} />,
  );
  const banner = within(container);

  expect(banner.getByText("Collection complete · model gate not met")).toBeVisible();
  expect(banner.getByText("Only one security has the required exact shared dates.")).toBeVisible();
  expect(banner.queryByText(/Resumes automatically/)).not.toBeInTheDocument();
});

test("leaves the workspace clear once all preparation is ready", () => {
  const ready = preparation();
  ready.status = "ready";
  ready.tasks = ready.tasks.map((task) => ({
    ...task,
    status: "ready",
    detail: "Ready.",
    next_retry_at: null,
    estimated_ready_at: null,
  }));

  const { container } = render(
    <AnalysisPreparationBanner preparation={ready} onNavigate={vi.fn()} />,
  );

  expect(container).toBeEmptyDOMElement();
});
