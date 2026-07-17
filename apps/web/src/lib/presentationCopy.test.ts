import { expect, test } from "vitest";
import { hideMarketDataVendor, publicSourceVersion } from "./presentationCopy";

test("removes market-data vendor names from user-facing copy", () => {
  expect(hideMarketDataVendor("Tiingo adjusted daily returns")).toBe("adjusted daily returns");
  expect(hideMarketDataVendor("SPY uses adjusted closes from tiingo.")).toBe("SPY uses adjusted closes.");
});

test("replaces provider-specific source versions with a public label", () => {
  expect(publicSourceVersion("tiingo_eod_v1")).toBe("Public market data");
  expect(publicSourceVersion("ff5_momentum_v1")).toBe("ff5_momentum_v1");
});
