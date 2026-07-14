import { describe, expect, it } from "vitest";
import {
  currency,
  formatDays,
  formatTearSheetValue,
  monthName,
  percent,
  shortDate,
  signedPercent,
} from "./format";

describe("format helpers", () => {
  it("formats portfolio values and weights", () => {
    expect(currency.format(380000)).toBe("$380,000");
    expect(percent.format(0.27)).toBe("27%");
  });

  it("formats snapshot dates without timezone drift", () => {
    expect(shortDate("2026-07-10")).toBe("Jul 10, 2026");
  });

  it("formats tear-sheet values without inventing unavailable results", () => {
    expect(formatTearSheetValue(0.1234, "percent")).toBe("12.3%");
    expect(formatTearSheetValue(1.234, "ratio")).toBe("1.23");
    expect(formatTearSheetValue(12, "count")).toBe("12");
    expect(formatTearSheetValue(null, "percent")).toBe("Not available");
    expect(formatTearSheetValue(Number.NaN, "ratio")).toBe("Not available");
    expect(formatTearSheetValue(-0.0001, "ratio")).toBe("0");
  });

  it("formats signed returns, calendar months, and durations", () => {
    expect(signedPercent.format(0.024)).toBe("+2.4%");
    expect(signedPercent.format(-0.024)).toBe("-2.4%");
    expect(monthName(1)).toBe("Jan");
    expect(formatDays(1)).toBe("1 day");
    expect(formatDays(42)).toBe("42 days");
  });
});
