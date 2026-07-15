import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  fetchDashboard,
  fetchFactorCompilation,
  importFactorModel,
  startFactorCompilation,
} from "../api";
import { dashboardFixture } from "../test/dashboardFixture";
import type { FactorCompilation } from "../types";
import { FactorPage } from "./FactorPage";

vi.mock("../api", () => ({
  fetchDashboard: vi.fn(),
  fetchFactorCompilation: vi.fn(),
  importFactorModel: vi.fn(),
  startFactorCompilation: vi.fn(),
}));

function blockedCompilation(overrides: Partial<FactorCompilation> = {}): FactorCompilation {
  return {
    id: "compilation-1",
    portfolio_id: "portfolio-1",
    status: "blocked",
    stage: "provider_preflight",
    provider: "unconfigured",
    model_id: "style_factor_proxy_v1",
    formula_version: "pending_provider_formula",
    snapshot_fingerprint: "snapshot-fingerprint",
    requested_at: "2026-07-14T18:30:00Z",
    started_at: "2026-07-14T18:30:00Z",
    completed_at: "2026-07-14T18:30:01Z",
    progress: {
      total_holdings: 77,
      completed_holdings: 0,
      covered_holdings: 0,
      coverage: 0,
    },
    issues: [{
      code: "factor_provider_not_configured",
      message: "Configure a governed factor evidence provider before generating analysis.",
      stage: "provider_preflight",
      retryable: false,
      symbol: null,
    }],
    analysis_ready: false,
    rebalance_ready: false,
    previous_model_preserved: false,
    current_model: false,
    ...overrides,
  };
}

