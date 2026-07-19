import { CircleAlert, Gauge, LoaderCircle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { currency, percent, signedPercent } from "../../lib/format";
import type {
  BenchmarkStressAnalysis,
  BenchmarkStressHolding,
  RiskStressScenario,
} from "../../types";

const PRESET_SHOCKS = [10, 20, 30, 40];
const INPUT_DEBOUNCE_MS = 400;

type BenchmarkStressRunner = (
  shock: number,
  signal: AbortSignal,
) => Promise<BenchmarkStressAnalysis>;

export function RiskStressPanel({
  benchmarkStress,
  scenarios,
  coverage,
  onRunBenchmarkStress,
}: {
  benchmarkStress: BenchmarkStressAnalysis | null;
  scenarios: RiskStressScenario[];
  coverage: number;
  onRunBenchmarkStress?: BenchmarkStressRunner;
}) {
  const initialMagnitude = benchmarkStress ? Math.round(Math.abs(benchmarkStress.shock) * 100) : 30;
  const [draftMagnitude, setDraftMagnitude] = useState(String(initialMagnitude));
  const [result, setResult] = useState(benchmarkStress);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestId = useRef(0);
  const controllerRef = useRef<AbortController | null>(null);
  const timerRef = useRef<number | null>(null);
  const userHasEdited = useRef(false);

  useEffect(() => {
    if (userHasEdited.current) return;
    setResult(benchmarkStress);
    setDraftMagnitude(
      benchmarkStress ? String(Math.round(Math.abs(benchmarkStress.shock) * 100)) : "30",
    );
  }, [benchmarkStress]);

  useEffect(() => () => {
    controllerRef.current?.abort();
    if (timerRef.current !== null) window.clearTimeout(timerRef.current);
  }, []);

  async function run(magnitude: number) {
    if (!onRunBenchmarkStress) return;
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    const currentRequest = ++requestId.current;
    setBusy(true);
    setError(null);
    try {
      const next = await onRunBenchmarkStress(-magnitude / 100, controller.signal);
      if (currentRequest === requestId.current) setResult(next);
    } catch (requestError) {
      if (
        currentRequest === requestId.current
        && !(requestError instanceof DOMException && requestError.name === "AbortError")
      ) {
        setError(requestError instanceof Error ? requestError.message : "Benchmark stress failed");
      }
    } finally {
      if (currentRequest === requestId.current) setBusy(false);
    }
  }

  function selectPreset(magnitude: number) {
    userHasEdited.current = true;
    setDraftMagnitude(String(magnitude));
    void run(magnitude);
  }

  function updateMagnitude(raw: string) {
    userHasEdited.current = true;
    setDraftMagnitude(raw);
    setError(null);
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    const magnitude = Number(raw);
    if (!Number.isFinite(magnitude) || magnitude < 1 || magnitude > 60) return;
    timerRef.current = window.setTimeout(() => {
      timerRef.current = null;
      void run(magnitude);
    }, INPUT_DEBOUNCE_MS);
  }

  const numericMagnitude = Number(draftMagnitude);
  const syntheticDemo = result?.benchmark_provider === "synthetic_demo";
  const observedDemo = result?.benchmark_provider === "tiingo_demo_snapshot";
  const inputInvalid = draftMagnitude.trim() === ""
    || !Number.isFinite(numericMagnitude)
    || numericMagnitude < 1
    || numericMagnitude > 60;

  return (
    <section className="risk-stress-section" aria-labelledby="risk-stress-heading">
      <div className="section-heading risk-section-heading">
        <div>
          <span>Benchmark stress</span>
          <h2 id="risk-stress-heading">Estimate the response to a market decline</h2>
          <p>{syntheticDemo ? "Set a decline for the illustrative benchmark path. The demo applies synthetic holding-level sensitivities to its modeled portfolio." : observedDemo ? "Set a decline for the bundled SPY return history. The demo applies observed holding-level sensitivities to its modeled ending portfolio." : "Set a decline for the configured ETF proxy. The application applies observed holding-level sensitivity to today's portfolio."}</p>
        </div>
      </div>

      <div className="benchmark-stress-layout">
        <div className="benchmark-stress-control">
          <div className="benchmark-stress-control__benchmark">
            <Gauge size={18} aria-hidden="true" />
            <div>
              <span>Benchmark proxy</span>
              <strong>{result?.benchmark_symbol || "Benchmark unavailable"}</strong>
              <small>{result?.benchmark_name || "No cached benchmark evidence"}</small>
            </div>
          </div>

          <label className="benchmark-stress-input" htmlFor="benchmark-stress-magnitude">
            <span>If the benchmark falls</span>
            <span className="benchmark-stress-input__field">
              <input
                id="benchmark-stress-magnitude"
                type="number"
                inputMode="decimal"
                min="1"
                max="60"
                step="1"
                value={draftMagnitude}
                aria-invalid={inputInvalid}
                aria-describedby="benchmark-stress-input-note"
                onChange={(event) => updateMagnitude(event.target.value)}
                onBlur={() => {
                  if (!inputInvalid) void run(numericMagnitude);
                }}
              />
              <strong>%</strong>
            </span>
          </label>
          <p id="benchmark-stress-input-note" className={inputInvalid ? "benchmark-stress-input-note is-error" : "benchmark-stress-input-note"}>
            {inputInvalid ? "Enter a decline from 1% to 60%." : "One-step linear sensitivity · current holdings"}
          </p>

          <div className="benchmark-stress-presets" aria-label="Benchmark decline presets">
            {PRESET_SHOCKS.map((magnitude) => (
              <button
                type="button"
                key={magnitude}
                className={numericMagnitude === magnitude ? "active" : ""}
                aria-pressed={numericMagnitude === magnitude}
                onClick={() => selectPreset(magnitude)}
              >
                {magnitude}%
              </button>
            ))}
          </div>
        </div>

        <article className="benchmark-stress-result" aria-live="polite" aria-busy={busy}>
          {result?.available ? (
            <AvailableBenchmarkStress result={result} busy={busy} />
          ) : (
            <UnavailableBenchmarkStress result={result} busy={busy} />
          )}
          {error && <div className="benchmark-stress-error" role="alert">{error}</div>}
        </article>
      </div>

      <PositionShocks scenarios={scenarios} coverage={coverage} />
    </section>
  );
}

function AvailableBenchmarkStress({
  result,
  busy,
}: {
  result: BenchmarkStressAnalysis;
  busy: boolean;
}) {
  const relative = result.relative_impact ?? 0;
  const relativeLabel = relative >= 0
    ? `${percentagePoints(relative)} less downside than ${result.benchmark_symbol}`
    : `${percentagePoints(relative)} more downside than ${result.benchmark_symbol}`;
  return (
    <>
      <div className="benchmark-stress-result__heading">
        <div>
          <span>Estimated portfolio response</span>
          <h3>If {result.benchmark_symbol} falls {percent.format(Math.abs(result.shock))}</h3>
        </div>
        <div className="benchmark-stress-result__impact">
          {busy && <LoaderCircle className="benchmark-stress-spinner" size={17} aria-label="Updating benchmark stress" />}
          <strong>{signedPercent.format(result.portfolio_impact ?? 0)}</strong>
          <small className={relative >= 0 ? "is-cushion" : "is-added-downside"}>{relativeLabel}</small>
        </div>
      </div>

      <div className="benchmark-stress-metrics">
        <div><span>Value impact</span><strong>{currency.format(result.value_impact ?? 0)}</strong><small>Current snapshot</small></div>
        <div><span>Ending value</span><strong>{currency.format(result.ending_value ?? 0)}</strong><small>After modeled shock</small></div>
        <div><span>Portfolio beta</span><strong>{(result.portfolio_beta ?? 0).toFixed(2)}</strong><small>Total-value weighted</small></div>
        <div><span>Beta coverage</span><strong>{percent.format(result.beta_coverage)}</strong><small>Of non-cash capital</small></div>
      </div>

      <div className="benchmark-stress-evidence">
        <span>{percent.format(result.modeled_weight)} of total value modeled</span>
        <span>{percent.format(result.unchanged_weight)} unchanged</span>
        <span>At least {result.minimum_observations} aligned observations</span>
      </div>

      <BenchmarkDriverLedger drivers={result.drivers} />

      {result.exclusions.length > 0 && (
        <details className="benchmark-stress-exclusions">
          <summary>{result.exclusions.length} excluded {result.exclusions.length === 1 ? "holding" : "holdings"}</summary>
          <ul>
            {result.exclusions.map((item) => (
              <li key={item.symbol}>
                <strong>{item.symbol}</strong>
                <span>{percent.format(item.portfolio_weight)} · {item.reason}</span>
              </li>
            ))}
          </ul>
        </details>
      )}

      <div className="benchmark-stress-warning" role="note">
        <CircleAlert size={17} aria-hidden="true" />
        <p><strong>Linear sensitivity estimate.</strong> This is not a prediction or a replay of a market-crash path. Relationships may change during severe declines.</p>
      </div>
    </>
  );
}

function UnavailableBenchmarkStress({
  result,
  busy,
}: {
  result: BenchmarkStressAnalysis | null;
  busy: boolean;
}) {
  return (
    <div className="benchmark-stress-unavailable">
      <span>Estimated response unavailable</span>
      <h3>{busy ? "Calculating current sensitivity…" : "More benchmark evidence is needed"}</h3>
      <p>{result?.detail || "No current-holdings benchmark stress is attached to this dashboard."}</p>
      {result && result.beta_coverage > 0 && (
        <div className="benchmark-stress-unavailable__coverage">
          <strong>{percent.format(result.beta_coverage)}</strong>
          <span>of positive non-cash capital has qualifying beta evidence; 90% is required.</span>
        </div>
      )}
      {result && result.exclusions.length > 0 && (
        <details className="benchmark-stress-exclusions">
          <summary>Review {result.exclusions.length} evidence {result.exclusions.length === 1 ? "gap" : "gaps"}</summary>
          <ul>
            {result.exclusions.map((item) => (
              <li key={item.symbol}><strong>{item.symbol}</strong><span>{item.reason}</span></li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

function BenchmarkDriverLedger({ drivers }: { drivers: BenchmarkStressHolding[] }) {
  const leading = drivers.slice(0, 5);
  const remainder = drivers.slice(5);
  return (
    <div className="benchmark-driver-ledger">
      <div className="benchmark-driver-ledger__heading">
        <span>Largest modeled drivers</span>
        <small>Beta × benchmark shock</small>
      </div>
      <div className="benchmark-driver-table" role="table" aria-label="Holding drivers of benchmark stress">
        <div role="row" className="benchmark-driver-row benchmark-driver-row--header">
          <span role="columnheader">Holding</span>
          <span role="columnheader">Beta</span>
          <span role="columnheader">Response</span>
          <span role="columnheader">Value impact</span>
        </div>
        {leading.map((driver) => <BenchmarkDriverRow key={driver.symbol} driver={driver} />)}
        {remainder.length > 0 && (
          <details className="benchmark-driver-more">
            <summary>Show {remainder.length} more modeled {remainder.length === 1 ? "holding" : "holdings"}</summary>
            {remainder.map((driver) => <BenchmarkDriverRow key={driver.symbol} driver={driver} />)}
          </details>
        )}
      </div>
    </div>
  );
}

function BenchmarkDriverRow({ driver }: { driver: BenchmarkStressHolding }) {
  return (
    <div role="row" className="benchmark-driver-row">
      <span role="cell"><strong>{driver.symbol}</strong><small>{driver.name}</small></span>
      <span role="cell">{driver.beta.toFixed(2)}</span>
      <span role="cell">{signedPercent.format(driver.estimated_return)}{driver.loss_floor_applied ? " floor" : ""}</span>
      <span role="cell">{currency.format(driver.value_impact)}</span>
    </div>
  );
}

function PositionShocks({ scenarios, coverage }: { scenarios: RiskStressScenario[]; coverage: number }) {
  const [selectedKey, setSelectedKey] = useState(scenarios[0]?.key ?? "");
  const selected = scenarios.find((scenario) => scenario.key === selectedKey) ?? scenarios[0];
  if (!selected) return null;
  return (
    <details className="position-shocks">
      <summary>
        <span><strong>Position shocks</strong><small>Apply the same fixed loss to selected current holdings.</small></span>
        <span>{scenarios.length} scenarios</span>
      </summary>
      <div className="risk-stress-layout">
        <div className="stress-selector" aria-label="Deterministic position shock scenario">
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
        <article className="stress-result" aria-live="polite" aria-labelledby="position-stress-result-heading">
          <div className="stress-result__heading">
            <div>
              <span>Selected position scenario</span>
              <h3 id="position-stress-result-heading">{selected.label}</h3>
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
            <CircleAlert size={17} aria-hidden="true" />
            <p><strong>Deterministic current-snapshot scenario.</strong> This is not a forecast, probability estimate, or trade instruction.</p>
          </div>
        </article>
      </div>
    </details>
  );
}

function percentagePoints(value: number): string {
  return `${(Math.abs(value) * 100).toFixed(1)} pp`;
}

function formatSymbols(symbols: string[]): string {
  if (symbols.length === 0) return "No covered symbols";
  if (symbols.length <= 3) return symbols.join(", ");
  return `${symbols.slice(0, 3).join(", ")} +${symbols.length - 3} more`;
}
