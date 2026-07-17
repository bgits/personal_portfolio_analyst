import { ChevronRight } from "lucide-react";
import { useState } from "react";
import { currency, percent } from "../lib/format";
import {
  getHoldingColumns,
  HOLDING_COLUMN_KEYS,
  setHoldingColumns,
  type HoldingColumnKey,
} from "../lib/workspacePreferences";
import type { HoldingMetric } from "../types";

const COLUMN_LABELS: Record<HoldingColumnKey, string> = {
  type: "Type",
  "market-value": "Market value",
  capital: "Capital",
  "modeled-risk": "Modeled risk",
};

export function HoldingsTable({
  holdings,
  onSelect,
  portfolioId,
}: {
  holdings: HoldingMetric[];
  onSelect: (holding: HoldingMetric) => void;
  portfolioId: string;
}) {
  const [columns, setColumns] = useState<HoldingColumnKey[]>(() => getHoldingColumns(portfolioId));
  const visible = new Set(columns);

  function toggleColumn(column: HoldingColumnKey) {
    const next = visible.has(column)
      ? columns.filter((item) => item !== column)
      : HOLDING_COLUMN_KEYS.filter((item) => item === column || visible.has(item));
    setColumns(next);
    setHoldingColumns(portfolioId, next);
  }

  return (
    <div className="holdings-table-workspace">
      <details className="table-column-picker">
        <summary>Choose columns</summary>
        <div aria-label="Visible holdings table columns">
          {HOLDING_COLUMN_KEYS.map((column) => (
            <label key={column}>
              <input
                type="checkbox"
                checked={visible.has(column)}
                onChange={() => toggleColumn(column)}
              />
              <span>{COLUMN_LABELS[column]}</span>
            </label>
          ))}
        </div>
        <p>Holding identity and detail access always remain visible.</p>
      </details>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Holding</th>
              {visible.has("type") && <th>Type</th>}
              {visible.has("market-value") && <th className="number-cell">Market value</th>}
              {visible.has("capital") && <th className="number-cell">Capital</th>}
              {visible.has("modeled-risk") && <th className="number-cell">Modeled risk</th>}
              <th aria-label="Open details" />
            </tr>
          </thead>
          <tbody>
            {holdings.map((holding) => (
              <tr key={holding.symbol} onClick={() => onSelect(holding)} tabIndex={0} onKeyDown={(event) => event.key === "Enter" && onSelect(holding)}>
                <td>
                  <strong>{holding.symbol}</strong>
                  <span>{holding.name}</span>
                </td>
                {visible.has("type") && <td><span className="type-label">{holding.security_type}</span></td>}
                {visible.has("market-value") && <td className="number-cell">{currency.format(holding.market_value)}</td>}
                {visible.has("capital") && <td className="number-cell">{percent.format(holding.weight)}</td>}
                {visible.has("modeled-risk") && <td className="number-cell">{holding.risk_contribution == null ? "—" : percent.format(holding.risk_contribution)}</td>}
                <td className="open-cell"><ChevronRight size={16} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
