import { useState } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { dashboardFixture } from "../test/dashboardFixture";
import type { HoldingMetric } from "../types";
import { PositionInspector } from "./PositionInspector";

afterEach(cleanup);

test("names the dialog, explains proxy inputs, closes on Escape, and restores focus", async () => {
  const holding = dashboardFixture().holdings[0];

  function Harness() {
    const [selected, setSelected] = useState<HoldingMetric | null>(null);
    return (
      <>
        <button type="button" onClick={() => setSelected(holding)}>Open AAA</button>
        <PositionInspector holding={selected} onClose={() => setSelected(null)} />
      </>
    );
  }

  render(<Harness />);
  const trigger = screen.getByRole("button", { name: "Open AAA" });
  trigger.focus();
  fireEvent.click(trigger);

  const dialog = screen.getByRole("dialog", { name: "AAA" });
  expect(dialog).toHaveAttribute("aria-modal", "true");
  expect(screen.getByText(/AAA contributes 78% of modeled variance/i)).toBeInTheDocument();
  expect(screen.getByText(/66.7% of modeled capital \(60% of total positive portfolio value\)/i)).toBeInTheDocument();
  expect(screen.getByText(/40% annual volatility prior/i)).toBeInTheDocument();
  expect(screen.getByText(/25% weighted average assumed correlation/i)).toBeInTheDocument();
  expect(screen.getByText("+11.3 pp")).toBeInTheDocument();
  expect(screen.getByText(/not measured from this security's return history/i)).toBeInTheDocument();
  await waitFor(() => expect(screen.getByRole("button", { name: "Close holding details" })).toHaveFocus());

  trigger.focus();
  fireEvent.keyDown(document, { key: "Tab" });
  expect(screen.getByRole("button", { name: "Close holding details" })).toHaveFocus();

  fireEvent.keyDown(document, { key: "Escape" });

  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  await waitFor(() => expect(trigger).toHaveFocus());
});

test("labels an unmodeled holding as excluded and does not manufacture an explanation", () => {
  const holding = dashboardFixture().holdings[2];

  render(<PositionInspector holding={holding} onClose={vi.fn()} />);

  expect(screen.getByRole("dialog", { name: "UNSUPPORTED" })).toBeInTheDocument();
  expect(screen.getByText("Excluded from model")).toBeInTheDocument();
  expect(screen.getByText("Private holdings do not have V1 proxy-risk coverage.")).toBeInTheDocument();
  expect(screen.queryByText("Why it ranks here")).not.toBeInTheDocument();
});

test("uses historical volatility and correlation language for a historical model", () => {
  const data = dashboardFixture();
  data.risk.evidence.status = "historical_adjusted_returns";

  render(
    <PositionInspector
      holding={data.holdings[0]}
      onClose={vi.fn()}
      risk={data.risk}
    />,
  );

  expect(screen.getByText("Historical adjusted returns")).toBeInTheDocument();
  expect(screen.getByText("Annualized volatility")).toBeInTheDocument();
  expect(screen.getByText("Average historical correlation")).toBeInTheDocument();
  expect(screen.getByText(/within this historical model/i)).toBeInTheDocument();
  expect(screen.getByText(/weighted average historical correlation/i)).toBeInTheDocument();
});
