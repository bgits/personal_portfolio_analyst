import { describe, expect, test } from "vitest";
import { dropDestinationIndex, pointerPlacement } from "./metricReordering";

describe("metric reordering", () => {
  test.each([
    [0, 2, "before", 1],
    [0, 2, "after", 2],
    [2, 0, "before", 0],
    [2, 0, "after", 1],
  ] as const)("moves index %s around %s %s", (source, target, placement, expected) => {
    expect(dropDestinationIndex(source, target, placement)).toBe(expected);
  });

  test("uses horizontal placement near the row center", () => {
    const target = { left: 10, top: 20, width: 100, height: 40 };
    expect(pointerPlacement({ x: 59, y: 40 }, target)).toBe("before");
    expect(pointerPlacement({ x: 61, y: 40 }, target)).toBe("after");
  });

  test("uses vertical placement when rows wrap", () => {
    const target = { left: 10, top: 20, width: 100, height: 40 };
    expect(pointerPlacement({ x: 100, y: 25 }, target)).toBe("before");
    expect(pointerPlacement({ x: 20, y: 55 }, target)).toBe("after");
  });
});
