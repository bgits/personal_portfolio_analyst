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
  expect(screen.getByText(/Recommended setup: upload the three-part evidence bundle/)).toBeInTheDocument();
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

test("manual setup requires the same three reviewed evidence files", () => {
  const { onImport } = renderDialog();

  expect(screen.getByText("Positions CSV")).toBeInTheDocument();
  expect(screen.getByText("Daily account values CSV")).toBeInTheDocument();
  expect(screen.getByText("Reviewed cash flows CSV")).toBeInTheDocument();
  expect(screen.getByText(/Recommended setup: upload the three-part evidence bundle/)).toBeInTheDocument();
  expect(screen.getByRole("checkbox")).not.toBeChecked();
  expect(screen.getByRole("button", { name: "Import files" })).toBeDisabled();

  const positions = new File(["positions"], "positions.csv", { type: "text/csv" });
  const accountValues = new File(["values"], "account-values.csv", { type: "text/csv" });
  const cashFlows = new File(["flows"], "cash-flows.csv", { type: "text/csv" });
  fireEvent.change(screen.getByLabelText("Account display name"), {
    target: { value: "Joint brokerage" },
  });
  fireEvent.change(screen.getByText("Positions CSV").closest("label")!.querySelector("input")!, {
    target: { files: [positions] },
  });
  fireEvent.change(screen.getByText("Daily account values CSV").closest("label")!.querySelector("input")!, {
    target: { files: [accountValues] },
  });
  fireEvent.change(screen.getByText("Reviewed cash flows CSV").closest("label")!.querySelector("input")!, {
    target: { files: [cashFlows] },
  });
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(screen.getByRole("button", { name: "Import files" }));

  expect(onImport).toHaveBeenCalledWith(
    "Joint brokerage",
    positions,
    accountValues,
    cashFlows,
  );
});
