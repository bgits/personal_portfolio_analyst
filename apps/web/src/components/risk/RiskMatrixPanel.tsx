import { Maximize2 } from "lucide-react";
import { useCallback, useRef, useState } from "react";
import type { KeyboardEvent as ReactKeyboardEvent } from "react";
import { percent } from "../../lib/format";
import type { RiskMatrix, RiskSummary } from "../../types";
import { FullRiskMatrixDialog } from "./FullRiskMatrixDialog";
import {
  cellLabel,
  clamp,
  formatValue,
  heatStyle,
  maxAbsolute,
  measureLabel,
} from "./riskMatrixUtils";
import type { ActiveCell, MatrixMeasure } from "./riskMatrixUtils";
import { MatrixScrollArea } from "./MatrixScrollArea";

export function RiskMatrixPanel({
  risk,
  onLoadFullMatrix,
}: {
  risk: RiskSummary;
  onLoadFullMatrix?: () => Promise<RiskMatrix>;
}) {
  const matrix = risk.matrix;
  const [measure, setMeasure] = useState<MatrixMeasure>("correlation");
  const [activeCell, setActiveCell] = useState<ActiveCell>({ row: 0, column: 0 });
  const [fullMatrixOpen, setFullMatrixOpen] = useState(false);
  const [fullMatrix, setFullMatrix] = useState<RiskMatrix | null>(null);
  const [fullMatrixLoading, setFullMatrixLoading] = useState(false);
  const [fullMatrixError, setFullMatrixError] = useState<string | null>(null);
  const fullMatrixTriggerRef = useRef<HTMLButtonElement>(null);
  const closeFullMatrix = useCallback(() => {
    fullMatrixTriggerRef.current?.focus();
    setFullMatrixOpen(false);
  }, []);

  if (!matrix || matrix.symbols.length === 0) return null;

  const assetCount = Math.min(matrix.default_display_asset_count, matrix.symbols.length);
  const symbols = matrix.symbols.slice(0, assetCount);
  const values = matrix[measure]
    .slice(0, assetCount)
    .map((row) => row.slice(0, assetCount));
  const activeRowSymbol = symbols[activeCell.row] ?? symbols[0];
  const activeColumnSymbol = symbols[activeCell.column] ?? symbols[0];
  const activeValue = values[activeCell.row]?.[activeCell.column] ?? 0;
  const maxAbsoluteValue = maxAbsolute(values);
  const isTruncated = assetCount < matrix.total_modeled_assets;
  const isHistorical = risk.evidence.status === "historical_adjusted_returns";

  async function openFullMatrix() {
    if (!onLoadFullMatrix || fullMatrixLoading) return;
    setFullMatrixLoading(true);
    setFullMatrixError(null);
    try {
      const completeMatrix = await onLoadFullMatrix();
      if (completeMatrix.symbols.length !== completeMatrix.total_modeled_assets) {
        throw new Error("The complete matrix response did not include every modeled asset.");
      }
      setFullMatrix(completeMatrix);
      setFullMatrixOpen(true);
    } catch (error) {
      setFullMatrixError(error instanceof Error ? error.message : "Could not load the complete matrix");
    } finally {
      setFullMatrixLoading(false);
    }
  }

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
        <div className="risk-matrix-actions">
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
          {isTruncated && onLoadFullMatrix && (
            <button
              ref={fullMatrixTriggerRef}
              type="button"
              className="matrix-expand-button"
              disabled={fullMatrixLoading}
              onClick={() => void openFullMatrix()}
            >
              <Maximize2 size={15} aria-hidden="true" />
              {fullMatrixLoading
                ? `Loading all ${matrix.total_modeled_assets}…`
                : `Show all ${matrix.total_modeled_assets}`}
            </button>
          )}
          {fullMatrixError && <span className="matrix-expand-error" role="alert">{fullMatrixError}</span>}
        </div>
      </div>

      <div className="risk-matrix-context" id="risk-matrix-context">
        <div className="risk-matrix-scope">
          <span>Matrix display</span>
          <strong>Top {assetCount} of {matrix.total_modeled_assets} modeled assets</strong>
          <p>
            {percent.format(matrix.default_displayed_modeled_value_share)} of modeled capital represented here.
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

      <MatrixScrollArea
        className="risk-matrix-scroll"
        shellClassName="risk-matrix-scroll-area"
        scrollbarLabel="Compact matrix"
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
              {symbols.map((symbol) => <th scope="col" key={symbol}>{symbol}</th>)}
            </tr>
          </thead>
          <tbody>
            {symbols.map((rowSymbol, row) => (
              <tr key={rowSymbol}>
                <th scope="row">{rowSymbol}</th>
                {symbols.map((columnSymbol, column) => {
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
      </MatrixScrollArea>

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
            ? ` ${matrix.total_modeled_assets - assetCount} smaller modeled positions are omitted from this view but remain included in risk and optimizer calculations. Open the complete matrix to inspect every pair.`
            : " All modeled positions are included in this view."}
        </p>
      </div>
      {fullMatrixOpen && fullMatrix && (
        <FullRiskMatrixDialog
          matrix={fullMatrix}
          evidence={risk.evidence}
          measure={measure}
          onMeasureChange={setMeasure}
          onClose={closeFullMatrix}
        />
      )}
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

function cellId(row: number, column: number): string {
  return `risk-matrix-cell-${row}-${column}`;
}
