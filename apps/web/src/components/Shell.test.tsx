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
    const [page, setPage] = useState<PageKey>("home");
    const [mobileOpen, setMobileOpen] = useState(false);
    return (
      <Shell
        page={page}
        onPageChange={setPage}
        pageHref={(nextPage) => `/portfolios/one/${nextPage}`}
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
  expect(within(desktopNavigation).getAllByRole("link").map((link) => link.textContent)).toEqual([
    "Dashboard",
    "Performance",
    "Risk",
    "Factors",
    "Passive alternative",
    "Rebalance",
    "Data & assumptions",
  ]);
  expect(screen.getByRole("link", { name: "Dashboard" })).toHaveAttribute("aria-current", "page");
  expect(screen.getByRole("link", { name: "Source" })).toHaveAttribute(
    "href",
    "https://github.com/bgits/personal_portfolio_analyst",
  );
  expect(screen.getByRole("link", { name: "License" })).toHaveAttribute(
    "href",
    "https://github.com/bgits/personal_portfolio_analyst/blob/main/LICENSE",
  );
  expect(screen.getByText("Portfolio Analyst is open source under AGPL-3.0-only.")).toBeInTheDocument();
  expect(screen.queryByRole("dialog", { name: "Mobile navigation" })).not.toBeInTheDocument();

  const portfolioPicker = screen.getByRole("combobox", { name: /Portfolio Long-term account/ });
  expect(portfolioPicker).toHaveAttribute("aria-expanded", "false");
  fireEvent.click(portfolioPicker);
  const portfolioList = screen.getByRole("listbox", { name: "Switch portfolio" });
  const firstPortfolio = within(portfolioList).getByRole("option", { name: /Long-term account/ });
  const secondPortfolio = within(portfolioList).getByRole("option", { name: /Second account/ });
  expect(firstPortfolio).toHaveAttribute("aria-selected", "true");
  expect(secondPortfolio).toHaveAttribute("aria-selected", "false");
  fireEvent.keyDown(portfolioList, { key: "ArrowDown" });
  expect(portfolioList).toHaveAttribute("aria-activedescendant", secondPortfolio.id);
  fireEvent.keyDown(portfolioList, { key: "Enter" });
  expect(onPortfolioChange).toHaveBeenCalledWith("two");
  expect(screen.queryByRole("listbox", { name: "Switch portfolio" })).not.toBeInTheDocument();
  await waitFor(() => expect(portfolioPicker).toHaveFocus());

  const menuButton = screen.getByRole("button", { name: "Open menu" });
  fireEvent.click(menuButton);
  expect(menuButton).toHaveAttribute("aria-expanded", "true");
  const drawer = screen.getByRole("dialog", { name: "Mobile navigation" });
  await waitFor(() => expect(within(drawer).getByRole("button", { name: "Close menu" })).toHaveFocus());
  fireEvent.click(within(drawer).getByRole("link", { name: "Performance" }));
  expect(screen.queryByRole("dialog", { name: "Mobile navigation" })).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Performance" })).toHaveAttribute("aria-current", "page");
  await waitFor(() => expect(menuButton).toHaveFocus());

  fireEvent.click(screen.getByRole("button", { name: "Open menu" }));
  fireEvent.keyDown(window, { key: "Escape" });
  expect(screen.queryByRole("dialog", { name: "Mobile navigation" })).not.toBeInTheDocument();
  await waitFor(() => expect(menuButton).toHaveFocus());
});

test("describes portfolio context and restores focus when the picker is dismissed", async () => {
  render(
    <Shell
      page="home"
      onPageChange={vi.fn()}
      pageHref={(nextPage) => `/portfolios/one/${nextPage}`}
      portfolios={[
        { ...portfolios[0], is_demo: true },
        portfolios[1],
      ]}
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

  const picker = screen.getByRole("combobox", { name: /Portfolio Long-term account/ });
  expect(picker).toHaveTextContent("Illustrative demo · Jul 14, 2026");
  fireEvent.keyDown(picker, { key: "ArrowDown" });
  const listbox = screen.getByRole("listbox", { name: "Switch portfolio" });
  const secondPortfolio = within(listbox).getByRole("option", { name: /Second account/ });
  fireEvent.keyDown(listbox, { key: "s" });
  expect(listbox).toHaveAttribute("aria-activedescendant", secondPortfolio.id);
  fireEvent.keyDown(listbox, { key: "Escape" });
  expect(screen.queryByRole("listbox", { name: "Switch portfolio" })).not.toBeInTheDocument();
  await waitFor(() => expect(picker).toHaveFocus());
});

test("returns to the top when navigating between analysis pages", () => {
  const onPageChange = vi.fn();
  const scrollTo = vi.spyOn(window, "scrollTo").mockImplementation(() => undefined);

  render(
    <Shell
      page="home"
      onPageChange={onPageChange}
      pageHref={(nextPage) => `/portfolios/one/${nextPage}`}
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

  fireEvent.click(screen.getByRole("link", { name: "Factors" }));

  expect(onPageChange).toHaveBeenCalledWith("exposures");
  expect(scrollTo).toHaveBeenCalledWith({ top: 0, behavior: "auto" });
});
