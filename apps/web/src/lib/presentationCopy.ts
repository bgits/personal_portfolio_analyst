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
