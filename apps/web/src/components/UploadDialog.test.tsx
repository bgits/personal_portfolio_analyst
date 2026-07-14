import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { UploadDialog } from "./UploadDialog";

afterEach(cleanup);

function renderDialog() {
  return render(
    <UploadDialog
      open
      busy={false}
      error={null}
      onClose={vi.fn()}
      onImport={vi.fn().mockResolvedValue(undefined)}
    />,
  );
}

test("Codex is the recommended default and copies a deterministic skill prompt", async () => {
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, "clipboard", {
    configurable: true,
    value: { writeText },
  });
  renderDialog();

  expect(screen.getByRole("tab", { name: "Use Codex" })).toHaveAttribute("aria-selected", "true");
  expect(screen.getByText("Recommended for daily returns")).toBeInTheDocument();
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

test("manual setup remains available and states its analytical boundary", () => {
  renderDialog();

  fireEvent.click(screen.getByRole("tab", { name: "Import files manually" }));

  expect(screen.getByText("Positions CSV")).toBeInTheDocument();
  expect(screen.getByText("Monthly history CSV")).toBeInTheDocument();
  expect(screen.getByText(/Manual files do not create the reviewed daily return series/)).toBeInTheDocument();
});
