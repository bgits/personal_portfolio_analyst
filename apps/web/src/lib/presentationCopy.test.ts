import { expect, test } from "vitest";
import {
  hideMarketDataVendor,
  investorEvidenceCopy,
  presentCapability,
  publicSourceVersion,
  riskBasisLabel,
  riskModelLabel,
} from "./presentationCopy";

test("removes market-data vendor names from user-facing copy", () => {
  expect(hideMarketDataVendor("Tiingo adjusted daily returns")).toBe("adjusted daily returns");
  expect(hideMarketDataVendor("SPY uses adjusted closes from tiingo.")).toBe("SPY uses adjusted closes.");
});

test("replaces provider-specific source versions with a public label", () => {
  expect(publicSourceVersion("tiingo_eod_v1")).toBe("Public market data");
  expect(publicSourceVersion("ff5_momentum_v1")).toBe("ff5_momentum_v1");
});

test("translates technical evidence phrases without changing their analytical meaning", () => {
  expect(investorEvidenceCopy("Cash has no governed end-of-day return-series contract."))
    .toBe("Cash is excluded because this app does not have daily return history for it.");
  expect(investorEvidenceCopy("A complete cash-flow-reviewed daily return series is required."))
    .toBe("Complete daily portfolio values and cash flows are required.");
  expect(investorEvidenceCopy("Private holdings do not have V1 proxy-risk coverage."))
    .toBe("Private holdings do not have risk-model support.");
});

test("presents risk evidence in investor language", () => {
  expect(riskBasisLabel("historical_adjusted_returns")).toBe("Uses daily market prices");
  expect(riskModelLabel("assumption_based_proxy")).toBe("Asset-type risk estimate");
});

test("translates capability contracts at the presentation boundary", () => {
  expect(presentCapability({
    key: "performance",
    label: "Performance estimate",
    available: true,
    status: "Modified Dietz estimate",
    detail: "Synthetic monthly estimate.",
  })).toEqual({
    label: "Performance",
    status: "Estimated",
    detail: "Exact cash-flow timing was unavailable, so cash flows are assumed to occur halfway through each period. This is not an exact time-weighted return.",
  });

  expect(presentCapability({
    key: "tax",
    label: "Tax-aware transition",
    available: false,
    status: "Needs tax lots",
    detail: "Aggregate cost basis is insufficient for lot-aware trade analysis.",
  })).toEqual({
    label: "Tax-aware analysis",
    status: "Unavailable",
    detail: "Add purchase date, quantity, and cost basis for each tax lot to analyze a tax-aware transition.",
  });
});
