import { describe, expect, it } from "vitest";
import { buildAppPath, parseAppRoute, routeForPage } from "./navigation";

describe("portfolio routes", () => {
  it("round-trips every canonical analysis view", () => {
    const pages = [
      "home",
      "performance",
      "risk",
      "exposures",
      "passive-comparison",
      "transition",
      "data",
    ] as const;
    pages.forEach((page) => {
      const route = routeForPage("portfolio / one", page, "5y");
      expect(parseAppRoute(...splitPath(buildAppPath(route)))).toEqual(route);
    });
  });

  it("normalizes inspectable query state and removes unrelated parameters", () => {
    expect(parseAppRoute("/portfolios/one/risk", "?holding=aapl&range=5y&token=private"))
      .toEqual({ portfolioId: "one", page: "risk", riskHolding: "AAPL" });
    expect(buildAppPath({ portfolioId: "one", page: "data", dataSection: "exclusions" }))
      .toBe("/portfolios/one/data?section=exclusions");
    expect(buildAppPath({ portfolioId: "one", page: "performance", performanceRange: "all" }))
      .toBe("/portfolios/one/performance");
  });

  it("rejects unknown paths and ignores invalid query values", () => {
    expect(parseAppRoute("/risk", "")).toBeNull();
    expect(parseAppRoute("/portfolios/one/unknown", "")).toBeNull();
    expect(parseAppRoute("/portfolios/one/performance", "?range=lifetime"))
      .toEqual({ portfolioId: "one", page: "performance" });
    expect(parseAppRoute("/portfolios/one/risk", "?holding=%3Cscript%3E"))
      .toEqual({ portfolioId: "one", page: "risk" });
  });
});

function splitPath(path: string): [string, string] {
  const [pathname, search = ""] = path.split("?");
  return [pathname, search ? `?${search}` : ""];
}
