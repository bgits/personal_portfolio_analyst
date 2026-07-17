import { describe, expect, it } from "vitest";
import { durableJobIsActive, durableJobPollDelay } from "./durableJobPolling";

describe("durable job polling policy", () => {
  it("recognizes resumable lifecycle states", () => {
    expect(durableJobIsActive({ status: "queued", next_retry_at: null })).toBe(true);
    expect(durableJobIsActive({ status: "paused", next_retry_at: null })).toBe(true);
    expect(durableJobIsActive({ status: "ready", next_retry_at: null })).toBe(false);
    expect(durableJobIsActive(null)).toBe(false);
  });

  it("bounds paused retries without slowing ordinary checkpoints", () => {
    const now = Date.parse("2026-07-17T12:00:00Z");
    expect(durableJobPollDelay({ status: "running", next_retry_at: null }, 750, now)).toBe(750);
    expect(durableJobPollDelay({
      status: "paused",
      next_retry_at: "2026-07-17T12:00:02Z",
    }, 750, now)).toBe(2_000);
    expect(durableJobPollDelay({
      status: "paused",
      next_retry_at: "2026-07-17T13:00:00Z",
    }, 750, now)).toBe(15_000);
  });
});
