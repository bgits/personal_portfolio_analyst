import { X } from "lucide-react";
import { currency, currencyPrecise, percent, shortDate } from "../lib/format";
import type { HoldingMetric } from "../types";

export function PositionInspector({ holding, onClose }: { holding: HoldingMetric | null; onClose: () => void }) {
  return (
    <div className={holding ? "inspector-backdrop inspector-backdrop--open" : "inspector-backdrop"} onMouseDown={onClose}>
      <aside className={holding ? "inspector inspector--open" : "inspector"} onMouseDown={(event) => event.stopPropagation()} aria-hidden={!holding}>
        {holding && (
          <>
            <div className="inspector-heading">
              <div>
                <span>{holding.security_type}</span>
                <h2>{holding.symbol}</h2>
                <p>{holding.name}</p>
              </div>
              <button className="icon-button" onClick={onClose} aria-label="Close holding details">
                <X size={19} />
              </button>
            </div>
            <div className="inspector-value">
              <span>Market value</span>
              <strong>{currency.format(holding.market_value)}</strong>
              <small>{percent.format(holding.weight)} of account</small>
            </div>
            <dl className="detail-list">
              <div><dt>Quantity</dt><dd>{holding.quantity.toLocaleString()}</dd></div>
              <div><dt>Snapshot price</dt><dd>{holding.price == null ? "—" : currencyPrecise.format(holding.price)}</dd></div>
              <div><dt>Cost basis</dt><dd>{holding.cost_basis == null ? "Unknown" : currency.format(holding.cost_basis)}</dd></div>
              <div><dt>Modeled volatility</dt><dd>{holding.volatility == null ? "—" : percent.format(holding.volatility)}</dd></div>
              <div><dt>Risk contribution</dt><dd>{holding.risk_contribution == null ? "—" : percent.format(holding.risk_contribution)}</dd></div>
              <div><dt>Price date</dt><dd>{holding.price_as_of ? shortDate(holding.price_as_of) : "Not supplied"}</dd></div>
            </dl>
            <div className="method-note">
              <strong>{holding.supported ? "Included in proxy risk" : "Excluded from model"}</strong>
              <p>{holding.exclusion_reason ?? "Risk is based on type-level priors, not historical security returns."}</p>
            </div>
          </>
        )}
      </aside>
    </div>
  );
}
