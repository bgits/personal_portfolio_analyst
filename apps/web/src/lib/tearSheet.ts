import type { TearSheetAvailabilityStatus } from "../types";

const STATUS_LABELS: Record<TearSheetAvailabilityStatus, string> = {
  available: "Available",
  insufficient_history: "Insufficient history",
  missing_benchmark: "Benchmark not attached",
  missing_risk_free: "Risk-free series not attached",
  missing_target: "Target return not attached",
  not_derivable: "Not derivable",
};

export function tearSheetStatusLabel(status: TearSheetAvailabilityStatus): string {
  return STATUS_LABELS[status];
}
