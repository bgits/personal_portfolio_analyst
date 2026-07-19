import { X } from "lucide-react";
import { useEffect, useId, useRef } from "react";
import { currency, currencyPrecise, percent, shortDate } from "../lib/format";
import { investorEvidenceCopy } from "../lib/presentationCopy";
import type { HoldingMetric, RiskSummary } from "../types";

export function PositionInspector({ holding, onClose, risk }: { holding: HoldingMetric | null; onClose: () => void; risk?: RiskSummary }) {
  const headingId = useId();
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);
  const wasOpenRef = useRef(false);

  useEffect(() => {
    if (holding && !wasOpenRef.current) {
      previousFocusRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      wasOpenRef.current = true;
      closeButtonRef.current?.focus();
    } else if (!holding && wasOpenRef.current) {
      wasOpenRef.current = false;
      previousFocusRef.current?.focus();
      previousFocusRef.current = null;
    }
  }, [holding]);

  useEffect(() => {
    if (!holding) return;
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      } else if (event.key === "Tab") {
        event.preventDefault();
        closeButtonRef.current?.focus();
      }
    }
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [holding, onClose]);

  const isHistorical = risk?.evidence.status === "historical_adjusted_returns";
  const historicalExclusion = holding
    ? risk?.evidence.exclusions.find(({ symbol }) => symbol === holding.symbol)?.reason
    : undefined;
  const explanation = holding ? riskExplanation(holding, isHistorical) : null;
  const isModeled = Boolean(
    holding && holding.modeled_capital_share != null && holding.risk_contribution != null,
  );

  return (
    <div
      className={holding ? "inspector-backdrop inspector-backdrop--open" : "inspector-backdrop"}
      onMouseDown={(event) => event.target === event.currentTarget && onClose()}
    >
      <aside
        className={holding ? "inspector inspector--open" : "inspector"}
        role={holding ? "dialog" : undefined}
        aria-modal={holding ? "true" : undefined}
        aria-labelledby={holding ? headingId : undefined}
        aria-hidden={!holding}
      >
        {holding && (
          <>
            <div className="inspector-heading">
              <div>
                <span>{holding.security_type}</span>
                <h2 id={headingId}>{holding.symbol}</h2>
                <p>{holding.name}</p>
              </div>
              <button ref={closeButtonRef} className="icon-button" onClick={onClose} aria-label="Close holding details">
                <X size={19} />
              </button>
            </div>
            <div className="inspector-value">
              <span>Market value</span>
              <strong>{currency.format(holding.market_value)}</strong>
              <small>{percent.format(holding.weight)} of total positive portfolio value</small>
            </div>
            {explanation && (
              <section className="inspector-explanation" aria-label="Risk explanation">
                <span>Why it ranks here</span>
                <p>{explanation}</p>
              </section>
            )}
            <dl className="detail-list">
              <div><dt>Quantity</dt><dd>{holding.quantity.toLocaleString()}</dd></div>
              <div><dt>Snapshot price</dt><dd>{holding.price == null ? "—" : currencyPrecise.format(holding.price)}</dd></div>
              <div><dt>Cost basis</dt><dd>{holding.cost_basis == null ? "Unknown" : currency.format(holding.cost_basis)}</dd></div>
              <div><dt>Positive-value portfolio share</dt><dd>{percent.format(holding.weight)}</dd></div>
              <div><dt>Modeled capital share</dt><dd>{holding.modeled_capital_share == null ? "—" : percent.format(holding.modeled_capital_share)}</dd></div>
              <div><dt>Modeled risk share</dt><dd>{holding.risk_contribution == null ? "—" : percent.format(holding.risk_contribution)}</dd></div>
              <div><dt>Risk − capital gap</dt><dd>{holding.risk_share_delta == null ? "—" : formatPercentagePointGap(holding.risk_share_delta)}</dd></div>
              <div><dt>{isHistorical ? "Annualized volatility" : "Annual volatility prior"}</dt><dd>{holding.volatility == null ? "—" : percent.format(holding.volatility)}</dd></div>
              <div><dt>{isHistorical ? "Average historical correlation" : "Average assumed correlation"}</dt><dd>{holding.weighted_average_correlation == null ? "—" : percent.format(holding.weighted_average_correlation)}</dd></div>
              <div><dt>Price date</dt><dd>{holding.price_as_of ? shortDate(holding.price_as_of) : "Not supplied"}</dd></div>
            </dl>
            <div className="method-note">
              <strong>{isModeled ? (isHistorical ? "Based on daily market prices" : "Based on asset-type assumptions") : "Excluded from model"}</strong>
              <p>{investorEvidenceCopy(holding.exclusion_reason ?? historicalExclusion ?? (isModeled
                ? isHistorical
                  ? "Volatility and correlation come from the shared adjusted-return matrix shown on Risk."
                  : "Volatility and correlation are type-level assumptions. They are not measured from this security's return history."
                : "This position is not part of the modeled positive-value holdings set."))}</p>
            </div>
          </>
        )}
      </aside>
    </div>
  );
}

function riskExplanation(holding: HoldingMetric, isHistorical = false): string | null {
  if (
    !holding.supported ||
    holding.risk_contribution == null ||
    holding.modeled_capital_share == null ||
    holding.volatility == null
  ) return null;

  const correlation = holding.weighted_average_correlation == null
    ? ""
    : ` and ${percent.format(holding.weighted_average_correlation)} weighted average ${isHistorical ? "historical" : "assumed"} correlation with the rest`;
  const gap = holding.risk_share_delta == null
    ? ""
    : ` Its modeled risk share is ${formatPercentagePointGapWords(holding.risk_share_delta)} its modeled capital share.`;
  return `Within this ${isHistorical ? "historical model" : "proxy"}, ${holding.symbol} contributes ${percent.format(holding.risk_contribution)} of modeled variance. It represents ${percent.format(holding.modeled_capital_share)} of modeled capital (${percent.format(holding.weight)} of total positive portfolio value) and uses ${percent.format(holding.volatility)} ${isHistorical ? "annualized volatility" : "annual volatility prior"}${correlation}.${gap}`;
}

function formatPercentagePointGap(value: number): string {
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}${Math.abs(value * 100).toFixed(1)} pp`;
}

function formatPercentagePointGapWords(value: number): string {
  if (Math.abs(value) < 0.0005) return "in line with";
  return `${Math.abs(value * 100).toFixed(1)} percentage points ${value > 0 ? "above" : "below"}`;
}
