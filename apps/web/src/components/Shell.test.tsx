import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { useState } from "react";
import type { PageKey } from "../types";
import { Shell } from "./Shell";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const portfolios = [
  { id: "one", name: "Long-term account", source_label: "test", snapshot_date: "2026-07-14", created_at: "2026-07-14T12:00:00Z", is_demo: false, revision_number: 1, updated_at: "2026-07-14T12:00:00Z" },
  { id: "two", name: "Second account", source_label: "test", snapshot_date: "2026-07-13", created_at: "2026-07-13T12:00:00Z", is_demo: false, revision_number: 1, updated_at: "2026-07-13T12:00:00Z" },
];

test("keeps reference-aligned navigation prominent and contains focus in the mobile dialog", async () => {
  const onPortfolioChange = vi.fn();
  vi.spyOn(window, "scrollTo").mockImplementation(() => undefined);

  function Harness() {
    const [page, setPage] = useState<PageKey>("overview");
    const [mobileOpen, setMobileOpen] = useState(false);
    return (
      <Shell
        page={page}
        onPageChange={setPage}
        portfolios={portfolios}
        selectedId="one"
        onPortfolioChange={onPortfolioChange}
        onUpload={vi.fn()}
        onRefresh={vi.fn()}
        mobileOpen={mobileOpen}
        onMobileOpen={setMobileOpen}
      >
        <div>Workspace content</div>
      </Shell>
    );
  }

  render(<Harness />);

  const desktopNavigation = screen.getByRole("navigation", { name: "Primary navigation" });
  expect(within(desktopNavigation).getAllByRole("button").map((button) => button.textContent)).toEqual([
    "Dashboard",
    "Portfolio",
    "Factors",
    "Strategy Tear Sheet",
    "Rebalance",
    "Data",
  ]);
  expect(screen.getByRole("button", { name: "Dashboard" })).toHaveAttribute("aria-current", "page");
  expect(screen.queryByRole("dialog", { name: "Mobile navigation" })).not.toBeInTheDocument();

  fireEvent.change(screen.getByRole("combobox", { name: "Portfolio" }), { target: { value: "two" } });
  expect(onPortfolioChange).toHaveBeenCalledWith("two");

  const menuButton = screen.getByRole("button", { name: "Open menu" });
  fireEvent.click(menuButton);
  expect(menuButton).toHaveAttribute("aria-expanded", "true");
  const drawer = screen.getByRole("dialog", { name: "Mobile navigation" });
  await waitFor(() => expect(within(drawer).getByRole("button", { name: "Close menu" })).toHaveFocus());
  fireEvent.click(within(drawer).getByRole("button", { name: "Strategy Tear Sheet" }));
  expect(screen.queryByRole("dialog", { name: "Mobile navigation" })).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Strategy Tear Sheet" })).toHaveAttribute("aria-current", "page");
  await waitFor(() => expect(menuButton).toHaveFocus());

  fireEvent.click(screen.getByRole("button", { name: "Open menu" }));
  fireEvent.keyDown(window, { key: "Escape" });
  expect(screen.queryByRole("dialog", { name: "Mobile navigation" })).not.toBeInTheDocument();
  await waitFor(() => expect(menuButton).toHaveFocus());
});

test("returns to the top when navigating between analysis pages", () => {
  const onPageChange = vi.fn();
  const scrollTo = vi.spyOn(window, "scrollTo").mockImplementation(() => undefined);

  render(
    <Shell
      page="overview"
      onPageChange={onPageChange}
      portfolios={portfolios}
      selectedId="one"
      onPortfolioChange={vi.fn()}
      onUpload={vi.fn()}
      onRefresh={vi.fn()}
      mobileOpen={false}
      onMobileOpen={vi.fn()}
    >
      <div>Analysis content</div>
    </Shell>,
  );

  fireEvent.click(screen.getByRole("button", { name: "Factors" }));

  expect(onPageChange).toHaveBeenCalledWith("factors");
  expect(scrollTo).toHaveBeenCalledWith({ top: 0, behavior: "auto" });
});
