export const currency = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});

export const currencyPrecise = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 2,
});

export const percent = new Intl.NumberFormat("en-US", {
  style: "percent",
  maximumFractionDigits: 1,
});

export const signedPercent = new Intl.NumberFormat("en-US", {
  style: "percent",
  maximumFractionDigits: 1,
  signDisplay: "always",
});

export const ratio = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 2,
});

export const wholeNumber = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 0,
});

export const compactNumber = new Intl.NumberFormat("en-US", {
  notation: "compact",
  maximumFractionDigits: 1,
});

export function shortDate(value: string): string {
  return new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric" }).format(
    new Date(`${value}T12:00:00`),
  );
}

export function shortDateTime(value: string): string {
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(value));
}

export function monthName(month: number): string {
  return new Intl.DateTimeFormat("en-US", { month: "short" }).format(
    new Date(2024, month - 1, 1, 12),
  );
}

export function formatDays(value: number): string {
  const rounded = Math.round(value);
  return `${wholeNumber.format(rounded)} ${rounded === 1 ? "day" : "days"}`;
}

export function formatTearSheetValue(
  value: number | null,
  format: "percent" | "ratio" | "count" | "days",
): string {
  if (value == null || !Number.isFinite(value)) return "Not available";
  const zeroThreshold = format === "percent" ? 0.0005 : format === "ratio" ? 0.005 : 0.5;
  const displayValue = Math.abs(value) < zeroThreshold ? 0 : value;
  if (format === "percent") return percent.format(displayValue);
  if (format === "ratio") return ratio.format(displayValue);
  if (format === "days") return formatDays(displayValue);
  return wholeNumber.format(displayValue);
}
