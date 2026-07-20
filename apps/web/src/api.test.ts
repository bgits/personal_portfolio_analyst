import { afterEach, describe, expect, test, vi } from "vitest";
import { fetchPortfolios, runBenchmarkStress, runPassiveLeverage } from "./api";

function response(body: unknown, status = 400): Response {
  return new Response(typeof body === "string" ? body : JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

afterEach(() => vi.unstubAllGlobals());

describe("API response handling", () => {
  test("returns successful JSON", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response([{ id: "portfolio-1" }], 200)));
    await expect(fetchPortfolios()).resolves.toEqual([{ id: "portfolio-1" }]);
  });

  test("posts a request-scoped benchmark shock without persistence fields", async () => {
    const payload = { available: true, shock: -0.4 };
    const fetchMock = vi.fn().mockResolvedValue(response(payload, 200));
    vi.stubGlobal("fetch", fetchMock);

    await expect(runBenchmarkStress("portfolio-1", { shock: -0.4 })).resolves.toEqual(payload);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/portfolios/portfolio-1/benchmark-stress",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ shock: -0.4 }),
      }),
    );
  });

  test("posts request-scoped passive leverage assumptions", async () => {
    const payload = { source: "replica", scenario_cumulative_return: 0.24 };
    const fetchMock = vi.fn().mockResolvedValue(response(payload, 200));
    vi.stubGlobal("fetch", fetchMock);

    await expect(runPassiveLeverage("portfolio-1", {
      source: "replica",
      exposure: 1.5,
      annual_margin_rate: 0.07,
    })).resolves.toEqual(payload);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/portfolios/portfolio-1/passive-leverage",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          source: "replica",
          exposure: 1.5,
          annual_margin_rate: 0.07,
        }),
      }),
    );
  });

  test("uses a plain API detail", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response({ detail: "Portfolio not found" }, 404)));
    await expect(fetchPortfolios()).rejects.toThrow("Portfolio not found");
  });

  test("formats validation fields without the transport body prefix", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response({
      detail: [
        { loc: ["body", "holdings", 0, "symbol"], msg: "Required" },
        { msg: "Invalid value" },
      ],
    }, 422)));
    await expect(fetchPortfolios()).rejects.toThrow(
      "holdings.0.symbol: Required; Invalid value",
    );
  });

  test("includes structured issue codes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response({
      detail: {
        message: "Import blocked",
        issue_counts: { unresolved_cash_flow: 2, missing_history: 1 },
      },
    })));
    await expect(fetchPortfolios()).rejects.toThrow(
      "Import blocked (unresolved_cash_flow, missing_history)",
    );
  });

  test.each([
    [response({ detail: [] }, 422), "Request failed with 422"],
    [response({}, 503), "Request failed with 503"],
    [response("not-json", 502), "Request failed"],
  ])("falls back for an incomplete error payload", async (failedResponse, expected) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(failedResponse));
    await expect(fetchPortfolios()).rejects.toThrow(expected);
  });
});
