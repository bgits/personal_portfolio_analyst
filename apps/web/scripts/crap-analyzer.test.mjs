import { describe, expect, it } from "vitest";

import { analyzeSource, crapScore, riskForScore } from "./crap-analyzer.mjs";

function location(line, column = 0) {
  return { start: { line, column }, end: { line, column: column + 1 } };
}

describe("CRAP TypeScript analyzer", () => {
  it("uses the CRAP formula and shared risk thresholds", () => {
    expect(crapScore(12, 45)).toBeCloseTo(35.958);
    expect(crapScore(12, 100)).toBe(12);
    expect(riskForScore(5)).toBe("low");
    expect(riskForScore(5.01)).toBe("moderate");
    expect(riskForScore(30)).toBe("high");
  });

  it("counts TypeScript decisions and maps statement plus branch coverage", () => {
    const source = `export function classify(value: number) {
  if (value > 0 && value < 10) {
    return "small";
  }
  return value === 10 ? "ten" : "other";
}

export const wrap = (value?: number) => value ?? 0;
`;
    const coverage = {
      statementMap: {
        0: location(2),
        1: location(3),
        2: location(5),
        3: location(8, 38),
      },
      s: { 0: 1, 1: 1, 2: 0, 3: 0 },
      branchMap: {
        0: { loc: location(2), locations: [location(2), location(2)] },
        1: { loc: location(5), locations: [location(5), location(5)] },
        2: { loc: location(8, 40), locations: [location(8), location(8)] },
      },
      b: { 0: [1, 0], 1: [0, 0], 2: [0, 0] },
    };

    const entries = analyzeSource(source, "sample.ts", coverage);
    const byName = new Map(entries.map((entry) => [entry.function, entry]));

    expect(byName.get("classify").complexity).toBe(4);
    expect(byName.get("classify").coverage).toBeCloseTo(42.86);
    expect(byName.get("wrap").complexity).toBe(2);
    expect(byName.get("wrap").coverage).toBe(0);
  });

  it("reports nested callbacks separately from their parent", () => {
    const source = `export function normalize(values: number[]) {
  return values.map((value) => value > 0 ? value : 0);
}`;

    const entries = analyzeSource(source, "sample.ts");
    expect(entries.map((entry) => [entry.function, entry.complexity])).toEqual([
      ["normalize", 1],
      ["normalize.<callback@2>", 2],
    ]);
  });
});
