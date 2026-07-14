import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { UploadDialog } from "./UploadDialog";

afterEach(cleanup);

function renderDialog() {
  const onImport = vi.fn().mockResolvedValue(undefined);
  const rendered = render(
    <UploadDialog
      open
      busy={false}
      error={null}
      onClose={vi.fn()}
      onImport={onImport}
    />,
  );
  return { ...rendered, onImport };
}

test("manual import is the recommended default and Codex still provides its setup prompt", async () => {
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, "clipboard", {
    configurable: true,
    value: { writeText },
  });
  renderDialog();

  expect(screen.getByRole("tab", { name: "Import files manually" })).toHaveAttribute("aria-selected", "true");
  expect(screen.getByText(/Recommended setup: provide the three-part evidence bundle/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("tab", { name: "Use Codex" }));
  expect(screen.getByText("Guided Fidelity collection")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Account display name"), {
    target: { value: "Joint brokerage" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Copy Codex setup prompt" }));

  await waitFor(() => expect(writeText).toHaveBeenCalledOnce());
  const prompt = String(writeText.mock.calls[0][0]);
  expect(prompt).toContain("$fidelity-positions-export");
  expect(prompt).toContain("$fidelity-balance-history");
  expect(prompt).toContain("$fidelity-cash-flow-history");
  expect(prompt).toContain("Joint brokerage");
  expect(screen.getByText(/Paste the prompt into a Codex task/)).toBeInTheDocument();
});

test("manual setup starts with a pasted BalanceHistory response", () => {
  const { onImport } = renderDialog();

  const balanceHistory = '{"balHistoryDetail":{"balances":[{"date":"07/09/2026","value":100},{"date":"07/10/2026","value":101}]}}';
  expect(screen.getByText("Paste BalanceHistory response")).toBeInTheDocument();
  expect(screen.getByText("Positions CSVs")).toBeInTheDocument();
  expect(screen.getByText("Reviewed cash flow CSVs")).toBeInTheDocument();
  expect(screen.getByText(/Recommended setup: provide the three-part evidence bundle/)).toBeInTheDocument();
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
  fireEvent.change(screen.getByLabelText("Choose reviewed cash flows CSV"), {
    target: { files: [cashFlows] },
  });
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(screen.getByRole("button", { name: "Import data" }));

  expect(onImport).toHaveBeenCalledWith(
    "Joint brokerage",
    [positions],
    balanceHistory,
    [cashFlows],
  );
});

test("each manual evidence item explains where to obtain its Fidelity data", () => {
  renderDialog();

  const balanceHelp = screen.getByRole("button", { name: "Where to get the BalanceHistory response" });
  const positionsHelp = screen.getByRole("button", { name: "Where to get the Positions CSV" });
  const cashFlowHelp = screen.getByRole("button", { name: "Where to get the reviewed cash flows CSV" });

  expect(balanceHelp).toHaveAccessibleDescription(/Portfolio Summary.*DevTools.*Network.*Response/i);
  expect(positionsHelp).toHaveAccessibleDescription(/Portfolio.*Positions.*overflow menu.*Download/i);
  expect(cashFlowHelp).toHaveAccessibleDescription(/Activity & Orders.*Custom range.*365 days.*review candidate/i);
  expect(screen.getAllByRole("tooltip")).toHaveLength(3);

  const balanceTooltip = document.getElementById(balanceHelp.getAttribute("aria-describedby")!);
  fireEvent.focus(balanceHelp);
  expect(balanceTooltip).toHaveClass("is-visible", "evidence-help__tooltip--right");
  fireEvent.blur(balanceHelp);
  expect(balanceTooltip).not.toHaveClass("is-visible");
});

test("positions and cash-flow CSV collections support adding and removing files", () => {
  renderDialog();

  const positionsDrop = screen.getByLabelText("Choose Positions CSV").closest(".file-drop")!;
  const cashFlowsDrop = screen.getByLabelText("Choose reviewed cash flows CSV").closest(".file-drop")!;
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
  expect(cashFlowsDrop).toContainElement(screen.getByRole("list", { name: "Selected reviewed cash flow CSVs" }));

  fireEvent.click(screen.getByRole("button", { name: "Remove desktop-positions.csv from Positions CSVs" }));
  fireEvent.click(screen.getByRole("button", { name: "Remove desktop-cash-flows-2.csv from reviewed cash flow CSVs" }));

  expect(screen.queryByText("desktop-positions.csv")).not.toBeInTheDocument();
  expect(screen.queryByText("desktop-cash-flows-2.csv")).not.toBeInTheDocument();
  expect(screen.getAllByText(/1 file selected/)).toHaveLength(2);
});
