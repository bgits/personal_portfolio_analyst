import { ChevronRight } from "lucide-react";
import { currency, percent } from "../lib/format";
import type { HoldingMetric } from "../types";

export function HoldingsTable({
  holdings,
  onSelect,
}: {
  holdings: HoldingMetric[];
  onSelect: (holding: HoldingMetric) => void;
}) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Holding</th>
            <th>Type</th>
            <th className="number-cell">Market value</th>
            <th className="number-cell">Capital</th>
            <th className="number-cell">Modeled risk</th>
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
              <td>
                <span className="type-label">{holding.security_type}</span>
              </td>
              <td className="number-cell">{currency.format(holding.market_value)}</td>
              <td className="number-cell">{percent.format(holding.weight)}</td>
              <td className="number-cell">{holding.risk_contribution == null ? "—" : percent.format(holding.risk_contribution)}</td>
              <td className="open-cell">
                <ChevronRight size={16} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
