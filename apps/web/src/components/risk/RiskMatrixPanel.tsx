import { useState } from "react";
import type { CSSProperties, KeyboardEvent as ReactKeyboardEvent } from "react";
import { percent } from "../../lib/format";
import type { RiskSummary } from "../../types";

type MatrixMeasure = "correlation" | "covariance";
type ActiveCell = { row: number; column: number };

export function RiskMatrixPanel({ risk }: { risk: RiskSummary }) {
  const matrix = risk.matrix;
  const [measure, setMeasure] = useState<MatrixMeasure>("correlation");
  const [activeCell, setActiveCell] = useState<ActiveCell>({ row: 0, column: 0 });

  if (!matrix || matrix.symbols.length === 0) return null;

  const assetCount = matrix.symbols.length;
  const values = matrix[measure];
  const activeRowSymbol = matrix.symbols[activeCell.row] ?? matrix.symbols[0];
  const activeColumnSymbol = matrix.symbols[activeCell.column] ?? matrix.symbols[0];
  const activeValue = values[activeCell.row]?.[activeCell.column] ?? 0;
  const maxAbsoluteValue = maxAbsolute(values);
  const isTruncated = matrix.symbols.length < matrix.total_modeled_assets;
  const isHistorical = risk.evidence.status === "historical_adjusted_returns";

  function moveActiveCell(
    event: ReactKeyboardEvent<HTMLTableCellElement>,
    row: number,
    column: number,
  ) {
    const movement: Record<string, [number, number]> = {
      ArrowUp: [-1, 0],
      ArrowDown: [1, 0],
      ArrowLeft: [0, -1],
      ArrowRight: [0, 1],
      Home: [0, -column],
      End: [0, assetCount - 1 - column],
    };
    const delta = movement[event.key];
    if (!delta) return;
    event.preventDefault();
    const nextRow = clamp(row + delta[0], 0, assetCount - 1);
    const nextColumn = clamp(column + delta[1], 0, assetCount - 1);
    setActiveCell({ row: nextRow, column: nextColumn });
    document.getElementById(cellId(nextRow, nextColumn))?.focus();
  }

  return (
    <section className="risk-matrix-section" aria-labelledby="risk-matrix-heading">
      <div className="risk-matrix-header">
        <div className="section-heading risk-section-heading">
          <div>
            <span>Asset relationships</span>
            <h2 id="risk-matrix-heading">{isHistorical ? "Historical" : "Proxy"} correlation & covariance matrix</h2>
            <p>Inspect the pair inputs that feed modeled risk and every optimizer result.</p>
          </div>
        </div>
        <div className="matrix-view-toggle" role="group" aria-label="Matrix measure">
          <button
            type="button"
            aria-pressed={measure === "correlation"}
            onClick={() => setMeasure("correlation")}
          >
            Correlation
          </button>
          <button
            type="button"
            aria-pressed={measure === "covariance"}
            onClick={() => setMeasure("covariance")}
          >
            Covariance
          </button>
        </div>
      </div>

      <div className="risk-matrix-context" id="risk-matrix-context">
        <div className="risk-matrix-scope">
          <span>Matrix display</span>
          <strong>Top {matrix.symbols.length} of {matrix.total_modeled_assets} modeled assets</strong>
          <p>
            {percent.format(matrix.displayed_modeled_value_share)} of modeled capital represented here.
            {" "}All {matrix.total_modeled_assets} remain in calculations.
          </p>
        </div>
        <MatrixLegend measure={measure} maxAbsoluteValue={maxAbsoluteValue} />
        <div className="risk-matrix-readout" aria-live="polite">
          <span>Selected pair</span>
          <strong>{activeRowSymbol} × {activeColumnSymbol}</strong>
          <p>{measureLabel(measure)} · {formatValue(measure, activeValue)}</p>
        </div>
      </div>

      <div
        className="risk-matrix-scroll"
        role="region"
        aria-label={`Scrollable ${measure} matrix`}
      >
        <table
          className="risk-matrix-table"
          aria-label={`${isHistorical ? "Historical" : "Proxy"} ${measure} by modeled asset`}
          aria-describedby="risk-matrix-context risk-matrix-evidence"
        >
          <caption className="sr-only">
            {measure === "correlation"
              ? `${isHistorical ? "Historical adjusted-return" : "Assumption-based"} correlation percentages for each pair of modeled assets.`
              : `${isHistorical ? "Historical adjusted-return" : "Assumption-based"} annual decimal-return covariance for each pair of modeled assets.`}
          </caption>
          <thead>
            <tr>
              <th scope="col">Asset</th>
              {matrix.symbols.map((symbol) => <th scope="col" key={symbol}>{symbol}</th>)}
            </tr>
          </thead>
          <tbody>
            {matrix.symbols.map((rowSymbol, row) => (
              <tr key={rowSymbol}>
                <th scope="row">{rowSymbol}</th>
                {matrix.symbols.map((columnSymbol, column) => {
                  const value = values[row]?.[column] ?? 0;
                  const isActive = row === activeCell.row && column === activeCell.column;
                  const label = cellLabel(measure, rowSymbol, columnSymbol, value);
                  return (
                    <td
                      id={cellId(row, column)}
                      key={columnSymbol}
                      tabIndex={isActive ? 0 : -1}
                      className={isActive ? "risk-matrix-cell risk-matrix-cell--active" : "risk-matrix-cell"}
                      style={heatStyle(value, measure, maxAbsoluteValue)}
                      title={label}
                      aria-label={label}
                      onFocus={() => setActiveCell({ row, column })}
                      onMouseEnter={() => setActiveCell({ row, column })}
                      onClick={() => setActiveCell({ row, column })}
                      onKeyDown={(event) => moveActiveCell(event, row, column)}
                    >
                      {formatValue(measure, value)}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="risk-matrix-evidence" id="risk-matrix-evidence">
        <strong>
          {isHistorical
            ? `Tiingo adjusted daily returns · ${risk.evidence.security_return_observations.toLocaleString()} exact shared observations`
            : `Proxy assumptions · ${risk.evidence.security_return_observations.toLocaleString()} historical security-return observations`}
        </strong>
        <p>
          {isHistorical
            ? `Ledoit-Wolf shrinkage${risk.evidence.shrinkage == null ? "" : ` (${percent.format(risk.evidence.shrinkage)})`} over ${risk.evidence.start_date ?? "the available window"} to ${risk.evidence.end_date ?? "the snapshot"}; covariance is annualized by ${risk.evidence.annualization_periods ?? 252} return periods.`
            : "Values use the model's type-level volatility priors and constant-correlation rules, not measured company-specific co-movement."}
          {isTruncated
            ? ` ${matrix.total_modeled_assets - matrix.symbols.length} smaller modeled positions are omitted from this view but remain included in risk and optimizer calculations.`
            : " All modeled positions are included in this view."}
        </p>
      </div>
    </section>
  );
}

function MatrixLegend({
  measure,
  maxAbsoluteValue,
}: {
  measure: MatrixMeasure;
  maxAbsoluteValue: number;
}) {
  const endpoint = measure === "correlation"
    ? "100%"
    : Math.max(maxAbsoluteValue, 0).toFixed(4);
  return (
    <div className="risk-matrix-legend" aria-label={`${measureLabel(measure)} color scale from negative through zero to positive`}>
      <span>{measure === "correlation" ? "Correlation scale" : "Covariance scale"}</span>
      <div className="risk-matrix-legend__bar" aria-hidden="true" />
      <div className="risk-matrix-legend__labels">
        <small>−{endpoint}</small>
        <small>0</small>
        <small>+{endpoint}</small>
      </div>
    </div>
  );
}

function heatStyle(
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

function maxAbsolute(values: number[][]): number {
  return values.reduce(
    (maximum, row) => row.reduce(
      (rowMaximum, value) => Math.max(rowMaximum, Math.abs(value)),
      maximum,
    ),
    0,
  );
}

function cellLabel(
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

function measureLabel(measure: MatrixMeasure): string {
  return measure === "correlation" ? "Correlation" : "Annual decimal-return covariance";
}

function formatValue(measure: MatrixMeasure, value: number): string {
  return measure === "correlation" ? percent.format(value) : value.toFixed(4);
}

function cellId(row: number, column: number): string {
  return `risk-matrix-cell-${row}-${column}`;
}

function clamp(value: number, minimum: number, maximum: number): number {
  return Math.min(Math.max(value, minimum), maximum);
}
