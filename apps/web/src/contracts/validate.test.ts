import { describe, expect, it } from "vitest";
import { dashboardFixture } from "../test/dashboardFixture";
import { validateDashboardData } from "./validate";

describe("dashboard transport validation", () => {
  it("accepts the typed dashboard fixture", () => {
    const dashboard = dashboardFixture();
    expect(validateDashboardData(dashboard)).toBe(dashboard);
  });

  it("rejects duplicate identities and non-finite values", () => {
    const duplicate = dashboardFixture();
    duplicate.holdings[1].symbol = duplicate.holdings[0].symbol.toLowerCase();
    expect(() => validateDashboardData(duplicate)).toThrow(/duplicate holding/i);

    const nonfinite = dashboardFixture();
    nonfinite.holdings[0].market_value = Number.NaN;
    expect(() => validateDashboardData(nonfinite)).toThrow(/must be finite/i);
  });
});
