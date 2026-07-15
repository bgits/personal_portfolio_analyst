import { ChevronRight, RefreshCcw } from "lucide-react";
import { percent } from "../../lib/format";
import type { HoldingMetric, RiskSummary } from "../../types";

export function RiskContributorTable({
  holdings,
  onSelect,
  risk,
  onRefreshHistory,
  historyRefreshBusy = false,
}: {
  holdings: HoldingMetric[];
  onSelect: (holding: HoldingMetric) => void;
  risk: RiskSummary;
  onRefreshHistory?: () => void;
  historyRefreshBusy?: boolean;
}) {
  const historicalExclusions = new Map(
    risk.evidence.exclusions.map(({ symbol, reason }) => [symbol, reason]),
  );
  const modeled = holdings
    .filter(
      (holding) =>
        holding.modeled_capital_share != null && holding.risk_contribution != null,
    )
    .slice()
    .sort((left, right) => (right.risk_contribution ?? 0) - (left.risk_contribution ?? 0));
  const excluded = holdings.filter(
    (holding) =>
      holding.modeled_capital_share == null || holding.risk_contribution == null,
  );
  const canRefreshHistory = risk.evidence.exclusions.some(
    ({ reason }) => !reason.startsWith("Cash has no governed"),
  );

  return (
    <>
      <div
        className="table-scroll risk-contributor-scroll"
        role="region"
        aria-label="Scrollable modeled position comparison"
        tabIndex={0}
      >
        <table className="risk-contributor-table" aria-label="Modeled capital and risk contribution by position">
          <thead>
            <tr>
              <th>Position</th>
              <th className="number-cell">Modeled capital</th>
              <th className="number-cell">Modeled risk</th>
              <th className="number-cell">Risk − capital</th>
              <th className="number-cell">Annualized volatility</th>
              <th className="number-cell">Weighted average correlation</th>
              <th aria-label="Open explanation" />
            </tr>
          </thead>
          <tbody>
            {modeled.map((holding) => (
              <tr
                key={holding.symbol}
                onClick={() => onSelect(holding)}
              >
                <th scope="row">
                  <button
                    className="risk-position-button"
                    type="button"
                    onClick={(event) => {
                      event.stopPropagation();
                      onSelect(holding);
                    }}
                  >
                    <strong>{holding.symbol}</strong>
                    <span>{holding.name}</span>
                  </button>
                </th>
                <td className="number-cell">{percent.format(holding.modeled_capital_share ?? 0)}</td>
                <td className="number-cell"><strong>{percent.format(holding.risk_contribution ?? 0)}</strong></td>
                <td className={`number-cell ${gapClass(holding.risk_share_delta)}`}>
                  {holding.risk_share_delta == null ? "—" : formatPercentagePointGap(holding.risk_share_delta)}
                </td>
                <td className="number-cell">{holding.volatility == null ? "—" : percent.format(holding.volatility)}</td>
                <td className="number-cell">
                  {holding.weighted_average_correlation == null
                    ? "—"
                    : percent.format(holding.weighted_average_correlation)}
                </td>
                <td className="open-cell"><ChevronRight size={16} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {excluded.length > 0 && (
        <section className="risk-exclusions" aria-labelledby="risk-exclusions-heading">
          <div className="risk-exclusions__heading">
            <span>Outside the model</span>
            <h3 id="risk-exclusions-heading">{excluded.length} excluded {excluded.length === 1 ? "position" : "positions"}</h3>
            {canRefreshHistory && onRefreshHistory && (
              <button
                type="button"
                className={historyRefreshBusy ? "secondary-button risk-history-refresh risk-history-refresh--busy" : "secondary-button risk-history-refresh"}
                onClick={onRefreshHistory}
                disabled={historyRefreshBusy}
              >
                <RefreshCcw size={15} />
                {historyRefreshBusy ? "Fetching history…" : "Fetch missing history"}
              </button>
            )}
          </div>
          <div className="risk-exclusion-list">
            {excluded.map((holding) => (
              <button type="button" key={holding.symbol} onClick={() => onSelect(holding)}>
                <span><strong>{holding.symbol}</strong>{holding.name}</span>
                <small>{holding.exclusion_reason ?? historicalExclusions.get(holding.symbol) ?? "This position is not eligible for the current risk model."}</small>
                <ChevronRight size={15} />
              </button>
            ))}
          </div>
        </section>
      )}
    </>
  );
}

function gapClass(value: number | null): string {
  if (value == null || Math.abs(value) < 0.0005) return "risk-gap--neutral";
  return value > 0 ? "risk-gap--elevated" : "risk-gap--lower";
}

function formatPercentagePointGap(value: number): string {
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}${Math.abs(value * 100).toFixed(1)} pp`;
}
