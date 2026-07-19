import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { UploadDialog } from "./UploadDialog";

afterEach(cleanup);

const balanceHistory = '{"balHistoryDetail":{"balances":[{"date":"07/09/2026","value":100},{"date":"07/10/2026","value":101}]}}';

function renderDialog(
  reviewCandidates: Array<{
    id: string;
    date: string;
    amount: string | null;
    direction: "deposit" | "withdrawal" | "unknown";
    rule: string | null;
  }> = [],
) {
  const onImport = vi.fn().mockResolvedValue(undefined);
  const onPreviewCashFlows = vi.fn().mockResolvedValue({
    input_kind: reviewCandidates.length ? "fidelity_activity" : "reviewed_candidates",
    total_candidates: reviewCandidates.length,
    accepted_external_flows: 0,
    resolved_non_external: 0,
    review_candidates: reviewCandidates,
  });
  const rendered = render(
    <UploadDialog
      open
      busy={false}
      error={null}
      onClose={vi.fn()}
      onPreviewCashFlows={onPreviewCashFlows}
      onImport={onImport}
    />,
  );
  return { ...rendered, onImport, onPreviewCashFlows };
}

test("manual file import is the only setup path and no assistant prompt is generated", () => {
  renderDialog();

  expect(screen.queryByRole("tablist", { name: "Account setup method" })).not.toBeInTheDocument();
  expect(screen.queryByText(/guided import|AI assistant|Codex/i)).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /copy setup instructions/i })).not.toBeInTheDocument();
  expect(screen.getByLabelText("Fidelity BalanceHistory response JSON")).toBeInTheDocument();
  expect(screen.getByLabelText("Choose Positions CSV")).toBeInTheDocument();
  expect(screen.getByLabelText("Choose Fidelity activity or reviewed cash flows CSV")).toBeInTheDocument();
  expect(screen.getByText(/does not sign in to Fidelity or retrieve account information/i)).toBeInTheDocument();
});

test("warns before import when market data is not connected without blocking setup", () => {
  render(
    <UploadDialog
      open
      busy={false}
      error={null}
      onClose={vi.fn()}
      onPreviewCashFlows={vi.fn()}
      onImport={vi.fn()}
      providerReadiness={{
        market_data_configured: false,
        factor_source_configured: false,
        detail: "Provider-backed analysis needs backend configuration.",
        unavailable_capabilities: [
          "Broad benchmark",
          "Passive comparison",
          "Historical risk",
          "Style exposures",
        ],
      }}
    />,
  );

  expect(screen.getByText("Market data is not connected")).toBeInTheDocument();
  expect(screen.getByText(/Your account can still be imported/)).toBeInTheDocument();
  expect(screen.queryByLabelText(/market-data key/i)).not.toBeInTheDocument();
});

