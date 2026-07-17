import { describe, expect, it } from "vitest";
import type { FactorPolicy } from "../types";
import {
  deleteTransitionDraft,
  getAnalysisViewMode,
  getHoldingColumns,
  getLastWorkspaceRoute,
  getPerformanceMetricKeys,
  getPerformanceRange,
  getSavedTransitionDrafts,
  rememberWorkspaceRoute,
  saveTransitionDraft,
  setAnalysisViewMode,
  setHoldingColumns,
  setPerformanceMetricKeys,
  setPerformanceRange,
  workspaceStorageKeyForTests,
} from "./workspacePreferences";

const policy: FactorPolicy = {
  label: "Saved policy",
  max_position_weight: 0.05,
  max_sector_weight: 0.2,
  max_theme_weight: 0.15,
  min_completion_weight: 0.25,
  max_completion_sleeve_weight: 0.5,
  turnover_limit: 0.4,
  enabled_factor_keys: ["value"],
  completion_destination_symbols: ["CORE"],
  sector_constraint_enabled: true,
  theme_constraint_enabled: false,
  factor_bands: [{
    key: "value",
    label: "Value",
    direction: "Keep within the review band",
    lower_bound: -0.5,
    upper_bound: 0.5,
  }],
};

describe("browser-local workspace preferences", () => {
  it("persists route, display, range, and table choices by portfolio", () => {
    rememberWorkspaceRoute("one", "risk");
    setAnalysisViewMode("advanced");
    setPerformanceRange("one", "5y");
    setHoldingColumns("one", ["capital", "modeled-risk"]);
    setPerformanceMetricKeys("one", ["sharpe", "max_drawdown", "sharpe"]);

    expect(getLastWorkspaceRoute()).toEqual({ portfolioId: "one", page: "risk" });
    expect(getAnalysisViewMode()).toBe("advanced");
    expect(getPerformanceRange("one")).toBe("5y");
    expect(getHoldingColumns("one")).toEqual(["capital", "modeled-risk"]);
    expect(getPerformanceMetricKeys("one")).toEqual(["sharpe", "max_drawdown"]);
    expect(getPerformanceRange("two")).toBe("all");
  });

  it("stores only validated transition assumptions and supports deletion", () => {
    const draft = {
      id: "draft-1",
      name: "Lower concentration",
      createdAt: "2026-07-16T12:00:00Z",
      snapshotDate: "2026-07-10",
      factorModelId: "style_factor_proxy_v1",
      policy,
    };
    expect(saveTransitionDraft("one", draft)).toEqual([draft]);
    expect(getSavedTransitionDrafts("one")).toEqual([draft]);
    expect(deleteTransitionDraft("one", "draft-1")).toEqual([]);
  });

  it("fails closed to defaults when storage is malformed", () => {
    window.localStorage.setItem(workspaceStorageKeyForTests, JSON.stringify({
      version: 1,
      lastPortfolioId: 42,
      lastPage: "secrets",
      viewMode: "expert",
      portfolios: {
        one: {
          performanceRange: "lifetime",
          holdingColumns: ["capital", "account-number"],
          performanceMetricKeys: ["sharpe", 12],
          savedTransitions: [{ id: "bad", policy: { label: "incomplete" } }],
        },
      },
    }));

    expect(getLastWorkspaceRoute()).toEqual({ portfolioId: null, page: "home" });
    expect(getAnalysisViewMode()).toBe("advanced");
    expect(getPerformanceRange("one")).toBe("all");
    expect(getHoldingColumns("one")).toEqual(["capital"]);
    expect(getPerformanceMetricKeys("one")).toEqual(["sharpe"]);
    expect(getSavedTransitionDrafts("one")).toEqual([]);
  });
});
