import type { CSSProperties } from "react";
import { percent } from "../../lib/format";

export type MatrixMeasure = "correlation" | "covariance";
export type ActiveCell = { row: number; column: number };

export function heatStyle(
  value: number,
  measure: MatrixMeasure,
  maxAbsoluteValue: number,
): CSSProperties {
  const rawIntensity = measure === "correlation"
    ? Math.min(Math.abs(value), 1)
    : Math.min(Math.abs(value) / Math.max(maxAbsoluteValue, Number.EPSILON), 1);
  const intensity = measure === "covariance" ? Math.sqrt(rawIntensity) : rawIntensity;
  if (intensity < 0.000001) {
    return { backgroundColor: "var(--surface)", color: "var(--muted)" };
  }
  const alpha = 0.1 + intensity * 0.82;
  return {
    backgroundColor: value < 0
      ? `rgb(156 63 59 / ${alpha})`
      : `rgb(13 118 110 / ${alpha})`,
    color: intensity >= 0.68 ? "#ffffff" : "var(--ink)",
  };
}

export function maxAbsolute(values: number[][]): number {
  return values.reduce(
    (maximum, row) => row.reduce(
      (rowMaximum, value) => Math.max(rowMaximum, Math.abs(value)),
      maximum,
    ),
    0,
  );
}

export function cellLabel(
  measure: MatrixMeasure,
  rowSymbol: string,
  columnSymbol: string,
  value: number,
): string {
  const pair = rowSymbol === columnSymbol
    ? `${rowSymbol} with itself`
    : `${rowSymbol} and ${columnSymbol}`;
  return `${pair}: ${measureLabel(measure).toLowerCase()} ${formatValue(measure, value)}`;
}

export function measureLabel(measure: MatrixMeasure): string {
  return measure === "correlation" ? "Correlation" : "Annual decimal-return covariance";
}

export function formatValue(measure: MatrixMeasure, value: number): string {
  return measure === "correlation" ? percent.format(value) : value.toFixed(4);
}

export function clamp(value: number, minimum: number, maximum: number): number {
  return Math.min(Math.max(value, minimum), maximum);
}
