import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  createReturnViewHandoff,
  fetchReturnViewHandoff,
  importBlackLittermanViews,
  optimizeWhatIfMix,
  replaceFrontierCandidates,
  runBlackLitterman,
  runFactorRebalance,
} from "../api";
import { dashboardFixture } from "../test/dashboardFixture";
import { RebalancePage } from "./RebalancePage";

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

vi.mock("../api", () => ({
  createReturnViewHandoff: vi.fn(),
  fetchReturnViewHandoff: vi.fn(),
  importBlackLittermanViews: vi.fn(),
  optimizeWhatIfMix: vi.fn(),
  replaceFrontierCandidates: vi.fn(),
  runBlackLitterman: vi.fn(),
  runFactorRebalance: vi.fn(),
}));
vi.mock("recharts", () => {
  interface MockPoint {
    label?: string;
    pointIndex?: number;
  }

  interface MockScatterProps {
    name?: string;
    data?: MockPoint[];
    onClick?: (point: { payload: MockPoint }) => void;
    onMouseEnter?: (point: { payload: MockPoint; cx: number; cy: number }) => void;
    onMouseLeave?: () => void;
  }

  const Container = ({ children }: { children?: React.ReactNode }) => <div>{children}</div>;
  const Empty = () => null;
  const Line = ({ name }: { name?: string }) => (
    name ? <div data-testid={`chart-line-${name}`}>{name}</div> : null
  );
  const Scatter = ({
    name,
    data = [],
    onClick,
    onMouseEnter,
    onMouseLeave,
  }: MockScatterProps) => {
    if (name !== "Feasible portfolios" && name !== "Selectable frontier portfolios") {
      return null;
    }
    return (
      <div data-series={name}>
        {data.map((point, index) => (
          <button
            aria-label={`Inspect ${point.label ?? `${name} ${index + 1}`}`}
            key={`${name}-${point.pointIndex ?? index}`}
            onClick={() => onClick?.({ payload: point })}
            onMouseEnter={() => onMouseEnter?.({
              payload: point,
              cx: 120 + index,
              cy: 140 + index,
            })}
            onMouseLeave={() => onMouseLeave?.()}
            type="button"
          />
        ))}
      </div>
    );
  };

  return {
    Bar: Empty,
    BarChart: Container,
    CartesianGrid: Empty,
    Cell: Empty,
    ComposedChart: Container,
    LabelList: Empty,
    Legend: Empty,
    Line,
    ReferenceLine: Empty,
    ResponsiveContainer: Container,
    Scatter,
    Tooltip: Empty,
    XAxis: Empty,
    YAxis: Empty,
  };
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function frontierFixture() {
  const data = dashboardFixture();
  data.portfolio.is_demo = false;
  data.risk = {
    ...data.risk,
    model: "historical_shrinkage_v1",
    coverage: 0.9,
    evidence: {
      ...data.risk.evidence,
      status: "historical_adjusted_returns",
      confidence: "medium",
      security_return_observations: 756,
      provider: "tiingo",
      estimator: "Ledoit-Wolf shrinkage",
      start_date: "2023-07-01",
      end_date: "2026-06-30",
      annualization_periods: 252,
      shrinkage: 0.12,
      exclusions: [{ symbol: "UNSUPPORTED", reason: "No historical return evidence." }],
      history_exceptions: [{
        symbol: "AAA",
        reason: "Included under the material near-history exception.",
        portfolio_weight: 0.6,
        price_observations: 730,
        standard_price_observations: 757,
        shared_price_observations: 725,
      }],
    },
  };
  data.efficient_frontier = {
    available: true,
    gate: "ready",
    detail: "Synthetic ex-post frontier; historical arithmetic returns are not forecasts.",
    return_methodology: "Same-window annualized arithmetic mean of Tiingo adjusted-close simple returns",
    risk_free_rate: 0.04,
    weight_cap: 0.55,
    start_date: "2023-07-01",
    end_date: "2026-06-30",
    observations: 756,
    model: "historical_shrinkage_v1",
    symbols: ["AAA", "BBB"],
    current_weights: [2 / 3, 1 / 3],
    modeled_value: 90_000,
    candidate_symbols: [],
    candidate_exclusions: [],
    points: [
      { id: "frontier-1", kind: "frontier", volatility: 0.12, annual_return: 0.09, sharpe_ratio: 0.42, turnover: 0.2167, weights: [0.45, 0.55] },
      { id: "frontier-2", kind: "frontier", volatility: 0.13, annual_return: 0.105, sharpe_ratio: 0.50, turnover: 0.1967, weights: [0.47, 0.53] },
      { id: "frontier-3", kind: "frontier", volatility: 0.15, annual_return: 0.13, sharpe_ratio: 0.60, turnover: 0.1767, weights: [0.49, 0.51] },
      { id: "frontier-4", kind: "frontier", volatility: 0.18, annual_return: 0.16, sharpe_ratio: 0.67, turnover: 0.1467, weights: [0.52, 0.48] },
      { id: "frontier-5", kind: "frontier", volatility: 0.22, annual_return: 0.19, sharpe_ratio: 0.68, turnover: 0.1167, weights: [0.55, 0.45] },
    ],
    feasible_portfolios: [{
      id: "feasible-1",
      kind: "feasible",
      volatility: 0.17,
      annual_return: 0.12,
      sharpe_ratio: 0.47,
      turnover: 0.0667,
      weights: [0.6, 0.4],
    }],
    portfolios: [
      {
        method: "current",
        label: "Current modeled portfolio",
        modeled_volatility: 0.19,
        annual_return: 0.145,
        sharpe_ratio: 0.55,
        turnover: 0,
        solver_success: true,
        solver_message: "Current modeled-universe allocation",
        target_weights: [
          { symbol: "AAA", current_weight: 2 / 3, target_weight: 2 / 3, change_weight: 0, change_value: 0 },
          { symbol: "BBB", current_weight: 1 / 3, target_weight: 1 / 3, change_weight: 0, change_value: 0 },
        ],
      },
      {
        method: "minimum_variance",
        label: "Minimum variance",
        modeled_volatility: 0.12,
        annual_return: 0.09,
        sharpe_ratio: 0.42,
        turnover: 0.2167,
        solver_success: true,
        solver_message: "Optimal",
        target_weights: [
          { symbol: "AAA", current_weight: 2 / 3, target_weight: 0.45, change_weight: -0.2167, change_value: -19_500 },
          { symbol: "BBB", current_weight: 1 / 3, target_weight: 0.55, change_weight: 0.2167, change_value: 19_500 },
        ],
      },
      {
        method: "maximum_sharpe",
        label: "Maximum Sharpe",
        modeled_volatility: 0.22,
        annual_return: 0.19,
        sharpe_ratio: 0.68,
        turnover: 0.1167,
        solver_success: true,
        solver_message: "Optimal",
        target_weights: [
          { symbol: "AAA", current_weight: 2 / 3, target_weight: 0.55, change_weight: -0.1167, change_value: -10_500 },
          { symbol: "BBB", current_weight: 1 / 3, target_weight: 0.45, change_weight: 0.1167, change_value: 10_500 },
        ],
      },
      {
        method: "risk_parity",
        label: "Risk parity",
        modeled_volatility: 0.145,
        annual_return: 0.125,
        sharpe_ratio: 0.59,
        turnover: 0.1667,
        solver_success: true,
        solver_message: "Optimal",
        target_weights: [
          { symbol: "AAA", current_weight: 2 / 3, target_weight: 0.5, change_weight: -0.1667, change_value: -15_000 },
          { symbol: "BBB", current_weight: 1 / 3, target_weight: 0.5, change_weight: 0.1667, change_value: 15_000 },
        ],
      },
    ],
  };
  return data;
}

function expandedAllocationFixture() {
  const data = frontierFixture();
  const current = data.efficient_frontier.portfolios.find(
    (portfolio) => portfolio.method === "current",
  )!;
  const denominator = 78;
  current.target_weights = Array.from({ length: 12 }, (_, index) => {
    const weight = (12 - index) / denominator;
    return {
      symbol: `POS${String(index + 1).padStart(2, "0")}`,
      current_weight: weight,
      target_weight: weight,
      change_weight: 0,
      change_value: 0,
    };
  });
  return data;
}

describe("RebalancePage efficient frontier", () => {
  it("compares current, minimum variance, maximum Sharpe, and risk parity with linked allocation changes", () => {
    render(<RebalancePage data={frontierFixture()} />);

    expect(screen.getByRole("heading", { name: "Where your portfolio sits" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /historical efficient frontier/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Current modeled portfolio/ })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("756 shared returns")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Current modeled weights" })).toBeInTheDocument();
    expect(screen.getByText(/AAA uses the material near-history exception/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Maximum Sharpe/ }));

    expect(screen.getByRole("button", { name: /Maximum Sharpe/ })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("heading", { name: "How Maximum Sharpe changes the mix" })).toBeInTheDocument();
    expect(screen.getAllByText(/10,500/)).toHaveLength(2);
    expect(screen.getByText("Full target, before costs")).toBeInTheDocument();
    expect(screen.getByText(/Historical security returns are not broker-verified account returns/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Risk parity/ }));
    expect(screen.getByRole("button", { name: /Risk parity/ })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("heading", { name: "How Risk parity changes the mix" })).toBeInTheDocument();
    expect(screen.getAllByText(/15,000/)).toHaveLength(2);
  });

  it("shows the complete portfolio map with explicit synthetic provenance for the demo", () => {
    const data = frontierFixture();
    data.portfolio.is_demo = true;
    data.risk.evidence.provider = "synthetic_demo";
    data.efficient_frontier.return_methodology = "Same-window annualized arithmetic mean of deterministic synthetic adjusted-close simple returns";

    render(<RebalancePage data={data} />);

    expect(screen.getByText("Illustrative portfolio map")).toBeInTheDocument();
    expect(screen.getByText("Illustrative demo")).toBeInTheDocument();
    expect(screen.getByText("756 synthetic returns")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /illustrative efficient frontier/i })).toBeInTheDocument();
    expect(screen.getAllByText("Illustrative return").length).toBeGreaterThan(0);
    expect(screen.getAllByText(/synthetic demo's modeled universe/).length).toBeGreaterThan(0);
    expect(screen.queryByText(/historically modeled universe/)).not.toBeInTheDocument();
    expect(screen.getByText(/Synthetic security paths are illustrative inputs/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Maximum Sharpe/ }));

    expect(screen.getByRole("region", { name: /Expected return assumptions/ })).toBeInTheDocument();
    expect(screen.getByText(/synthetic baseline is illustrative/i)).toBeInTheDocument();
  });

  it("distinguishes the observed-price historical demo from the synthetic fallback", () => {
    const data = frontierFixture();
    data.portfolio.is_demo = true;
    data.risk.evidence.provider = "tiingo";

    render(<RebalancePage data={data} />);

    expect(screen.getByText("Illustrative portfolio map")).toBeInTheDocument();
    expect(screen.getByText("756 shared returns")).toBeInTheDocument();
    expect(screen.getByText("Simulation window")).toBeInTheDocument();
    expect(screen.getAllByText(/historical simulation's modeled universe/).length).toBeGreaterThan(0);
    expect(screen.getByText(/Observed security prices support a hypothetical model portfolio/)).toBeInTheDocument();
    expect(screen.queryByText(/Synthetic security paths are illustrative inputs/)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Maximum Sharpe/ }));

    expect(screen.getByText(/historical baseline is a hypothetical simulation/i)).toBeInTheDocument();
  });

  it("lets the range control select any frontier target and update allocation changes", () => {
    render(<RebalancePage data={frontierFixture()} />);
    const scrubber = screen.getByRole("slider", { name: "Select a portfolio along the efficient frontier" });

    expect(scrubber).toHaveAttribute("max", "4");
    fireEvent.change(scrubber, { target: { value: "1" } });

    expect(scrubber).toHaveAttribute("aria-valuetext", expect.stringContaining("Efficient portfolio 2 of 5"));
    expect(screen.getByRole("heading", { name: "How Efficient portfolio 2 changes the mix" })).toBeInTheDocument();
    expect(screen.getAllByText(/17,700/)).toHaveLength(2);
    fireEvent.keyDown(scrubber, { key: "Home" });
    expect(scrubber).toHaveAttribute("aria-valuetext", expect.stringContaining("Efficient portfolio 1 of 5"));
    fireEvent.keyDown(scrubber, { key: "ArrowRight" });
    expect(scrubber).toHaveAttribute("aria-valuetext", expect.stringContaining("Efficient portfolio 2 of 5"));
  });

  it("keeps a point tooltip readable until the pointer leaves that point", () => {
    render(<RebalancePage data={frontierFixture()} />);
    const point = screen.getByRole("button", { name: "Inspect Feasible portfolio 1" });

    fireEvent.mouseEnter(point);

    const tooltip = screen.getByTestId("frontier-point-tooltip");
    expect(tooltip).toHaveTextContent("Feasible portfolio 1");
    expect(tooltip).toHaveTextContent("Historical return 12%");
    fireEvent.mouseMove(point);
    expect(screen.getByTestId("frontier-point-tooltip")).toBe(tooltip);

    fireEvent.mouseLeave(point);
    expect(screen.queryByTestId("frontier-point-tooltip")).not.toBeInTheDocument();
  });

  it("expands the allocation drill-down to every modeled position in sorted order", () => {
    render(<RebalancePage data={expandedAllocationFixture()} />);
    const allocation = screen.getByRole("region", {
      name: "Allocation details for Current modeled portfolio",
    });

    expect(within(allocation).getByText("POS01")).toBeInTheDocument();
    expect(within(allocation).getByText("POS10")).toBeInTheDocument();
    expect(within(allocation).queryByText("POS11")).not.toBeInTheDocument();
    expect(screen.getByText(/Showing 10 of 12 modeled positions/)).toBeInTheDocument();
    expect(screen.getByText(/1 excluded holding does not receive model targets/)).toBeInTheDocument();

    const toggle = screen.getByRole("button", { name: "Show all 12 modeled positions" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(toggle);

    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(toggle).toHaveAccessibleName("Show largest 10");
    expect(within(allocation).getByText("POS11")).toBeInTheDocument();
    expect(within(allocation).getByText("POS12")).toBeInTheDocument();
    expect(screen.getByText(/Showing all 12 modeled positions/)).toBeInTheDocument();
    expect(allocation).toHaveClass("is-expanded");
    expect(allocation).toHaveAttribute("tabindex", "0");
  });

  it("keeps explicit risk-only paths when historical return evidence is unavailable", () => {
    const data = dashboardFixture();
    data.optimizations = [{
      method: "gmv",
      label: "Minimum variance · 27% path",
      modeled_volatility: 0.14,
      turnover: 0.27,
      solver_success: true,
      solver_message: "Optimal",
      target_weights: [
        { symbol: "AAA", current_weight: 2 / 3, target_weight: 0.5, change_weight: -0.1667, change_value: -15_000 },
        { symbol: "BBB", current_weight: 1 / 3, target_weight: 0.5, change_weight: 0.1667, change_value: 15_000 },
      ],
    }];

    render(<RebalancePage data={data} />);

    expect(screen.getByText("Historical frontier unavailable")).toBeInTheDocument();
    expect(screen.getByText("Risk-only paths remain available.")).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "GMV" })).toBeChecked();
    expect(screen.queryByRole("heading", { name: "Where your portfolio sits" })).not.toBeInTheDocument();
  });
});

