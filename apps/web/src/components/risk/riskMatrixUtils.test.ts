import { describe, expect, test } from "vitest";
import { nextMatrixCell } from "./riskMatrixUtils";

describe("nextMatrixCell", () => {
  test.each([
    ["ArrowUp", { row: 1, column: 1 }, { row: 0, column: 1 }],
    ["ArrowDown", { row: 1, column: 1 }, { row: 2, column: 1 }],
    ["ArrowLeft", { row: 1, column: 1 }, { row: 1, column: 0 }],
    ["ArrowRight", { row: 1, column: 1 }, { row: 1, column: 2 }],
    ["PageUp", { row: 12, column: 1 }, { row: 2, column: 1 }],
    ["PageDown", { row: 1, column: 1 }, { row: 11, column: 1 }],
    ["Home", { row: 5, column: 5 }, { row: 5, column: 0 }],
    ["End", { row: 5, column: 5 }, { row: 5, column: 19 }],
  ])("moves %s within the matrix", (key, current, expected) => {
    expect(nextMatrixCell(key, current, 20)).toEqual(expected);
  });

  test("supports whole-matrix Home and End navigation", () => {
    expect(nextMatrixCell("Home", { row: 5, column: 5 }, 20, true)).toEqual({ row: 0, column: 0 });
    expect(nextMatrixCell("End", { row: 5, column: 5 }, 20, true)).toEqual({ row: 19, column: 19 });
  });

  test("clamps movement and ignores unsupported or empty navigation", () => {
    expect(nextMatrixCell("ArrowUp", { row: 0, column: 0 }, 2)).toEqual({ row: 0, column: 0 });
    expect(nextMatrixCell("ArrowRight", { row: 1, column: 1 }, 2)).toEqual({ row: 1, column: 1 });
    expect(nextMatrixCell("Enter", { row: 0, column: 0 }, 2)).toBeNull();
    expect(nextMatrixCell("ArrowDown", { row: 0, column: 0 }, 0)).toBeNull();
  });
});