test("manual setup imports a pasted BalanceHistory response already possessed by the user", async () => {
  const { onImport } = renderDialog();

  expect(screen.getByText("Paste BalanceHistory response")).toBeInTheDocument();
  expect(screen.getByText("Positions CSVs")).toBeInTheDocument();
  expect(screen.getByText("Activity & reviewed cash flow CSVs")).toBeInTheDocument();
  expect(screen.getByText(/Provide the three required pieces of account information yourself/)).toBeInTheDocument();
  const manualPath = screen.getByText("Paste BalanceHistory response").closest(".manual-setup-path");
  expect(manualPath?.textContent?.indexOf("Paste BalanceHistory response")).toBeLessThan(
    manualPath?.textContent?.indexOf("Positions CSVs") ?? -1,
  );
  expect(screen.getByRole("checkbox")).not.toBeChecked();
  expect(screen.getByRole("button", { name: "Import data" })).toBeDisabled();

  const positions = new File(["positions"], "positions.csv", { type: "text/csv" });
  const cashFlows = new File(["flows"], "cash-flows.csv", { type: "text/csv" });
  fireEvent.change(screen.getByLabelText("Account display name"), {
    target: { value: "Joint brokerage" },
  });
  fireEvent.change(screen.getByLabelText("Choose Positions CSV"), {
    target: { files: [positions] },
  });
  fireEvent.change(screen.getByLabelText("Fidelity BalanceHistory response JSON"), {
    target: { value: balanceHistory },
  });
  fireEvent.change(screen.getByLabelText("Choose Fidelity activity or reviewed cash flows CSV"), {
    target: { files: [cashFlows] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Review selected activity" }));
  await waitFor(() => expect(screen.getByText("Reviewed activity checked")).toBeInTheDocument());
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(screen.getByRole("button", { name: "Import data" }));

  expect(onImport).toHaveBeenCalledWith(
    "Joint brokerage",
    [positions],
    balanceHistory,
    [cashFlows],
    {},
  );
});

test("manual setup explains the hidden blocker when evidence is complete but the display name is blank", async () => {
  renderDialog();

  const positions = new File(["positions"], "positions.csv", { type: "text/csv" });
  const cashFlows = new File(["flows"], "cash-flows.csv", { type: "text/csv" });
  fireEvent.change(screen.getByLabelText("Choose Positions CSV"), {
    target: { files: [positions] },
  });
  fireEvent.change(screen.getByLabelText("Fidelity BalanceHistory response JSON"), {
    target: { value: balanceHistory },
  });
  fireEvent.change(screen.getByLabelText("Choose Fidelity activity or reviewed cash flows CSV"), {
    target: { files: [cashFlows] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Review selected activity" }));
  await waitFor(() => expect(screen.getByText("Reviewed activity checked")).toBeInTheDocument());
  fireEvent.click(screen.getByRole("checkbox"));

  const importButton = screen.getByRole("button", { name: "Import data" });
  expect(importButton).toBeDisabled();
  expect(screen.getByRole("status")).toHaveTextContent("Still needed: an account display name.");
  expect(importButton).toHaveAccessibleDescription("Still needed: an account display name.");

  fireEvent.change(screen.getByLabelText("Account display name"), {
    target: { value: "Joint brokerage" },
  });
  expect(importButton).toBeEnabled();
  expect(screen.getByRole("status")).toHaveTextContent("Everything is ready to check and import.");
});

test("each manual evidence item explains the user-supplied data boundary", () => {
  renderDialog();

  const balanceHistoryHelp = screen.getByRole("button", { name: "BalanceHistory JSON requirements" });
  const positionsHelp = screen.getByRole("button", { name: "Where to get the Positions CSV" });
  const cashFlowHelp = screen.getByRole("button", { name: "Where to get the Fidelity activity CSV" });

  expect(balanceHistoryHelp).toHaveAccessibleDescription(/already in your possession.*validates it locally.*cannot obtain account information/i);
  expect(positionsHelp).toHaveAccessibleDescription(/Portfolio.*Positions.*overflow menu.*Download/i);
  expect(cashFlowHelp).toHaveAccessibleDescription(/already downloaded Activity & Orders.*same account and dates.*checks the files locally/i);
  expect(screen.getAllByRole("tooltip")).toHaveLength(3);

  const balanceHistoryTooltip = document.getElementById(balanceHistoryHelp.getAttribute("aria-describedby")!);
  fireEvent.focus(balanceHistoryHelp);
  expect(balanceHistoryTooltip).toHaveClass("is-visible", "evidence-help__tooltip--right");
  fireEvent.blur(balanceHistoryHelp);
  expect(balanceHistoryTooltip).not.toHaveClass("is-visible");
});

test("positions and cash-flow CSV collections support adding and removing files", () => {
  renderDialog();

  const positionsDrop = screen.getByLabelText("Choose Positions CSV").closest(".file-drop")!;
  const cashFlowsDrop = screen.getByLabelText("Choose Fidelity activity or reviewed cash flows CSV").closest(".file-drop")!;
  const invalidFile = new File(["not csv"], "positions.txt", { type: "text/plain" });
  const positionsFile = new File(["positions"], "desktop-positions.csv", { type: "text/csv" });
  const positionsFileTwo = new File(["positions two"], "desktop-positions-2.csv", { type: "text/csv" });
  const cashFlowsFile = new File(["flows"], "desktop-cash-flows.csv", { type: "text/csv" });
  const cashFlowsFileTwo = new File(["flows two"], "desktop-cash-flows-2.csv", { type: "text/csv" });

  fireEvent.dragEnter(positionsDrop, {
    dataTransfer: { dropEffect: "none", files: [positionsFile], types: ["Files"] },
  });
  expect(positionsDrop).toHaveClass("is-dragging");
  expect(screen.getByText("Drop CSVs to add them")).toBeInTheDocument();

  fireEvent.drop(positionsDrop, {
    dataTransfer: { dropEffect: "copy", files: [invalidFile], types: ["Files"] },
  });
  expect(screen.getByRole("alert")).toHaveTextContent("Every selected file for Positions must be a CSV");
  expect(positionsDrop).not.toHaveClass("is-dragging");

  fireEvent.drop(positionsDrop, {
    dataTransfer: { dropEffect: "copy", files: [positionsFile, positionsFileTwo], types: ["Files"] },
  });
  fireEvent.drop(cashFlowsDrop, {
    dataTransfer: { dropEffect: "copy", files: [cashFlowsFile, cashFlowsFileTwo], types: ["Files"] },
  });

  expect(screen.getByText("desktop-positions.csv")).toBeInTheDocument();
  expect(screen.getByText("desktop-positions-2.csv")).toBeInTheDocument();
  expect(screen.getByText("desktop-cash-flows.csv")).toBeInTheDocument();
  expect(screen.getByText("desktop-cash-flows-2.csv")).toBeInTheDocument();
  expect(screen.getAllByText(/2 files selected/)).toHaveLength(2);
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(screen.getByRole("list", { name: "Selected Positions CSVs" })).toHaveClass("file-selection-list");
  expect(positionsDrop).toContainElement(screen.getByRole("list", { name: "Selected Positions CSVs" }));
  expect(cashFlowsDrop).toContainElement(screen.getByRole("list", { name: "Selected Fidelity activity or reviewed cash flow CSVs" }));

  fireEvent.click(screen.getByRole("button", { name: "Remove desktop-positions.csv from Positions CSVs" }));
  fireEvent.click(screen.getByRole("button", { name: "Remove desktop-cash-flows-2.csv from Fidelity activity or reviewed cash flow CSVs" }));

  expect(screen.queryByText("desktop-positions.csv")).not.toBeInTheDocument();
  expect(screen.queryByText("desktop-cash-flows-2.csv")).not.toBeInTheDocument();
  expect(screen.getAllByText(/1 file selected/)).toHaveLength(2);
});

test("flagged Fidelity activity requires an explicit local review choice", async () => {
  const { onImport, onPreviewCashFlows } = renderDialog([
    {
      id: "cash-flow-1",
      date: "2026-07-10",
      amount: "-10.00",
      direction: "unknown",
      rule: "transfer_requires_boundary_review",
    },
  ]);
  const positions = new File(["positions"], "positions.csv", { type: "text/csv" });
  const cashFlows = new File(["activity"], "activity.csv", { type: "text/csv" });

  fireEvent.change(screen.getByLabelText("Account display name"), {
    target: { value: "Joint brokerage" },
  });
  fireEvent.change(screen.getByLabelText("Choose Positions CSV"), {
    target: { files: [positions] },
  });
  fireEvent.change(screen.getByLabelText("Fidelity BalanceHistory response JSON"), {
    target: { value: balanceHistory },
  });
  fireEvent.change(screen.getByLabelText("Choose Fidelity activity or reviewed cash flows CSV"), {
    target: { files: [cashFlows] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Review selected activity" }));

  await waitFor(() => expect(onPreviewCashFlows).toHaveBeenCalledWith([cashFlows], false));
  expect(screen.getByRole("checkbox")).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Review cash-flow item cash-flow-1"), {
    target: { value: "withdrawal" },
  });
  expect(screen.getByRole("checkbox")).toBeEnabled();
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(screen.getByRole("button", { name: "Import data" }));

  expect(onImport).toHaveBeenCalledWith(
    "Joint brokerage",
    [positions],
    balanceHistory,
    [cashFlows],
    { "cash-flow-1": "withdrawal" },
  );
});

test("an existing portfolio defaults to preflighted update and reuses exact decisions", async () => {
  const selectedPortfolio = {
    id: "portfolio-1",
    name: "Long-term account",
    source_label: "Fidelity",
    snapshot_date: "2026-07-10",
    created_at: "2026-07-10T12:00:00Z",
    is_demo: false,
    revision_number: 1,
    updated_at: "2026-07-10T12:00:00Z",
  };
  const onPreviewCashFlows = vi.fn().mockResolvedValue({
    input_kind: "fidelity_activity",
    total_candidates: 1,
    accepted_external_flows: 1,
    resolved_non_external: 0,
    review_candidates: [{
      id: "cash-flow-1",
      date: "2026-07-10",
      amount: "-10.00",
      direction: "unknown",
      rule: "transfer_requires_boundary_review",
      reused_resolution: "withdrawal",
    }],
  });
  const updatePreview = {
    portfolio_id: selectedPortfolio.id,
    portfolio_name: selectedPortfolio.name,
    current_revision_number: 1,
    next_revision_number: 2,
    preview_fingerprint: "a".repeat(64),
    current_date_range: { start_date: "2026-07-09", end_date: "2026-07-10" },
    proposed_date_range: { start_date: "2026-07-09", end_date: "2026-07-11" },
    overlapping_valuation_dates: 2,
    added_valuation_dates: 1,
    holdings_added: ["BBB"],
    holdings_removed: [],
    holdings_changed: ["AAA"],
    reused_cash_flow_decisions: 1,
    new_cash_flow_decisions: 0,
    factor_analysis_invalidated: true,
    passive_replica_invalidated: false,
  };
  const onPreviewUpdate = vi.fn().mockResolvedValue(updatePreview);
  const onUpdate = vi.fn().mockResolvedValue(undefined);
  render(
    <UploadDialog
      open
      busy={false}
      error={null}
      onClose={vi.fn()}
      selectedPortfolio={selectedPortfolio}
      onPreviewCashFlows={onPreviewCashFlows}
      onImport={vi.fn()}
      onPreviewUpdate={onPreviewUpdate}
      onUpdate={onUpdate}
    />,
  );

  expect(screen.getByRole("button", { name: /Update this portfolio/ })).toHaveClass("active");
  expect(screen.queryByRole("tablist", { name: "Account setup method" })).not.toBeInTheDocument();
  expect(screen.getByLabelText("Account display name")).toHaveValue("Long-term account");
  const positions = new File(["positions"], "positions.csv", { type: "text/csv" });
  const cashFlows = new File(["activity"], "activity.csv", { type: "text/csv" });
  fireEvent.change(screen.getByLabelText("Choose Positions CSV"), {
    target: { files: [positions] },
  });
  fireEvent.change(screen.getByLabelText("Fidelity BalanceHistory response JSON"), {
    target: { value: balanceHistory },
  });
  fireEvent.change(screen.getByLabelText("Choose Fidelity activity or reviewed cash flows CSV"), {
    target: { files: [cashFlows] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Review selected activity" }));
  await waitFor(() => expect(onPreviewCashFlows).toHaveBeenCalledWith([cashFlows], true));
  expect(screen.getByLabelText("Review cash-flow item cash-flow-1")).toHaveValue("withdrawal");
  expect(screen.getByText(/Prior decision reused/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(screen.getByRole("button", { name: "Review proposed update" }));

  await waitFor(() => expect(onPreviewUpdate).toHaveBeenCalledOnce());
  expect(screen.getByLabelText("Proposed portfolio changes")).toHaveTextContent("1 → 2");
  fireEvent.click(screen.getByRole("button", { name: "Apply update" }));
  expect(onUpdate).toHaveBeenCalledWith(
    "Long-term account",
    [positions],
    balanceHistory,
    [cashFlows],
    { "cash-flow-1": "withdrawal" },
    updatePreview,
  );
});