describe("RebalancePage smoothest ride preset", () => {
  it("is hidden for portfolios without an adjustable simulation window", () => {
    render(<RebalancePage data={frontierFixture()} />);
    expect(screen.queryByRole("button", { name: /Smoothest ride/ })).not.toBeInTheDocument();
  });

  it("searches on select, plots the mix off the frontier, and fills the allocation table", async () => {
    const data = frontierFixture();
    data.portfolio.is_demo = true;
    data.risk.evidence.provider = "tiingo";
    data.history_window = {
      adjustable: true,
      is_default: false,
      start_date: "2023-07-03",
      end_date: "2026-07-10",
      default_start_date: "2023-07-03",
      default_end_date: "2026-07-10",
      requested_start_date: null,
      requested_end_date: null,
      observations: 757,
      detail: "Window",
    };
    vi.mocked(optimizeWhatIfMix).mockResolvedValue({
      available: true,
      detail: "Searched 2 assets from 6 starting mixes (900 simulated paths). Not saved.",
      objective: "minimum_ulcer",
      weight_cap: 0.55,
      searched_symbols: ["AAA", "BBB"],
      left_out: [],
      starts: 6,
      evaluations: 900,
      converged: true,
      weights: [{ symbol: "AAA", weight: 0.3 }, { symbol: "BBB", weight: 0.7 }],
      found: { ulcer_index: 0.029, return_per_ulcer: 3.9, cagr: 0.106, max_drawdown: -0.094, annualized_volatility: 0.081 },
      stored: { ulcer_index: 0.078, return_per_ulcer: 1.76, cagr: 0.137, max_drawdown: -0.275, annualized_volatility: 0.158 },
      stability: { start_date: "2025-01-02", end_date: "2026-07-10", weights: [], ulcer_index: 0.031, largest_weight_shift: 0.03 },
      frontier: {
        symbols: ["BBB", "AAA"],
        weights: [0.7, 0.3],
        modeled_volatility: 0.125,
        annual_return: 0.08,
        sharpe_ratio: 0.32,
        turnover: 0.3667,
        frontier_annual_return_at_volatility: 0.0975,
        frontier_ulcer_index_at_volatility: 0.056,
      },
      mix: null,
    });

    render(<RebalancePage data={data} />);
    const chip = screen.getByRole("button", { name: /Smoothest ride/ });
    fireEvent.click(chip);
    expect(chip).toHaveAttribute("aria-pressed", "true");
    await waitFor(() => expect(optimizeWhatIfMix).toHaveBeenCalledWith(data.portfolio.id, { objective: "minimum_ulcer", weight_cap: 0.55 }, expect.any(AbortSignal)));
    await waitFor(() => expect(screen.getByRole("heading", { name: "How Smoothest ride changes the mix" })).toBeInTheDocument());
    expect(screen.getByText("Shallowest drawdowns found")).toBeInTheDocument();
    const search = screen.getByRole("group", { name: "Search objective" }).parentElement!;
    expect(within(search).getByText("Ulcer index")).toBeInTheDocument();
    expect(within(search).getByText("2.9%")).toBeInTheDocument();
    expect(within(search).getByText(/frontier at this volatility returns 9.8%/)).toBeInTheDocument();
    expect(within(search).getByText(/moves by up to 3%/)).toBeInTheDocument();
    const allocation = screen.getByRole("region", { name: "Allocation details for Smoothest ride" });
    expect(within(allocation).getByText("70%")).toBeInTheDocument();
    expect(within(allocation).getByText("30%")).toBeInTheDocument();
    expect(screen.getByText(/Lowest ulcer index found: 2.9%/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Best return per unit of ulcer" }));
    await waitFor(() => expect(optimizeWhatIfMix).toHaveBeenCalledTimes(2));
    expect(vi.mocked(optimizeWhatIfMix).mock.calls[1][1]).toEqual({ objective: "return_per_ulcer", weight_cap: 0.55 });

    // Switching back shows the remembered answer without a third search.
    await waitFor(() => expect(screen.getByRole("button", { name: "Lowest ulcer index" })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Lowest ulcer index" }));
    expect(optimizeWhatIfMix).toHaveBeenCalledTimes(2);
    expect(screen.getByRole("button", { name: /Smoothest ride/ })).toHaveAttribute("aria-busy", "false");
    expect(screen.getByRole("heading", { name: "How Smoothest ride changes the mix" })).toBeInTheDocument();
  });

  it("shows the search running over the summary, map, and allocation until a mix lands", async () => {
    const data = frontierFixture();
    data.portfolio.is_demo = true;
    data.history_window = { adjustable: true, is_default: true, start_date: "2023-07-03", end_date: "2026-07-10", default_start_date: "2023-07-03", default_end_date: "2026-07-10", requested_start_date: null, requested_end_date: null, observations: 757, detail: "Window" };
    const pending = deferred<Awaited<ReturnType<typeof optimizeWhatIfMix>>>();
    vi.mocked(optimizeWhatIfMix).mockReturnValue(pending.promise);
    render(<RebalancePage data={data} />);

    const chip = screen.getByRole("button", { name: /Smoothest ride/ });
    fireEvent.click(chip);
    expect(chip).toHaveAttribute("aria-busy", "true");
    expect(screen.getByText("Searching for the smoothest mix")).toBeInTheDocument();
    expect(screen.getByText(/Simulating [\d,]+ trading days across capped mixes/)).toBeInTheDocument();
    expect(screen.getAllByRole("progressbar", { name: "Searching for the smoothest mix" })).toHaveLength(2);
    expect(screen.getByRole("status", { name: "Smoothest-mix comparison loading" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: /Allocation details/ })).toHaveAttribute("aria-busy", "true");

    pending.resolve({
      available: true, detail: "Searched.", objective: "minimum_ulcer", weight_cap: 0.55, searched_symbols: ["AAA", "BBB"], left_out: [], starts: 6, evaluations: 900, converged: true,
      weights: [{ symbol: "AAA", weight: 0.3 }, { symbol: "BBB", weight: 0.7 }],
      found: { ulcer_index: 0.029, return_per_ulcer: 3.9, cagr: 0.106, max_drawdown: -0.094, annualized_volatility: 0.081 },
      stored: null, stability: null,
      frontier: { symbols: ["BBB", "AAA"], weights: [0.7, 0.3], modeled_volatility: 0.125, annual_return: 0.08, sharpe_ratio: 0.32, turnover: 0.3667, frontier_annual_return_at_volatility: 0.0975, frontier_ulcer_index_at_volatility: 0.056 },
      mix: null,
    });
    await waitFor(() => expect(screen.queryByText("Searching for the smoothest mix")).not.toBeInTheDocument());
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Allocation details for Smoothest ride" })).toHaveAttribute("aria-busy", "false");
  });

  it("explains a failed search in plain language", async () => {
    const data = frontierFixture();
    data.portfolio.is_demo = true;
    data.history_window = { adjustable: true, is_default: true, start_date: "2023-07-03", end_date: "2026-07-10", default_start_date: "2023-07-03", default_end_date: "2026-07-10", requested_start_date: null, requested_end_date: null, observations: 757, detail: "Window" };
    vi.mocked(optimizeWhatIfMix).mockRejectedValue(new Error("A 55% cap cannot reach 100% across 1 assets; raise the cap"));
    render(<RebalancePage data={data} />);
    fireEvent.click(screen.getByRole("button", { name: /Smoothest ride/ }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("raise the cap"));
    expect(screen.getByRole("button", { name: /Smoothest ride/ })).toHaveTextContent("needs attention");
  });
});

describe("RebalancePage factor guardrails", () => {
  beforeEach(() => vi.mocked(runFactorRebalance).mockReset());

  it("submits edited policy only on explicit run and preserves solver failure", async () => {
    const data = dashboardFixture();
    vi.mocked(runFactorRebalance).mockResolvedValue({
      available: false,
      solver_success: false,
      solver_message: "The policy is infeasible under the turnover budget.",
      policy: data.factor_analysis.default_policy,
      turnover: 0,
      estimated_sales: 0,
      estimated_gain: null,
      gain_estimate_coverage: 0,
      target_weights: [],
      exposures: [],
      constraint_checks: [],
      fixed_symbols: [],
      remaining_violations: [],
    });

    render(<RebalancePage data={data} />);
    fireEvent.click(screen.getByRole("radio", { name: "Factor guardrails" }));
    fireEvent.change(screen.getByLabelText("Maximum position weight percent"), {
      target: { value: "4" },
    });
    expect(runFactorRebalance).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Run factor scenario" }));

    await waitFor(() => expect(runFactorRebalance).toHaveBeenCalledTimes(1));
    expect(vi.mocked(runFactorRebalance).mock.calls[0][1].max_position_weight).toBe(0.04);
    expect(screen.getByText("No feasible target was returned.")).toBeInTheDocument();
    expect(screen.getByText(/infeasible under the turnover budget/i)).toBeInTheDocument();
    expect(screen.queryByText("Illustrative deltas")).not.toBeInTheDocument();
  });

  it("shows the solver running and keeps the previous scenario dimmed behind it", async () => {
    const data = dashboardFixture();
    const failed = {
      available: false, solver_success: false, solver_message: "The policy is infeasible under the turnover budget.",
      policy: data.factor_analysis.default_policy, turnover: 0, estimated_sales: 0, estimated_gain: null, gain_estimate_coverage: 0,
      target_weights: [], exposures: [], constraint_checks: [], fixed_symbols: [], remaining_violations: [],
    };
    vi.mocked(runFactorRebalance).mockResolvedValueOnce(failed);
    render(<RebalancePage data={data} />);
    fireEvent.click(screen.getByRole("radio", { name: "Factor guardrails" }));
    fireEvent.click(screen.getByRole("button", { name: "Run factor scenario" }));
    await waitFor(() => expect(screen.getByText("No feasible target was returned.")).toBeInTheDocument());

    const pending = deferred<typeof failed>();
    vi.mocked(runFactorRebalance).mockReturnValueOnce(pending.promise);
    fireEvent.click(screen.getByRole("button", { name: "Run factor scenario" }));
    expect(screen.getByRole("button", { name: "Solving…" })).toBeDisabled();
    expect(screen.getByRole("progressbar", { name: "Solving the factor scenario" })).toBeInTheDocument();
    expect(screen.getByText("Solving the constrained least-change portfolio")).toBeInTheDocument();
    expect(screen.getByText("No feasible target was returned.")).toBeInTheDocument();

    pending.resolve(failed);
    await waitFor(() => expect(screen.queryByRole("progressbar")).not.toBeInTheDocument());
    expect(screen.getByRole("button", { name: "Run factor scenario" })).toBeEnabled();
  });

  it("saves and reloads browser-local transition assumptions without retaining a solver result", () => {
    const data = dashboardFixture();
    const first = render(<RebalancePage data={data} />);
    fireEvent.click(screen.getByRole("radio", { name: "Factor guardrails" }));
    const positionCap = screen.getByLabelText("Maximum position weight percent");
    fireEvent.change(positionCap, { target: { value: "4" } });
    fireEvent.change(screen.getByLabelText("Draft name"), {
      target: { value: "Lower concentration" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save draft" }));
    expect(screen.getByText(/Solver results were not saved/)).toBeInTheDocument();

    fireEvent.change(positionCap, { target: { value: "6" } });
    fireEvent.click(screen.getByRole("button", { name: "Load" }));
    expect(screen.getByLabelText("Maximum position weight percent")).toHaveValue(4);
    expect(runFactorRebalance).not.toHaveBeenCalled();

    first.unmount();
    render(<RebalancePage data={data} />);
    fireEvent.click(screen.getByRole("radio", { name: "Factor guardrails" }));
    const savedOption = screen.getByRole("option", { name: "Lower concentration" });
    fireEvent.change(screen.getByRole("combobox", { name: "Saved transition drafts" }), {
      target: { value: savedOption.getAttribute("value") },
    });
    fireEvent.click(screen.getByRole("button", { name: "Load" }));
    expect(screen.getByLabelText("Maximum position weight percent")).toHaveValue(4);
  });

  it("shows auditable constraints and sleeve target percentages on success", async () => {
    const data = dashboardFixture();
    vi.mocked(runFactorRebalance).mockResolvedValue({
      available: true,
      solver_success: true,
      solver_message: "Optimal",
      policy: data.factor_analysis.default_policy,
      turnover: 0.25,
      estimated_sales: 25_000,
      estimated_gain: null,
      gain_estimate_coverage: 0.6,
      target_weights: [
        {
          symbol: "CORE",
          name: "Diversified completion sleeve",
          profile_kind: "completion_sleeve",
          current_weight: 0,
          target_weight: 0.25,
          change_weight: 0.25,
          change_value: 25_000,
          estimated_gain: 0,
        },
      ],
      exposures: [
        {
          key: "growth",
          label: "Growth",
          current_score: 0.82,
          target_score: 0.25,
          lower_bound: -0.3,
          upper_bound: 0.3,
          status: "inside_band",
        },
      ],
      constraint_checks: [
        {
          key: "direct_security",
          label: "Largest direct-security position",
          target_value: 0.05,
          limit: 0.05,
          relation: "at_most",
          passed: true,
        },
      ],
      fixed_symbols: [],
      remaining_violations: [],
    });

    render(<RebalancePage data={data} />);
    fireEvent.click(screen.getByRole("radio", { name: "Factor guardrails" }));
    fireEvent.click(screen.getByRole("button", { name: "Run factor scenario" }));

    expect(await screen.findByRole("heading", { name: "Every enforced concentration check" })).toBeInTheDocument();
    expect(screen.getByText("Largest direct-security position")).toBeInTheDocument();
    expect(screen.getByText(/0% → 25% · Diversified completion sleeve/)).toBeInTheDocument();
    expect(screen.getByText("Unavailable")).toBeInTheDocument();
  });

  it("locks factor scenarios only when no fully evidenced scoped configuration exists", () => {
    const data = dashboardFixture();
    data.factor_analysis.gate = "partial_coverage";
    data.factor_analysis.completion_sleeves = 0;
    data.factor_analysis.rebalance_ready = false;
    data.factor_analysis.scenario_configurable = false;
    data.factor_analysis.scenario_detail = "No eligible completion destination has compatible evidence.";
    data.factor_analysis.completion_candidates = [];
    data.factor_analysis.default_policy.enabled_factor_keys = ["value"];
    data.factor_analysis.default_policy.completion_destination_symbols = [];
    data.factor_analysis.exposures[0] = {
      ...data.factor_analysis.exposures[0],
      gate: "partial_coverage",
      score_scope: "covered_holdings_only",
      status: null,
      coverage: {
        ...data.factor_analysis.exposures[0].coverage,
        covered_weight: 0.8,
        direct_weight: 0.6,
        returns_based_weight: 0.2,
        unavailable_weight: 0.2,
        unavailable_holdings: 1,
      },
    };

    render(<RebalancePage data={data} />);
    fireEvent.click(screen.getByRole("radio", { name: "Factor guardrails" }));

    expect(screen.getByText("Scoped scenario unavailable")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "The current evidence cannot support a fully specified factor scenario." })).toBeInTheDocument();
    expect(screen.getByText(/Complete factor evidence exists for 1 of 2 factors/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Run factor scenario" })).not.toBeInTheDocument();
    expect(runFactorRebalance).not.toHaveBeenCalled();
  });

  it("lets the user approve a compatible current fund for a partial-model scenario", async () => {
    const data = dashboardFixture();
    data.factor_analysis.gate = "partial_coverage";
    data.factor_analysis.rebalance_ready = false;
    data.factor_analysis.scenario_configurable = true;
    data.factor_analysis.default_policy.enabled_factor_keys = ["value"];
    data.factor_analysis.default_policy.completion_destination_symbols = [];
    data.factor_analysis.default_policy.sector_constraint_enabled = false;
    data.factor_analysis.default_policy.theme_constraint_enabled = false;
    data.factor_analysis.sector_constraint_available = false;
    data.factor_analysis.theme_constraint_available = false;
    data.factor_analysis.exposures[0] = {
      ...data.factor_analysis.exposures[0],
      gate: "missing_evidence",
      available: false,
      score: null,
      score_scope: "unavailable",
      status: null,
      coverage: {
        ...data.factor_analysis.exposures[0].coverage,
        covered_weight: 0,
        direct_weight: 0,
        returns_based_weight: 0,
        unavailable_weight: 1,
      },
    };
    data.factor_analysis.completion_candidates = [
      {
        symbol: "BBB",
        name: "Broad fund",
        profile_kind: "holding",
        instrument_kind: "fund",
        current_weight: 0.4,
        approval_kind: "current_holding",
        available_factor_keys: ["value"],
      },
    ];
    vi.mocked(runFactorRebalance).mockResolvedValue({
      available: false,
      solver_success: false,
      solver_message: "Synthetic infeasible result",
      policy: data.factor_analysis.default_policy,
      turnover: 0,
      estimated_sales: 0,
      estimated_gain: null,
      gain_estimate_coverage: 0,
      target_weights: [],
      exposures: [],
      constraint_checks: [],
      fixed_symbols: [],
      remaining_violations: [],
    });

    render(<RebalancePage data={data} />);
    fireEvent.click(screen.getByRole("radio", { name: "Factor guardrails" }));

    expect(screen.getByRole("checkbox", { name: "Constrain Growth" })).toBeDisabled();
    expect(screen.getByRole("checkbox", { name: "Enforce direct sector cap" })).toBeDisabled();
    const runButton = screen.getByRole("button", { name: "Run factor scenario" });
    expect(runButton).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox", { name: "Approve BBB as a completion destination" }));
    expect(runButton).toBeEnabled();
    fireEvent.click(runButton);

    await waitFor(() => expect(runFactorRebalance).toHaveBeenCalledTimes(1));
    expect(vi.mocked(runFactorRebalance).mock.calls[0][1]).toMatchObject({
      enabled_factor_keys: ["value"],
      completion_destination_symbols: ["BBB"],
      sector_constraint_enabled: false,
      theme_constraint_enabled: false,
    });
  });
});

describe("RebalancePage Maximum Sharpe return views", () => {
  beforeEach(() => {
    vi.mocked(createReturnViewHandoff).mockReset();
    vi.mocked(fetchReturnViewHandoff).mockReset();
    vi.mocked(importBlackLittermanViews).mockReset();
    vi.mocked(runBlackLitterman).mockReset();
  });

  it("updates the efficient frontier from explicit asset views and clears back to history", async () => {
    const data = frontierFixture();
    const adjustedFrontier = {
      ...data.efficient_frontier,
      detail: "View-adjusted frontier from user-authored assumptions.",
      return_methodology: "Black-Litterman posterior expected returns",
      model: "black_litterman_v1",
      points: data.efficient_frontier.points.map((point, index) => ({
        ...point,
        id: `bl-${point.id}`,
        annual_return: [0.07, 0.082, 0.094, 0.105, 0.115][index] ?? point.annual_return,
      })),
      feasible_portfolios: data.efficient_frontier.feasible_portfolios.map((point) => ({
        ...point,
        id: `bl-${point.id}`,
        annual_return: 0.088,
      })),
      portfolios: data.efficient_frontier.portfolios.map((portfolio) => {
        if (portfolio.method === "current") {
          return { ...portfolio, annual_return: 0.09, sharpe_ratio: 0.34 };
        }
        if (portfolio.method === "minimum_variance") {
          return { ...portfolio, annual_return: 0.07, sharpe_ratio: 0.25 };
        }
        if (portfolio.method === "maximum_sharpe") {
          return {
            ...portfolio,
            annual_return: 0.115,
            modeled_volatility: 0.145,
            sharpe_ratio: 0.52,
          };
        }
        return { ...portfolio, annual_return: 0.092, sharpe_ratio: 0.36 };
      }),
    };
    vi.mocked(runBlackLitterman).mockResolvedValue({
      available: true,
      gate: "ready",
      detail: "User-authored views were blended through historical covariance.",
      methodology: "Black-Litterman absolute return views",
      risk_free_rate: 0.04,
      tau: 0.05,
      weight_cap: 0.55,
      start_date: "2023-07-01",
      end_date: "2026-06-30",
      observations: 756,
      model: "historical_shrinkage_v1",
      modeled_value: 90_000,
      view_count: 1,
      posterior_expected_return: 0.115,
      modeled_volatility: 0.145,
      sharpe_ratio: 0.52,
      turnover: 0.1167,
      solver_success: true,
      solver_message: "Optimization terminated successfully",
      frontier: adjustedFrontier,
      allocations: [
        {
          symbol: "AAA",
          current_weight: 2 / 3,
          prior_return: 0.04,
          view_return: 0.18,
          confidence: 0.8,
          posterior_return: 0.148,
          target_weight: 0.55,
          change_weight: -0.1167,
          change_value: -10_500,
        },
        {
          symbol: "BBB",
          current_weight: 1 / 3,
          prior_return: 0.04,
          view_return: null,
          confidence: null,
          posterior_return: 0.067,
          target_weight: 0.45,
          change_weight: 0.1167,
          change_value: 10_500,
        },
      ],
      exclusions: data.risk.evidence.exclusions,
      history_exceptions: data.risk.evidence.history_exceptions,
    });

    render(<RebalancePage data={data} />);
    expect(screen.queryByRole("radio", { name: "Return views" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Maximum Sharpe/i }));

    const returnInput = screen.getByLabelText("AAA annual expected return percent");
    const confidence = screen.getByLabelText("AAA view confidence");
    expect(confidence).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Build allocation" })).not.toBeInTheDocument();

    fireEvent.change(returnInput, { target: { value: "18" } });
    fireEvent.change(confidence, { target: { value: "0.8" } });

    await waitFor(() => expect(runBlackLitterman).toHaveBeenCalledTimes(1));
    expect(vi.mocked(runBlackLitterman).mock.calls[0][0]).toBe(data.portfolio.id);
    expect(vi.mocked(runBlackLitterman).mock.calls[0][1]).toEqual({
        views: [{ symbol: "AAA", expected_return: 0.18, confidence: 0.8 }],
    });
    expect(vi.mocked(runBlackLitterman).mock.calls[0][2]).toBeInstanceOf(AbortSignal);
    expect(screen.getAllByText("Posterior expected return").length).toBeGreaterThan(0);
    expect(screen.getByText("11.5%")).toBeInTheDocument();
    expect(screen.getByText("14.8% posterior")).toBeInTheDocument();
    expect(screen.getByText(/inputs stay local and are not saved/i)).toBeInTheDocument();
    const historicalToggle = screen.getByRole("checkbox", {
      name: "Show historical frontier",
    });
    expect(historicalToggle).not.toBeChecked();
    expect(screen.queryByTestId("chart-line-Historical frontier")).not.toBeInTheDocument();
    expect(screen.getByRole("img", { name: /View-adjusted efficient frontier with feasible/ }))
      .toBeInTheDocument();

    fireEvent.click(historicalToggle);
    expect(historicalToggle).toBeChecked();
    expect(screen.getByTestId("chart-line-Historical frontier")).toBeInTheDocument();
    expect(screen.getByRole("img", {
      name: /View-adjusted efficient frontier with a dashed historical reference/,
    })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect(returnInput).toHaveValue(null);
    expect(screen.getByText("Historical return")).toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: "Show historical frontier" }))
      .not.toBeInTheDocument();
    expect(screen.queryByText("11.5%")).not.toBeInTheDocument();
    expect(runBlackLitterman).toHaveBeenCalledTimes(1);
  });

  it("does not expose return views when the historical frontier is unavailable", () => {
    render(<RebalancePage data={dashboardFixture()} />);

    expect(screen.getByText(/Risk transitions require at least two supported/)).toBeInTheDocument();
    expect(screen.queryByRole("radio", { name: "Return views" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/annual expected return percent/i)).not.toBeInTheDocument();
  });

  it("imports a complete CSV draft and updates the frontier from its direct views", async () => {
    const data = frontierFixture();
    vi.mocked(importBlackLittermanViews).mockResolvedValue({
      row_count: 2,
      view_count: 1,
      views: [{ symbol: "AAA", expected_return: 0.175, confidence: 0.75 }],
      warnings: [],
    });
    vi.mocked(runBlackLitterman).mockResolvedValue({
      available: false,
      gate: "solver_failed",
      detail: "Synthetic import request reached analytics.",
      methodology: "Black-Litterman absolute return views",
      risk_free_rate: 0.04,
      tau: 0.05,
      weight_cap: 0.55,
      start_date: "2023-07-01",
      end_date: "2026-06-30",
      observations: 756,
      model: "historical_shrinkage_v1",
      modeled_value: 90_000,
      view_count: 1,
      posterior_expected_return: null,
      modeled_volatility: null,
      sharpe_ratio: null,
      turnover: 0,
      solver_success: false,
      solver_message: "Synthetic",
      frontier: null,
      allocations: [],
      exclusions: [],
      history_exceptions: [],
    });

    render(<RebalancePage data={data} />);
    fireEvent.click(screen.getByRole("button", { name: /Maximum Sharpe/i }));
    fireEvent.change(screen.getByLabelText("Choose return-view CSV"), {
      target: {
        files: [new File(["synthetic"], "return-views.csv", { type: "text/csv" })],
      },
    });

    await waitFor(() => expect(importBlackLittermanViews).toHaveBeenCalledTimes(1));
    expect(screen.getByLabelText("AAA annual expected return percent")).toHaveValue(17.5);
    expect(screen.getByLabelText("AAA view confidence")).toHaveValue("0.75");
    expect(screen.getByRole("option", { name: "Custom · 75%" })).toBeInTheDocument();
    await waitFor(() => expect(runBlackLitterman).toHaveBeenCalledTimes(1));
    expect(vi.mocked(runBlackLitterman).mock.calls[0][1]).toEqual({
      views: [{ symbol: "AAA", expected_return: 0.175, confidence: 0.75 }],
    });
  });

  it("opens an editable Codex handoff and requires Apply before using its draft", async () => {
    const data = frontierFixture();
    const open = vi.spyOn(window, "open").mockImplementation(() => null);
    vi.mocked(createReturnViewHandoff).mockResolvedValue({
      handoff_id: "handoff-1",
      status: "pending",
      codex_url: "codex://threads/new?path=%2Ftmp%2Fhandoff",
      expires_at: "2026-07-16T16:00:00Z",
      row_count: 2,
      view_count: 0,
    });
    vi.mocked(fetchReturnViewHandoff).mockResolvedValue({
      handoff_id: "handoff-1",
      status: "completed",
      expires_at: "2026-07-16T16:00:00Z",
      row_count: 2,
      view_count: 1,
      views: [{ symbol: "BBB", expected_return: 0.21, confidence: 0.85 }],
      warnings: [],
      detail: "Codex draft ready for investor review.",
    });
    vi.mocked(runBlackLitterman).mockResolvedValue({
      available: false,
      gate: "solver_failed",
      detail: "Synthetic Codex draft reached analytics.",
      methodology: "Black-Litterman absolute return views",
      risk_free_rate: 0.04,
      tau: 0.05,
      weight_cap: 0.55,
      start_date: "2023-07-01",
      end_date: "2026-06-30",
      observations: 756,
      model: "historical_shrinkage_v1",
      modeled_value: 90_000,
      view_count: 1,
      posterior_expected_return: null,
      modeled_volatility: null,
      sharpe_ratio: null,
      turnover: 0,
      solver_success: false,
      solver_message: "Synthetic",
      frontier: null,
      allocations: [],
      exclusions: [],
      history_exceptions: [],
    });

    render(<RebalancePage data={data} />);
    fireEvent.click(screen.getByRole("button", { name: /Maximum Sharpe/i }));
    fireEvent.click(screen.getByRole("button", { name: "Work in Codex" }));

    await waitFor(() => expect(createReturnViewHandoff).toHaveBeenCalledWith(
      data.portfolio.id,
      { views: [], browser_origin: window.location.origin },
    ));
    expect(open).toHaveBeenCalledWith(
      "codex://threads/new?path=%2Ftmp%2Fhandoff",
      "_blank",
      "noopener,noreferrer",
    );
    expect(screen.getByRole("link", { name: "Open Codex" })).toHaveAttribute(
      "href",
      "codex://threads/new?path=%2Ftmp%2Fhandoff",
    );
    expect(runBlackLitterman).not.toHaveBeenCalled();
    await waitFor(
      () => expect(screen.getByText(/Codex draft ready · 1 direct view/)).toBeInTheDocument(),
      { timeout: 3_000 },
    );
    expect(runBlackLitterman).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Apply draft" }));
    expect(screen.getByLabelText("BBB annual expected return percent")).toHaveValue(21);
    await waitFor(() => expect(runBlackLitterman).toHaveBeenCalledTimes(1));
    expect(vi.mocked(runBlackLitterman).mock.calls[0][1]).toEqual({
      views: [{ symbol: "BBB", expected_return: 0.21, confidence: 0.85 }],
    });
  });
});

describe("candidate assets", () => {
  it("adds candidate assets through the API and hands the refreshed dashboard back", async () => {
    const data = frontierFixture();
    const refreshed = frontierFixture();
    refreshed.efficient_frontier = {
      ...refreshed.efficient_frontier,
      symbols: ["AAA", "BBB", "GLD"],
      current_weights: [2 / 3, 1 / 3, 0],
      candidate_symbols: ["GLD"],
      candidate_exclusions: [{ symbol: "ZZZ", reason: "Missing 4 of 757 shared price dates." }],
      points: refreshed.efficient_frontier.points.map((point) => ({
        ...point,
        weights: [...point.weights.map((weight) => weight * 0.9), 0.1],
      })),
      feasible_portfolios: refreshed.efficient_frontier.feasible_portfolios.map((point) => ({
        ...point,
        weights: [...point.weights.map((weight) => weight * 0.9), 0.1],
      })),
      portfolios: refreshed.efficient_frontier.portfolios.map((portfolio) => ({
        ...portfolio,
        target_weights: [
          ...portfolio.target_weights,
          { symbol: "GLD", current_weight: 0, target_weight: portfolio.method === "current" ? 0 : 0.1, change_weight: portfolio.method === "current" ? 0 : 0.1, change_value: portfolio.method === "current" ? 0 : 9_000 },
        ],
      })),
    };
    vi.mocked(replaceFrontierCandidates).mockResolvedValue(refreshed);
    const onDashboardChange = vi.fn();

    const { rerender } = render(<RebalancePage data={data} onDashboardChange={onDashboardChange} />);
    expect(screen.getByText("No candidates yet")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Add symbols"), { target: { value: "gld, zzz" } });
    fireEvent.click(screen.getByRole("button", { name: "Add to frontier" }));

    await waitFor(() => expect(onDashboardChange).toHaveBeenCalledWith(refreshed));
    expect(replaceFrontierCandidates).toHaveBeenCalledWith(
      data.portfolio.id,
      { symbols: ["GLD", "ZZZ"] },
      expect.any(AbortSignal),
    );

    rerender(<RebalancePage data={refreshed} onDashboardChange={onDashboardChange} />);
    const list = screen.getByRole("list", { name: "Candidate assets" });
    expect(within(list).getByText("GLD")).toBeInTheDocument();
    expect(within(list).getByText(/Missing 4 of 757 shared price dates/)).toBeInTheDocument();
    expect(screen.getByText("1 candidate widens the frontier")).toBeInTheDocument();
    expect(screen.getByText("Candidate assets", { selector: "dt" }).nextSibling?.textContent).toBe("1");

    fireEvent.click(screen.getByRole("button", { name: "Remove candidate ZZZ" }));
    await waitFor(() => expect(replaceFrontierCandidates).toHaveBeenLastCalledWith(
      data.portfolio.id,
      { symbols: ["GLD"] },
      expect.any(AbortSignal),
    ));
  });

  it("marks the new symbol as pending and the frontier as rebuilding until the update lands", async () => {
    const data = frontierFixture();
    const pending = deferred<typeof data>();
    vi.mocked(replaceFrontierCandidates).mockReturnValue(pending.promise);
    render(<RebalancePage data={data} onDashboardChange={vi.fn()} />);

    fireEvent.change(screen.getByLabelText("Add symbols"), { target: { value: "gld" } });
    fireEvent.click(screen.getByRole("button", { name: "Add to frontier" }));

    expect(screen.getByRole("button", { name: "Updating…" })).toBeDisabled();
    expect(screen.getByText("Adding GLD…")).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "Adding GLD…" })).toBeInTheDocument();
    const list = screen.getByRole("list", { name: "Candidate assets" });
    expect(within(list).getByText("GLD")).toBeInTheDocument();
    expect(within(list).getByText("Fetching price history and refitting the frontier…")).toBeInTheDocument();
    expect(screen.getByText("Rebuilding the frontier with GLD")).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "Rebuilding the frontier" })).toBeInTheDocument();

    pending.resolve(data);
    await waitFor(() => expect(screen.queryByText("Rebuilding the frontier with GLD")).not.toBeInTheDocument());
    expect(screen.getByRole("button", { name: "Add to frontier" })).toBeInTheDocument();
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
  });

  it("rejects held symbols and malformed tickers before calling the API", () => {
    const data = frontierFixture();
    render(<RebalancePage data={data} />);

    fireEvent.change(screen.getByLabelText("Add symbols"), { target: { value: "AAA" } });
    fireEvent.click(screen.getByRole("button", { name: "Add to frontier" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Already held in this portfolio: AAA.");

    fireEvent.change(screen.getByLabelText("Add symbols"), { target: { value: "not a ticker!" } });
    fireEvent.click(screen.getByRole("button", { name: "Add to frontier" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Not a usable ticker symbol");
    expect(replaceFrontierCandidates).not.toHaveBeenCalled();
  });
});