beforeEach(() => {
  vi.mocked(fetchDashboard).mockReset();
  vi.mocked(fetchFactorCompilation).mockReset();
  vi.mocked(importFactorModel).mockReset();
  vi.mocked(startFactorCompilation).mockReset();
});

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
    expect(screen.getByRole("button", { name: "Refresh factor analysis" })).toBeInTheDocument();
    expect(screen.getByText(/Advanced · Attach external factor evidence/)).toBeInTheDocument();
  });

  it("makes automated generation primary and keeps current model gaps in advanced evidence", () => {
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

    expect(screen.getByRole("heading", { name: "Generate factor analysis" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate factor analysis" })).toBeInTheDocument();
    expect(screen.getByText(/Advanced · Attach external factor evidence/).closest("details")).not.toHaveAttribute("open");
    expect(screen.queryByText("Current factor posture")).not.toBeInTheDocument();

    fireEvent.click(screen.getByText(/Advanced · Attach external factor evidence/));
    expect(screen.getByRole("heading", { name: /Attach versioned security exposures/i })).toBeInTheDocument();
    expect(screen.getByText(/BBB · 40% · No matching profile/)).toBeInTheDocument();
  });

  it("shows a preflight blocker without marking unvisited stages complete", () => {
    const data = dashboardFixture();
    data.factor_analysis = { ...data.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    data.factor_compilation = blockedCompilation();

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByRole("heading", { name: "Action required" })).toBeInTheDocument();
    expect(screen.getByText("Source check").closest("li")).toHaveClass("factor-stage--issue");
    expect(screen.getByText("Evidence compilation").closest("li")).toHaveClass("factor-stage--pending");
    expect(screen.getByText("Configure a governed factor evidence provider before generating analysis.")).toBeInTheDocument();
    expect(screen.getByText("Formula not acquired").closest("p")).toHaveTextContent(
      "Formula not acquired · Run stopped before validated provider output.",
    );
    expect(screen.queryByText("pending_provider_formula")).not.toBeInTheDocument();
  });

  it("does not invent completed stages when a recovered failed job has no failure-stage detail", () => {
    const data = dashboardFixture();
    data.factor_compilation = blockedCompilation({
      status: "failed",
      stage: "complete",
      issues: [{
        code: "service_restarted",
        message: "The API restarted before factor compilation completed.",
        stage: "complete",
        retryable: true,
        symbol: null,
      }],
    });

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByText("Queued").closest("li")).toHaveClass("factor-stage--pending");
    expect(screen.getByText("Complete").closest("li")).toHaveClass("factor-stage--issue");
  });

  it("keeps valid analysis visible and says when a failed refresh preserved it", () => {
    const data = dashboardFixture();
    data.factor_compilation = blockedCompilation({
      analysis_ready: true,
      rebalance_ready: true,
      previous_model_preserved: true,
    });

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByText("Previous analysis preserved.")).toBeInTheDocument();
    expect(screen.getByText("Current factor posture")).toBeInTheDocument();
    expect(screen.getAllByText("Ready")).toHaveLength(2);
  });

  it("explains why a ready exposure analysis may not yet support rebalancing", () => {
    const data = dashboardFixture();
    data.factor_compilation = blockedCompilation({
      status: "ready",
      stage: "complete",
      formula_version: "factor_formula_v1",
      issues: [],
      analysis_ready: true,
      rebalance_ready: false,
      current_model: true,
    });

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByText("Exposure analysis is ready.")).toBeInTheDocument();
    expect(screen.getByText(/Factor guardrail rebalancing needs at least one governed completion-sleeve profile/)).toBeInTheDocument();
  });

  it("labels a ready compilation as superseded when it is no longer the current model", () => {
    const data = dashboardFixture();
    data.factor_compilation = blockedCompilation({
      status: "ready",
      stage: "complete",
      formula_version: "factor_formula_v1",
      issues: [],
      analysis_ready: true,
      rebalance_ready: true,
      current_model: false,
    });

    render(<FactorPage data={data} onData={vi.fn()} />);

    expect(screen.getByText("Previous run")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Ready run · superseded" })).toBeInTheDocument();
    expect(screen.getByText("Superseded")).toBeInTheDocument();
    expect(screen.getByText("This ready run is no longer the current model.")).toBeInTheDocument();
    expect(screen.queryByText("Latest run")).not.toBeInTheDocument();
  });

  it("locks every manual attachment control while automation is active", () => {
    const data = dashboardFixture();
    data.factor_compilation = blockedCompilation({
      status: "queued",
      stage: "queued",
      started_at: null,
      completed_at: null,
      issues: [],
    });

    render(<FactorPage data={data} onData={vi.fn()} />);
    fireEvent.click(screen.getByText(/Advanced · Attach external factor evidence/));

    expect(screen.getByText(/Manual evidence attachment unlocks when this run finishes/)).toBeInTheDocument();
    expect(screen.getByText("Formula pending provider output")).toBeInTheDocument();
    expect(screen.getByLabelText(/Choose factor profile CSV/i)).toBeDisabled();
    expect(screen.getByDisplayValue("Synthetic factor fixture")).toBeDisabled();
    expect(screen.getByDisplayValue("2026-07-10")).toBeDisabled();
    expect(screen.getByRole("button", { name: "Automated compilation in progress" })).toBeDisabled();
  });

  it("disables automated generation while external evidence is being attached", async () => {
    const data = dashboardFixture();
    data.factor_analysis = { ...data.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    vi.mocked(importFactorModel).mockImplementation(() => new Promise(() => undefined));

    render(<FactorPage data={data} onData={vi.fn()} />);
    fireEvent.click(screen.getByText(/Advanced · Attach external factor evidence/));
    fireEvent.change(screen.getByLabelText(/Choose factor profile CSV/i), {
      target: { files: [new File(["synthetic"], "factor.csv", { type: "text/csv" })] },
    });
    fireEvent.click(screen.getByRole("button", { name: "Attach factor evidence" }));

    await waitFor(() => expect(importFactorModel).toHaveBeenCalledTimes(1));
    expect(screen.getByRole("button", { name: "Attaching external evidence…" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Validating profile…" })).toBeDisabled();
  });

  it("syncs an immediate blocker to the parent dashboard so it survives a remount", async () => {
    const data = dashboardFixture();
    data.factor_analysis = { ...data.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    const blocked = blockedCompilation();
    const refreshed = { ...data, factor_compilation: blocked };
    const onData = vi.fn();
    vi.mocked(startFactorCompilation).mockResolvedValue(blocked);
    vi.mocked(fetchDashboard).mockResolvedValue(refreshed);

    const firstRender = render(<FactorPage data={data} onData={onData} />);
    fireEvent.click(screen.getByRole("button", { name: "Generate factor analysis" }));

    await waitFor(() => expect(startFactorCompilation).toHaveBeenCalledWith("portfolio-1", expect.any(AbortSignal)));
    expect(await screen.findByRole("heading", { name: "Action required" })).toBeInTheDocument();
    expect(fetchFactorCompilation).not.toHaveBeenCalled();
    await waitFor(() => expect(fetchDashboard).toHaveBeenCalledWith("portfolio-1", expect.any(AbortSignal)));
    expect(onData).toHaveBeenCalledWith(refreshed);

    firstRender.unmount();
    render(<FactorPage data={refreshed} onData={vi.fn()} />);
    expect(screen.getByRole("heading", { name: "Action required" })).toBeInTheDocument();
  });

  it("syncs a blocker returned while polling before unlocking replacement controls", async () => {
    const data = dashboardFixture();
    data.factor_analysis = { ...data.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    const queued = blockedCompilation({
      status: "queued",
      stage: "queued",
      started_at: null,
      completed_at: null,
      issues: [],
    });
    const blocked = blockedCompilation();
    const refreshed = { ...data, factor_compilation: blocked };
    const onData = vi.fn();
    vi.mocked(startFactorCompilation).mockResolvedValue(queued);
    vi.mocked(fetchFactorCompilation).mockResolvedValue(blocked);
    vi.mocked(fetchDashboard).mockResolvedValue(refreshed);

    render(<FactorPage data={data} onData={onData} />);
    fireEvent.click(screen.getByRole("button", { name: "Generate factor analysis" }));

    await waitFor(() => expect(fetchFactorCompilation).toHaveBeenCalledWith("compilation-1", expect.any(AbortSignal)), { timeout: 2_000 });
    await waitFor(() => expect(onData).toHaveBeenCalledWith(refreshed));
    expect(screen.getByRole("heading", { name: "Action required" })).toBeInTheDocument();
  });

  it("polls an active run and refreshes the dashboard when it becomes ready", async () => {
    const data = dashboardFixture();
    data.factor_analysis = { ...data.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    const queued = blockedCompilation({
      status: "queued",
      stage: "queued",
      started_at: null,
      completed_at: null,
      issues: [],
    });
    const ready = blockedCompilation({
      status: "ready",
      stage: "complete",
      formula_version: "factor_formula_v1",
      completed_at: "2026-07-14T18:31:00Z",
      progress: { total_holdings: 77, completed_holdings: 77, covered_holdings: 77, coverage: 1 },
      issues: [],
      analysis_ready: true,
      rebalance_ready: true,
      current_model: true,
    });
    const refreshed = dashboardFixture();
    refreshed.factor_compilation = ready;
    const onData = vi.fn();
    vi.mocked(startFactorCompilation).mockResolvedValue(queued);
    vi.mocked(fetchFactorCompilation).mockResolvedValue(ready);
    vi.mocked(fetchDashboard).mockResolvedValue(refreshed);

    render(<FactorPage data={data} onData={onData} />);
    fireEvent.click(screen.getByRole("button", { name: "Generate factor analysis" }));

    expect(await screen.findByRole("button", { name: "Compiling factor evidence…" })).toBeDisabled();
    await waitFor(() => expect(fetchFactorCompilation).toHaveBeenCalledWith("compilation-1", expect.any(AbortSignal)), { timeout: 2_000 });
    await waitFor(() => expect(fetchDashboard).toHaveBeenCalledWith("portfolio-1", expect.any(AbortSignal)));
    expect(onData).toHaveBeenCalledWith(refreshed);
  });

  it("cancels an in-flight generation request when the portfolio changes", async () => {
    const first = dashboardFixture();
    first.factor_analysis = { ...first.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    let requestSignal: AbortSignal | undefined;
    vi.mocked(startFactorCompilation).mockImplementation((_portfolioId, signal) => {
      requestSignal = signal;
      return new Promise<FactorCompilation>(() => undefined);
    });
    const { rerender } = render(<FactorPage data={first} onData={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Generate factor analysis" }));
    await waitFor(() => expect(requestSignal).toBeDefined());

    const second = dashboardFixture();
    second.portfolio = { ...second.portfolio, id: "portfolio-2" };
    rerender(<FactorPage data={second} onData={vi.fn()} />);

    expect(requestSignal?.aborted).toBe(true);
  });

  it("clears a selected private file when the portfolio changes", () => {
    const first = dashboardFixture();
    first.factor_analysis = { ...first.factor_analysis, available: false, gate: "missing_evidence", exposures: [] };
    const { rerender } = render(<FactorPage data={first} onData={vi.fn()} />);
    fireEvent.click(screen.getByText(/Advanced · Attach external factor evidence/));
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
    fireEvent.click(screen.getByText(/Advanced · Attach external factor evidence/));

    expect(screen.getByText("Choose factor profile CSV")).toBeInTheDocument();
    expect(screen.getByDisplayValue("2026-07-11")).toBeInTheDocument();
  });
});
