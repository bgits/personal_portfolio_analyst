import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Shell } from "./Shell";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("Shell", () => {
  it("returns to the top when navigating between analysis pages", () => {
    const onPageChange = vi.fn();
    const scrollTo = vi.spyOn(window, "scrollTo").mockImplementation(() => undefined);

    render(
      <Shell
        page="overview"
        onPageChange={onPageChange}
        portfolios={[
          {
            id: "portfolio-1",
            name: "Illustrative portfolio",
            source_label: "Synthetic fixture",
            snapshot_date: "2026-07-10",
            created_at: "2026-07-10T00:00:00Z",
            is_demo: true,
          },
        ]}
        selectedId="portfolio-1"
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
});
