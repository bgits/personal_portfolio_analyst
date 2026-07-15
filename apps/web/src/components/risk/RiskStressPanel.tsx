import { CircleAlert } from "lucide-react";
import { useState } from "react";
import { currency, percent, signedPercent } from "../../lib/format";
import type { RiskStressScenario } from "../../types";

export function RiskStressPanel({ scenarios, coverage }: { scenarios: RiskStressScenario[]; coverage: number }) {
  const [selectedKey, setSelectedKey] = useState(scenarios[0]?.key ?? "");
  const selected = scenarios.find((scenario) => scenario.key === selectedKey) ?? scenarios[0];

  return (
    <section className="risk-stress-section" aria-labelledby="risk-stress-heading">
      <div className="section-heading risk-section-heading">
        <div>
          <span>Snapshot stress</span>
          <h2 id="risk-stress-heading">See what a fixed shock would change</h2>
          <p>Choose a backend-calculated scenario. Values are held constant except for the named shock.</p>
        </div>
      </div>
      {selected ? (
        <div className="risk-stress-layout">
          <div className="stress-selector" aria-label="Deterministic stress scenario">
            {scenarios.map((scenario) => (
              <button
                type="button"
                key={scenario.key}
                className={scenario.key === selected.key ? "active" : ""}
                aria-pressed={scenario.key === selected.key}
                onClick={() => setSelectedKey(scenario.key)}
              >
                <span>{scenario.label}</span>
                <small>{signedPercent.format(scenario.shock)} shock</small>
              </button>
            ))}
          </div>
          <article className="stress-result" aria-live="polite" aria-labelledby="stress-result-heading">
            <div className="stress-result__heading">
              <div>
                <span>Selected scenario</span>
                <h3 id="stress-result-heading">{selected.label}</h3>
              </div>
              <strong>{signedPercent.format(selected.portfolio_impact)}</strong>
            </div>
            <div className="stress-result-grid">
              <div><span>Portfolio impact</span><strong>{signedPercent.format(selected.portfolio_impact)}</strong><small>Of total positive portfolio value</small></div>
              <div><span>Value impact</span><strong>{currency.format(selected.value_impact)}</strong><small>Snapshot arithmetic</small></div>
              <div><span>Ending value</span><strong>{currency.format(selected.ending_value)}</strong><small>Total positive value after shock</small></div>
              <div><span>Affected capital</span><strong>{percent.format(selected.affected_weight)}</strong><small>{formatSymbols(selected.affected_symbols)}</small></div>
            </div>
            <p className="stress-result__detail">{selected.detail}</p>
            <p className="stress-result__coverage">Risk-model coverage is {percent.format(coverage)} of total positive value. Cash and unsupported holdings remain unchanged in all current scenarios.</p>
            <div className="stress-warning" role="note">
              <CircleAlert size={17} />
              <p><strong>Deterministic current-snapshot scenario.</strong> This is not a forecast, probability estimate, or trade instruction.</p>
            </div>
          </article>
        </div>
      ) : (
        <div className="risk-inline-unavailable">No deterministic stress scenarios are available for this snapshot.</div>
      )}
    </section>
  );
}

function formatSymbols(symbols: string[]): string {
  if (symbols.length === 0) return "No covered symbols";
  if (symbols.length <= 3) return symbols.join(", ");
  return `${symbols.slice(0, 3).join(", ")} +${symbols.length - 3} more`;
}
