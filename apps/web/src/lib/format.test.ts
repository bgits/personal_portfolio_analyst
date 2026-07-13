import { describe, expect, it } from "vitest";
import { currency, percent, shortDate } from "./format";

describe("format helpers", () => {
  it("formats portfolio values and weights", () => {
    expect(currency.format(380000)).toBe("$380,000");
    expect(percent.format(0.27)).toBe("27%");
  });

  it("formats snapshot dates without timezone drift", () => {
    expect(shortDate("2026-07-10")).toBe("Jul 10, 2026");
  });
});
