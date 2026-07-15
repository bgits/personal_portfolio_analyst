import { Search, X } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import type {
  FormEvent,
  KeyboardEvent as ReactKeyboardEvent,
  UIEvent as ReactUIEvent,
} from "react";
import { createPortal } from "react-dom";
import type { RiskEvidence, RiskMatrix } from "../../types";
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

const ROW_HEADER_WIDTH = 116;
const CELL_WIDTH = 72;
const HEADER_HEIGHT = 42;
const ROW_HEIGHT = 42;
const OVERSCAN = 3;
const FALLBACK_VIEWPORT_WIDTH = 900;
const FALLBACK_VIEWPORT_HEIGHT = 480;

interface ScrollWindow {
  left: number;
  top: number;
  width: number;
  height: number;
}

interface FullRiskMatrixDialogProps {
  matrix: RiskMatrix;
  evidence: RiskEvidence;
  measure: MatrixMeasure;
  onMeasureChange: (measure: MatrixMeasure) => void;
  onClose: () => void;
}

export function FullRiskMatrixDialog({
  matrix,
  evidence,
  measure,
  onMeasureChange,
  onClose,
}: FullRiskMatrixDialogProps) {
  const titleId = useId();
  const scopeId = useId();
  const searchListId = useId();
  const dialogRef = useRef<HTMLElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const viewportRef = useRef<HTMLDivElement>(null);
  const [activeCell, setActiveCell] = useState<ActiveCell>({ row: 0, column: 0 });
  const [query, setQuery] = useState("");
  const [searchError, setSearchError] = useState<string | null>(null);
  const [scrollWindow, setScrollWindow] = useState<ScrollWindow>({
    left: 0,
    top: 0,
    width: FALLBACK_VIEWPORT_WIDTH,
    height: FALLBACK_VIEWPORT_HEIGHT,
  });

  useEffect(() => {
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    searchRef.current?.focus();

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
        return;
      }
      if (event.key !== "Tab") return;
      const focusable = Array.from(
        dialogRef.current?.querySelectorAll<HTMLElement>(
          'button:not([disabled]), input:not([disabled]), [tabindex="0"]',
        ) ?? [],
      ).filter((element) => element.getAttribute("aria-hidden") !== "true");
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable.at(-1) ?? first;
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = previousOverflow;
    };
  }, [onClose]);

  useEffect(() => {
    const viewport = viewportRef.current;
    if (!viewport) return;
    function updateSize() {
      setScrollWindow((current) => ({
        ...current,
        width: viewport?.clientWidth || FALLBACK_VIEWPORT_WIDTH,
        height: viewport?.clientHeight || FALLBACK_VIEWPORT_HEIGHT,
      }));
    }
    updateSize();
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(updateSize);
    observer?.observe(viewport);
    window.addEventListener("resize", updateSize);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", updateSize);
    };
  }, []);

  if (matrix.symbols.length === 0) return null;

  const modeledSymbols = matrix.symbols;
  const assetCount = modeledSymbols.length;
  const values = matrix[measure];
  const maximum = maxAbsolute(values);
  const canvasWidth = ROW_HEADER_WIDTH + assetCount * CELL_WIDTH;
  const canvasHeight = HEADER_HEIGHT + assetCount * ROW_HEIGHT;
  const visibleRows = visibleRange(
    scrollWindow.top - HEADER_HEIGHT,
    scrollWindow.height,
    ROW_HEIGHT,
    assetCount,
  );
  const visibleColumns = visibleRange(
    scrollWindow.left - ROW_HEADER_WIDTH,
    scrollWindow.width,
    CELL_WIDTH,
    assetCount,
  );
  const activeRowSymbol = matrix.symbols[activeCell.row] ?? matrix.symbols[0];
  const activeColumnSymbol = matrix.symbols[activeCell.column] ?? matrix.symbols[0];
  const activeValue = values[activeCell.row]?.[activeCell.column] ?? 0;
  const isHistorical = evidence.status === "historical_adjusted_returns";

  function handleScroll(event: ReactUIEvent<HTMLDivElement>) {
    const viewport = event.currentTarget;
    setScrollWindow({
      left: viewport.scrollLeft,
      top: viewport.scrollTop,
      width: viewport.clientWidth || FALLBACK_VIEWPORT_WIDTH,
      height: viewport.clientHeight || FALLBACK_VIEWPORT_HEIGHT,
    });
  }

  function scrollToCell(row: number, column: number, center: boolean) {
    const viewport = viewportRef.current;
    const width = viewport?.clientWidth || scrollWindow.width;
    const height = viewport?.clientHeight || scrollWindow.height;
    const currentLeft = viewport?.scrollLeft ?? scrollWindow.left;
    const currentTop = viewport?.scrollTop ?? scrollWindow.top;
    const cellLeft = ROW_HEADER_WIDTH + column * CELL_WIDTH;
    const cellTop = HEADER_HEIGHT + row * ROW_HEIGHT;
    let left = currentLeft;
    let top = currentTop;
    if (center) {
      left = cellLeft - (width - CELL_WIDTH) / 2;
      top = cellTop - (height - ROW_HEIGHT) / 2;
    } else {
      if (cellLeft < currentLeft + ROW_HEADER_WIDTH) left = cellLeft - ROW_HEADER_WIDTH;
      else if (cellLeft + CELL_WIDTH > currentLeft + width) left = cellLeft + CELL_WIDTH - width;
      if (cellTop < currentTop + HEADER_HEIGHT) top = cellTop - HEADER_HEIGHT;
      else if (cellTop + ROW_HEIGHT > currentTop + height) top = cellTop + ROW_HEIGHT - height;
    }
    left = clamp(left, 0, Math.max(canvasWidth - width, 0));
    top = clamp(top, 0, Math.max(canvasHeight - height, 0));
    setScrollWindow((current) => ({ ...current, left, top }));
    if (viewport && typeof viewport.scrollTo === "function") {
      viewport.scrollTo({ left, top, behavior: "auto" });
    }
  }

  function selectCell(row: number, column: number, focus = false, center = false) {
    setActiveCell({ row, column });
    if (focus) {
      scrollToCell(row, column, center);
      window.requestAnimationFrame(() => {
        window.requestAnimationFrame(() => {
          document.getElementById(fullCellId(row, column))?.focus();
        });
      });
    }
  }

  function moveActiveCell(
    event: ReactKeyboardEvent<HTMLElement>,
    row: number,
    column: number,
  ) {
    let nextRow = row;
    let nextColumn = column;
    if (event.key === "ArrowUp") nextRow -= 1;
    else if (event.key === "ArrowDown") nextRow += 1;
    else if (event.key === "ArrowLeft") nextColumn -= 1;
    else if (event.key === "ArrowRight") nextColumn += 1;
    else if (event.key === "PageUp") nextRow -= 10;
    else if (event.key === "PageDown") nextRow += 10;
    else if (event.key === "Home") {
      nextRow = event.ctrlKey || event.metaKey ? 0 : row;
      nextColumn = 0;
    } else if (event.key === "End") {
      nextRow = event.ctrlKey || event.metaKey ? assetCount - 1 : row;
      nextColumn = assetCount - 1;
    } else return;
    event.preventDefault();
    selectCell(
      clamp(nextRow, 0, assetCount - 1),
      clamp(nextColumn, 0, assetCount - 1),
      true,
    );
  }

  function findTicker(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalized = query.trim().toUpperCase();
    const index = modeledSymbols.findIndex((symbol) => symbol.toUpperCase() === normalized);
    if (index < 0) {
      setSearchError("That ticker is not in the modeled matrix.");
      return;
    }
    setQuery(modeledSymbols[index]);
    setSearchError(null);
    selectCell(index, index, true, true);
  }

  const dialog = (
    <div
      className="dialog-backdrop full-matrix-backdrop"
      role="presentation"
      onMouseDown={(event) => event.target === event.currentTarget && onClose()}
    >
      <section
        ref={dialogRef}
        className="full-matrix-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={scopeId}
      >
        <header className="full-matrix-heading">
          <div>
            <span>Complete modeled universe</span>
            <h2 id={titleId}>{isHistorical ? "Historical" : "Proxy"} correlation & covariance</h2>
            <p id={scopeId}>
              {assetCount} modeled assets · {assetCount * assetCount} pair cells · virtualized for inspection
            </p>
          </div>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Close full matrix">
            <X size={19} aria-hidden="true" />
          </button>
        </header>

        <div className="full-matrix-toolbar">
          <div className="matrix-view-toggle" role="group" aria-label="Full matrix measure">
            <button
              type="button"
              aria-pressed={measure === "correlation"}
              onClick={() => onMeasureChange("correlation")}
            >
              Correlation
            </button>
            <button
              type="button"
              aria-pressed={measure === "covariance"}
              onClick={() => onMeasureChange("covariance")}
            >
              Covariance
            </button>
          </div>
          <form className="full-matrix-search" onSubmit={findTicker}>
            <label htmlFor={`${searchListId}-input`}>Find ticker</label>
            <div>
              <Search size={15} aria-hidden="true" />
              <input
                ref={searchRef}
                id={`${searchListId}-input`}
                list={searchListId}
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value);
                  setSearchError(null);
                }}
                placeholder="e.g. MA"
                autoComplete="off"
                aria-invalid={searchError ? "true" : "false"}
                aria-describedby={searchError ? `${searchListId}-error` : undefined}
              />
              <button type="submit">Go</button>
            </div>
            <datalist id={searchListId}>
              {matrix.symbols.map((symbol) => <option value={symbol} key={symbol} />)}
            </datalist>
            {searchError && <small id={`${searchListId}-error`} role="alert">{searchError}</small>}
          </form>
          <div className="full-matrix-readout" aria-live="polite">
            <span>Selected pair</span>
            <strong>{activeRowSymbol} × {activeColumnSymbol}</strong>
            <p>{measureLabel(measure)} · {formatValue(measure, activeValue)}</p>
          </div>
        </div>

        <MatrixScrollArea
          ref={viewportRef}
          className="full-matrix-viewport"
          shellClassName="full-matrix-scroll-area"
          scrollbarLabel="Complete matrix"
          role="grid"
          aria-label={`Complete ${isHistorical ? "historical" : "proxy"} ${measure} matrix`}
          aria-rowcount={assetCount + 1}
          aria-colcount={assetCount + 1}
          onScroll={handleScroll}
        >
          <div
            className="full-matrix-canvas"
            style={{ width: canvasWidth, height: canvasHeight }}
          >
            <div
              className="full-matrix-row full-matrix-row--header"
              role="row"
              aria-rowindex={1}
              style={{ top: scrollWindow.top, width: canvasWidth }}
            >
              <div
                className="full-matrix-header-cell full-matrix-header-cell--corner"
                role="columnheader"
                aria-colindex={1}
                style={{ left: scrollWindow.left, width: ROW_HEADER_WIDTH }}
              >
                Asset
              </div>
              {visibleColumns.map((column) => (
                <div
                  className="full-matrix-header-cell"
                  role="columnheader"
                  aria-colindex={column + 2}
                  key={matrix.symbols[column]}
                  style={{ left: ROW_HEADER_WIDTH + column * CELL_WIDTH, width: CELL_WIDTH }}
                  title={matrix.symbols[column]}
                >
                  {matrix.symbols[column]}
                </div>
              ))}
            </div>

            {visibleRows.map((row) => {
              const rowSymbol = matrix.symbols[row];
              return (
                <div
                  className="full-matrix-row"
                  role="row"
                  aria-rowindex={row + 2}
                  key={rowSymbol}
                  style={{
                    top: HEADER_HEIGHT + row * ROW_HEIGHT,
                    width: canvasWidth,
                  }}
                >
                  <div
                    className="full-matrix-row-header"
                    role="rowheader"
                    aria-colindex={1}
                    style={{ left: scrollWindow.left, width: ROW_HEADER_WIDTH }}
                    title={rowSymbol}
                  >
                    {rowSymbol}
                  </div>
                  {visibleColumns.map((column) => {
                    const columnSymbol = matrix.symbols[column];
                    const value = values[row]?.[column] ?? 0;
                    const isActive = row === activeCell.row && column === activeCell.column;
                    const label = cellLabel(measure, rowSymbol, columnSymbol, value);
                    return (
                      <button
                        id={fullCellId(row, column)}
                        type="button"
                        role="gridcell"
                        aria-colindex={column + 2}
                        aria-label={label}
                        className={isActive
                          ? "full-matrix-cell full-matrix-cell--active"
                          : "full-matrix-cell"}
                        key={columnSymbol}
                        tabIndex={isActive ? 0 : -1}
                        style={{
                          left: ROW_HEADER_WIDTH + column * CELL_WIDTH,
                          width: CELL_WIDTH,
                          ...heatStyle(value, measure, maximum),
                        }}
                        title={label}
                        onClick={() => selectCell(row, column)}
                        onFocus={() => setActiveCell({ row, column })}
                        onMouseEnter={() => setActiveCell({ row, column })}
                        onKeyDown={(event) => moveActiveCell(event, row, column)}
                      >
                        {formatValue(measure, value)}
                      </button>
                    );
                  })}
                </div>
              );
            })}
          </div>
        </MatrixScrollArea>

        <footer className="full-matrix-footer">
          <strong>
            {isHistorical
              ? `Tiingo adjusted daily returns · ${evidence.security_return_observations.toLocaleString()} exact shared observations`
              : "Proxy assumptions · no measured security-level co-movement"}
          </strong>
          <p>Arrow keys move one cell; Page Up and Page Down move ten rows; search jumps to a ticker's diagonal.</p>
        </footer>
      </section>
    </div>
  );

  return createPortal(dialog, document.body);
}

function visibleRange(
  scrollOffset: number,
  viewportSize: number,
  itemSize: number,
  itemCount: number,
): number[] {
  const start = clamp(Math.floor(Math.max(scrollOffset, 0) / itemSize) - OVERSCAN, 0, itemCount - 1);
  const end = clamp(
    Math.ceil((Math.max(scrollOffset, 0) + viewportSize) / itemSize) + OVERSCAN,
    0,
    itemCount - 1,
  );
  return Array.from({ length: end - start + 1 }, (_, index) => start + index);
}

function fullCellId(row: number, column: number): string {
  return `full-risk-matrix-cell-${row}-${column}`;
}
