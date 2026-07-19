import type { Capability, RiskEvidence } from "../types";

const MARKET_DATA_VENDOR = /\btiingo\b/i;

export function hideMarketDataVendor(value: string): string {
  return value
    .replace(new RegExp(MARKET_DATA_VENDOR.source, "gi"), "")
    .replace(/\s+from\s+([.!?])/gi, "$1")
    .replace(/\s+([,.;:])/g, "$1")
    .replace(/\s{2,}/g, " ")
    .trim();
}

export function publicSourceVersion(value: string): string {
  return value.toLowerCase().includes("tiingo") ? "Public market data" : value;
}

export function investorEvidenceCopy(value: string): string {
  return hideMarketDataVendor(value)
    .replace(
      /\bA complete cash-flow-reviewed daily return series is required\b/gi,
      "Complete daily portfolio values and cash flows are required",
    )
    .replace(
      /Cash has no governed (?:end-of-day|EOD) return(?:-series| series)(?: contract)?\.?/gi,
      "Cash is excluded because this app does not have daily return history for it.",
    )
    .replace(
      /No governed adjusted-close history is available\.?/gi,
      "No daily market-price history is available.",
    )
    .replace(
      /\ba complete cash-flow-reviewed daily return series\b/gi,
      "complete daily portfolio values and cash flows",
    )
    .replace(
      /\bcash-flow-reviewed daily valuation returns\b/gi,
      "daily returns calculated from portfolio values and cash flows",
    )
    .replace(
      /\breviewed daily evidence\b/gi,
      "complete daily portfolio values and cash flows",
    )
    .replace(/\breviewed daily return series\b/gi, "complete daily portfolio return history")
    .replace(/\breviewed daily history\b/gi, "daily portfolio history")
    .replace(/\bcomplete reviewed daily returns\b/gi, "complete daily portfolio returns")
    .replace(/\bgoverned factor evidence provider\b/gi, "supported factor data source")
    .replace(/\bgoverned destination profile\b/gi, "supported destination profile")
    .replace(/\bV1 proxy-risk coverage\b/gi, "risk-model support");
}

export function riskBasisLabel(status: RiskEvidence["status"]): string {
  if (status === "historical_adjusted_returns") return "Uses daily market prices";
  if (status === "assumption_based_proxy") return "Uses asset-type assumptions";
  return "Risk inputs unavailable";
}

export function riskModelLabel(status: RiskEvidence["status"]): string {
  if (status === "historical_adjusted_returns") return "Historical price-based risk";
  if (status === "assumption_based_proxy") return "Asset-type risk estimate";
  return "Risk model unavailable";
}

export interface PresentedCapability {
  label: string;
  status: string;
  detail: string;
}

export function presentCapability(capability: Capability): PresentedCapability {
  const fallback = {
    label: capability.label,
    status: investorEvidenceCopy(capability.status),
    detail: investorEvidenceCopy(capability.detail),
  };

  switch (capability.key) {
    case "snapshot":
      return {
        label: "Portfolio snapshot",
        status: "Available",
        detail: "Allocation and concentration are based on this imported holdings snapshot.",
      };
    case "risk":
      return {
        label: "Risk analysis",
        status: capability.available
          ? capability.label === "Historical risk"
            ? "Available · based on daily market prices"
            : "Available · based on asset-type assumptions"
          : "Unavailable",
        detail: investorEvidenceCopy(capability.detail),
      };
    case "factors":
      return {
        label: "Style analysis",
        status: factorCapabilityStatus(capability.status, capability.available),
        detail: investorEvidenceCopy(capability.detail),
      };
    case "performance":
      if (/modified dietz/i.test(capability.status)) {
        return {
          label: "Performance",
          status: "Estimated",
          detail: "Exact cash-flow timing was unavailable, so cash flows are assumed to occur halfway through each period. This is not an exact time-weighted return.",
        };
      }
      return {
        label: "Performance",
        status: capability.available ? "Available" : "Unavailable",
        detail: investorEvidenceCopy(capability.detail),
      };
    case "daily_returns":
      if (/modified dietz/i.test(capability.status)) {
        return {
          label: "Daily performance history",
          status: "Estimated",
          detail: "Returns use portfolio values and cash flows. Exact cash-flow timing is estimated on affected dates, so those intervals are not exact time-weighted returns.",
        };
      }
      return {
        label: "Daily performance history",
        status: capability.available ? "Available" : "Needs daily account history",
        detail: investorEvidenceCopy(capability.detail),
      };
    case "tear_sheet":
      return {
        label: "Performance report",
        status: capability.available ? "Available" : "Needs daily account history",
        detail: investorEvidenceCopy(capability.detail),
      };
    case "benchmark":
      return {
        label: "Benchmark comparison",
        status: capability.available ? capability.status : "Unavailable",
        detail: investorEvidenceCopy(capability.detail),
      };
    case "tax":
      return {
        label: "Tax-aware analysis",
        status: "Unavailable",
        detail: "Add purchase date, quantity, and cost basis for each tax lot to analyze a tax-aware transition.",
      };
    default:
      return fallback;
  }
}

function factorCapabilityStatus(status: string, available: boolean): string {
  const covered = status.match(/^(\d+(?:\.\d+)?)% covered$/i);
  if (available && covered) return `Available · ${covered[1]}% of portfolio covered`;
  if (available) return "Available";
  const unavailableStatuses: Record<string, string> = {
    "Needs factor profile": "Needs holdings-level style data",
    "Incomplete coverage": "More holdings data required",
    "Evidence stale": "Data needs refreshing",
    "Long-only scope": "Unavailable for this portfolio scope",
  };
  return unavailableStatuses[status] ?? investorEvidenceCopy(status);
}
