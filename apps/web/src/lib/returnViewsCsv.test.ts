import { describe, expect, it } from "vitest";
import { buildReturnViewsCsv } from "./returnViewsCsv";

describe("return-view CSV export", () => {
  it("exports explicit percentage columns and guards spreadsheet text", () => {
    const csv = buildReturnViewsCsv([
      {
        symbol: "AAA",
        name: "=Untrusted name",
        currentWeight: 0.625,
        expectedReturnPct: "18.5",
        confidencePct: "80",
      },
      {
        symbol: "BBB",
        name: "Balanced ETF",
        currentWeight: 0.375,
        expectedReturnPct: "-12",
        confidencePct: "60",
      },
    ]);

    expect(csv).toContain(
      "symbol,name,current_weight_pct,expected_return_pct,confidence_pct,"
      + "rationale,source_url,as_of_date",
    );
    expect(csv).toContain("AAA,'=Untrusted name,62.5,18.5,80,,,");
    expect(csv).toContain("BBB,Balanced ETF,37.5,-12,60,,,");
  });
});
