import { useEffect, useMemo, useRef, useState } from "react";
import { BookmarkPlus, CircleAlert, LoaderCircle, SlidersHorizontal, Trash2 } from "lucide-react";
import { runFactorRebalance } from "../api";
import { OptimizationChart } from "../components/Charts";
import { EfficientFrontierWorkspace } from "../components/rebalance/EfficientFrontierWorkspace";
import { outcomeFromMetrics } from "../lib/whatIfMix";
import { FrontierCandidatesPanel, type CandidateUpdate } from "../components/rebalance/FrontierCandidatesPanel";
import { BusyOverlay } from "../components/BusyOverlay";
import { currency, percent } from "../lib/format";
import {
  deleteTransitionDraft,
  getSavedTransitionDrafts,
  saveTransitionDraft,
  type SavedTransitionDraft,
} from "../lib/workspacePreferences";
import type {
  DashboardData,
  FactorKey,
  FactorPolicy,
  FactorTransitionResult,
} from "../types";

type RebalanceMode = "risk" | "factors";

function copyPolicy(policy: FactorPolicy): FactorPolicy {
  return {
    ...policy,
    enabled_factor_keys: [...policy.enabled_factor_keys],
    completion_destination_symbols: [...policy.completion_destination_symbols],
    factor_bands: policy.factor_bands.map((band) => ({ ...band })),
  };
}

export function RebalancePage({
  data,
  onDashboardChange,
}: {
  data: DashboardData;
  onDashboardChange?: (next: DashboardData) => void;
}) {
  const [mode, setMode] = useState<RebalanceMode>("risk");
  const [method, setMethod] = useState(data.optimizations[0]?.method ?? "gmv");
  const [policy, setPolicy] = useState<FactorPolicy>(() => copyPolicy(data.factor_analysis.default_policy));
  const [scenario, setScenario] = useState<FactorTransitionResult | null>(null);
  const [scenarioBusy, setScenarioBusy] = useState(false);
  const [scenarioError, setScenarioError] = useState<string | null>(null);
  const [candidateUpdate, setCandidateUpdate] = useState<CandidateUpdate | null>(null);
  const [savedDrafts, setSavedDrafts] = useState<SavedTransitionDraft[]>(() => (
    getSavedTransitionDrafts(data.portfolio.id)
  ));
  const [selectedDraftId, setSelectedDraftId] = useState("");
  const [draftName, setDraftName] = useState("");
  const [draftNotice, setDraftNotice] = useState<string | null>(null);
  const scenarioRequest = useRef(0);
  const selected = useMemo(
    () => data.optimizations.find((optimization) => optimization.method === method) ?? data.optimizations[0],
    [data.optimizations, method],
  );
  const completeFactorCount = data.factor_analysis.exposures.filter((exposure) => (
    exposure.available
    && exposure.gate === "ready"
    && exposure.score_scope === "full_portfolio"
    && exposure.status !== null
  )).length;
  const factorScenarioConfigurable = data.factor_analysis.scenario_configurable;
  const exposureByKey = useMemo(
    () => new Map(data.factor_analysis.exposures.map((exposure) => [exposure.key, exposure])),
    [data.factor_analysis.exposures],
  );
  const candidateBySymbol = useMemo(
    () => new Map(data.factor_analysis.completion_candidates.map((candidate) => [candidate.symbol, candidate])),
    [data.factor_analysis.completion_candidates],
  );
  const omittedFactors = data.factor_analysis.exposures.filter(
    (exposure) => !policy.enabled_factor_keys.includes(exposure.key),
  );
  const policyIssues = useMemo(() => {
    const issues: string[] = [];
    const percentageFields = [
      policy.max_position_weight,
      policy.max_sector_weight,
      policy.max_theme_weight,
      policy.max_completion_sleeve_weight,
      policy.turnover_limit,
    ];
    if (percentageFields.some((value) => !Number.isFinite(value) || value <= 0 || value > 1)) {
      issues.push("Caps and turnover must be greater than 0% and no more than 100%.");
    }
    if (!Number.isFinite(policy.min_completion_weight) || policy.min_completion_weight < 0 || policy.min_completion_weight > 1) {
      issues.push("The diversified-core minimum must be between 0% and 100%.");
    }
    if (policy.factor_bands.some((band) => policy.enabled_factor_keys.includes(band.key) && (
      !Number.isFinite(band.lower_bound)
      || !Number.isFinite(band.upper_bound)
      || band.lower_bound < -5
      || band.upper_bound > 5
      || band.lower_bound > band.upper_bound
    ))) {
      issues.push("Every factor band must be finite, stay within −5 to +5, and have lower ≤ upper.");
    }
    if (policy.enabled_factor_keys.length === 0) {
      issues.push("Select at least one factor with complete current-holding evidence.");
    }
    if (policy.completion_destination_symbols.length === 0) {
      issues.push("Approve at least one eligible fund, cash holding, or supported completion profile.");
    }
    const unavailableFactor = policy.enabled_factor_keys.find((key) => {
      const exposure = exposureByKey.get(key);
      return !exposure || exposure.gate !== "ready" || exposure.score_scope !== "full_portfolio";
    });
    if (unavailableFactor) {
      issues.push(`${exposureByKey.get(unavailableFactor)?.label ?? unavailableFactor} does not have complete current-holding evidence.`);
    }
    const incompatibleDestination = policy.completion_destination_symbols.find((symbol) => {
      const candidate = candidateBySymbol.get(symbol);
      return !candidate || policy.enabled_factor_keys.some((key) => !candidate.available_factor_keys.includes(key));
    });
    if (incompatibleDestination) {
      issues.push(`${incompatibleDestination} is missing evidence for one or more enabled factors.`);
    }
    if (policy.sector_constraint_enabled && !data.factor_analysis.sector_constraint_available) {
      issues.push("Sector caps require usable classifications for every editable stock.");
    }
    if (policy.theme_constraint_enabled && !data.factor_analysis.theme_constraint_available) {
      issues.push("Theme caps require usable classifications for every editable stock.");
    }
    return issues;
  }, [candidateBySymbol, data.factor_analysis.sector_constraint_available, data.factor_analysis.theme_constraint_available, exposureByKey, policy]);

  useEffect(() => {
    scenarioRequest.current += 1;
    setPolicy(copyPolicy(data.factor_analysis.default_policy));
    setScenario(null);
    setScenarioBusy(false);
    setScenarioError(null);
    setSavedDrafts(getSavedTransitionDrafts(data.portfolio.id));
    setSelectedDraftId("");
    setDraftName("");
    setDraftNotice(null);
  }, [data.factor_analysis.default_policy, data.generated_at, data.portfolio.id]);

  function saveCurrentDraft() {
    const name = draftName.trim();
    if (!name) return;
    const draft: SavedTransitionDraft = {
      id: typeof crypto.randomUUID === "function"
        ? crypto.randomUUID()
        : `transition-${Date.now()}`,
      name: name.slice(0, 60),
      createdAt: new Date().toISOString(),
      snapshotDate: data.portfolio.snapshot_date,
      factorModelId: data.factor_analysis.model_id,
      policy: copyPolicy(policy),
    };
    setSavedDrafts(saveTransitionDraft(data.portfolio.id, draft));
    setSelectedDraftId(draft.id);
    setDraftName("");
    setDraftNotice(`Saved “${draft.name}” to this browser. Solver results were not saved.`);
  }

  function loadSelectedDraft() {
    const draft = savedDrafts.find((item) => item.id === selectedDraftId);
    if (!draft) return;
    scenarioRequest.current += 1;
    setPolicy(copyPolicy(draft.policy));
    setScenario(null);
    setScenarioBusy(false);
    setScenarioError(null);
    const stale = draft.snapshotDate !== data.portfolio.snapshot_date
      || draft.factorModelId !== data.factor_analysis.model_id;
    setDraftNotice(stale
      ? `Loaded “${draft.name}”. Portfolio evidence changed since it was saved; review every assumption and rerun the solver.`
      : `Loaded “${draft.name}”. Review the assumptions and run the solver for a fresh result.`);
  }

  function removeSelectedDraft() {
    if (!selectedDraftId) return;
    const removed = savedDrafts.find((item) => item.id === selectedDraftId);
    setSavedDrafts(deleteTransitionDraft(data.portfolio.id, selectedDraftId));
    setSelectedDraftId("");
    setDraftNotice(removed ? `Deleted “${removed.name}” from this browser.` : null);
  }

  function applyPreset(preset: "least_change" | "long_run") {
    const base = copyPolicy(data.factor_analysis.default_policy);
    setPolicy((current) => ({
      ...base,
      label: preset === "least_change" ? "Least-change correction" : "Long-run core and satellite",
      max_position_weight: preset === "least_change" ? 0.05 : 0.03,
      max_sector_weight: preset === "least_change" ? 0.20 : 0.15,
      max_theme_weight: preset === "least_change" ? 0.15 : 0.10,
      min_completion_weight: preset === "least_change" ? 0.25 : 0.50,
      turnover_limit: preset === "least_change" ? 0.50 : 0.60,
      enabled_factor_keys: [...current.enabled_factor_keys],
      completion_destination_symbols: [...current.completion_destination_symbols],
      sector_constraint_enabled: current.sector_constraint_enabled,
      theme_constraint_enabled: current.theme_constraint_enabled,
    }));
    setScenario(null);
  }

  function updatePolicy(
    key: "max_position_weight" | "max_sector_weight" | "max_theme_weight" | "min_completion_weight" | "max_completion_sleeve_weight" | "turnover_limit",
    value: number,
  ) {
    setPolicy((current) => ({ ...current, [key]: value }));
    setScenario(null);
  }

  function updateBand(key: FactorKey, edge: "lower_bound" | "upper_bound", value: number) {
    setPolicy((current) => ({
      ...current,
      factor_bands: current.factor_bands.map((band) => (
        band.key === key ? { ...band, [edge]: value } : band
      )),
    }));
    setScenario(null);
  }

  function toggleFactor(key: FactorKey) {
    setPolicy((current) => ({
      ...current,
      enabled_factor_keys: current.enabled_factor_keys.includes(key)
        ? current.enabled_factor_keys.filter((item) => item !== key)
        : current.factor_bands.map((band) => band.key).filter(
          (item) => item === key || current.enabled_factor_keys.includes(item),
        ),
    }));
    setScenario(null);
  }

  function toggleDestination(symbol: string) {
    setPolicy((current) => ({
      ...current,
      completion_destination_symbols: current.completion_destination_symbols.includes(symbol)
        ? current.completion_destination_symbols.filter((item) => item !== symbol)
        : [...current.completion_destination_symbols, symbol],
    }));
    setScenario(null);
  }

  function toggleClassificationConstraint(
    key: "sector_constraint_enabled" | "theme_constraint_enabled",
  ) {
    setPolicy((current) => ({ ...current, [key]: !current[key] }));
    setScenario(null);
  }

  async function runScenario() {
    if (policyIssues.length) return;
    const request = ++scenarioRequest.current;
    const portfolioId = data.portfolio.id;
    const policySnapshot = copyPolicy(policy);
    setScenarioBusy(true);
    setScenarioError(null);
    try {
      const next = await runFactorRebalance(portfolioId, policySnapshot);
      if (request === scenarioRequest.current) setScenario(next);
    } catch (reason) {
      if (request === scenarioRequest.current) {
        setScenarioError(reason instanceof Error ? reason.message : "Factor scenario failed");
      }
    } finally {
      if (request === scenarioRequest.current) setScenarioBusy(false);
    }
  }

  return (
    <div className="page-enter">
      <section className="page-heading page-heading--rebalance">
        <div><span>Rebalance Lab</span><h1>Portfolio scenarios and guardrails</h1><p>Map {data.portfolio.is_demo ? "illustrative" : "historical"} risk-return tradeoffs, refine Maximum Sharpe with your own return views, or run a least-change factor scenario. Nothing here is an executable trade instruction.</p></div>
      </section>
      <div className="segmented-control rebalance-mode" role="radiogroup" aria-label="Rebalance analysis mode">
        <label><input disabled={scenarioBusy} type="radio" name="rebalance-mode" checked={mode === "risk"} onChange={() => setMode("risk")} /><span>Risk targets</span></label>
        <label><input disabled={scenarioBusy} type="radio" name="rebalance-mode" checked={mode === "factors"} onChange={() => setMode("factors")} /><span>Factor guardrails</span></label>
      </div>

      {mode === "risk" && (data.efficient_frontier.available || data.efficient_frontier.candidate_exclusions.length > 0) && (
        <FrontierCandidatesPanel
          portfolioId={data.portfolio.id}
          frontier={data.efficient_frontier}
          heldSymbols={data.holdings.map((holding) => holding.symbol)}
          marketDataConfigured={data.analysis_preparation?.market_data_configured ?? true}
          isDemo={data.portfolio.is_demo}
          onDashboardChange={onDashboardChange}
          onUpdateChange={setCandidateUpdate}
        />
      )}
      {mode === "risk" ? (
        data.efficient_frontier.available ? (
          <div className="busy-region frontier-rebuild" aria-busy={candidateUpdate !== null}>
            {candidateUpdate && (
              <>
                <div className="busy-bar" role="progressbar" aria-label="Rebuilding the frontier" />
                <BusyOverlay
                  pinned
                  title={candidateUpdate.adding.length
                    ? `Rebuilding the frontier with ${candidateUpdate.adding.join(", ")}`
                    : `Rebuilding the frontier without ${candidateUpdate.removing.join(", ")}`}
                  detail="The map below is the previous universe until the new frontier lands. It resets to the current portfolio when it does."
                />
              </>
            )}
            <div className={`busy-region__content${candidateUpdate ? " is-dimmed" : ""}`}>
          <EfficientFrontierWorkspace
            key={`${data.portfolio.id}-${data.generated_at}`}
            portfolioId={data.portfolio.id}
            frontier={data.efficient_frontier}
            holdings={data.holdings}
            isDemo={data.portfolio.is_demo}
            risk={data.risk}
            smoothestAvailable={data.history_window != null}
            storedOutcome={outcomeFromMetrics(data.tear_sheet.metrics)}
          />
            </div>
          </div>
        ) : selected ? (
          <>
            <div className="frontier-unavailable" role="status">
              <CircleAlert size={20} />
              <div>
                <span>Historical frontier unavailable</span>
                <strong>Risk-only paths remain available.</strong>
                <p>{data.efficient_frontier.detail}</p>
              </div>
            </div>
            <div className="segmented-control" role="radiogroup" aria-label="Optimization method">
              {data.optimizations.map((optimization) => (
                <label key={optimization.method}>
                  <input type="radio" name="optimization-method" checked={method === optimization.method} onChange={() => setMethod(optimization.method)} />
                  <span>{optimization.method.toUpperCase()}</span>
                </label>
              ))}
            </div>
            <section className="metric-strip metric-strip--compact">
              <div className="metric"><span>Method</span><strong>{selected.method.toUpperCase()}</strong><small>{selected.solver_success ? "Solver completed" : "Review required"}</small></div>
              <div className="metric"><span>Modeled volatility</span><strong>{percent.format(selected.modeled_volatility)}</strong><small>{data.risk.evidence.status === "historical_adjusted_returns" ? "Based on daily market prices" : "Based on asset-type assumptions"}</small></div>
              <div className="metric"><span>One-way turnover</span><strong>{percent.format(selected.turnover)}</strong><small>Transition limit</small></div>
              <div className="metric"><span>Model scope</span><strong>Risk</strong><small>No expected-return objective</small></div>
            </section>
            <section className="two-column-section two-column-section--rebalance">
              <article className="section-block section-block--wide">
                <div className="section-heading"><div><span>Capital path</span><h2>{selected.label}</h2></div></div>
                <OptimizationChart optimization={selected} />
              </article>
              <article className="section-block trade-list">
                <div className="section-heading"><div><span>Largest changes</span><h2>Illustrative deltas</h2></div></div>
                {selected.target_weights.slice(0, 8).map((target) => (
                  <div className="trade-row" key={target.symbol}>
                    <div><strong>{target.symbol}</strong><span>{percent.format(target.current_weight)} → {percent.format(target.target_weight)}</span></div>
                    <b className={target.change_value < 0 ? "negative" : "positive"}>{target.change_value < 0 ? "−" : "+"}{currency.format(Math.abs(target.change_value))}</b>
                  </div>
                ))}
              </article>
            </section>
          </>
        ) : <div className="empty-state">Risk transitions require at least two supported positive-value holdings.</div>
      ) : !data.factor_analysis.available ? (
        <div className="locked-surface">
          <SlidersHorizontal size={28} />
          <span>Factor evidence required</span>
          <h2>Attach a complete factor profile before running guardrails.</h2>
          <p>{data.factor_analysis.detail} Use the Factors view to attach versioned security exposures and covered completion sleeves.</p>
        </div>
      ) : !factorScenarioConfigurable ? (
        <div className="locked-surface">
          <SlidersHorizontal size={28} />
          <span>Scoped scenario unavailable</span>
          <h2>The current evidence cannot support a fully specified factor scenario.</h2>
          <p>{data.factor_analysis.scenario_detail} Complete factor evidence exists for {completeFactorCount} of {data.factor_analysis.exposures.length} factors. Review the Factors page for exact missing weight and source lineage.</p>
        </div>
      ) : (
        <>
          <section className="factor-policy-editor" aria-labelledby="factor-policy-heading">
            <div className="factor-policy-header">
              <div><span>Scenario scope</span><h2 id="factor-policy-heading">Choose what the solver may change</h2><p>Only fully covered factors and destinations you approve can enter this proxy scenario.</p></div>
              <div className="factor-policy-presets" aria-label="Factor policy presets">
                <button className="secondary-button" disabled={scenarioBusy} onClick={() => applyPreset("least_change")}>Least change</button>
                <button className="secondary-button" disabled={scenarioBusy} onClick={() => applyPreset("long_run")}>Long-run policy</button>
              </div>
            </div>
            <section className="saved-transition-drafts" aria-labelledby="saved-transition-heading">
              <div>
                <span>Browser-local drafts</span>
                <h3 id="saved-transition-heading">Save transition assumptions</h3>
                <p>Drafts stay on this browser and contain policy inputs only. Targets, dollar changes, and solver results are never saved.</p>
              </div>
              <div className="saved-transition-create">
                <label>
                  <span>Draft name</span>
                  <input
                    value={draftName}
                    maxLength={60}
                    placeholder="e.g. Lower concentration"
                    onChange={(event) => setDraftName(event.target.value)}
                  />
                </label>
                <button
                  className="secondary-button"
                  type="button"
                  disabled={!draftName.trim() || scenarioBusy}
                  onClick={saveCurrentDraft}
                >
                  <BookmarkPlus size={16} />Save draft
                </button>
              </div>
              <div className="saved-transition-manage">
                <label>
                  <span>Saved drafts</span>
                  <select
                    aria-label="Saved transition drafts"
                    value={selectedDraftId}
                    onChange={(event) => setSelectedDraftId(event.target.value)}
                  >
                    <option value="">{savedDrafts.length ? "Choose a draft" : "No saved drafts"}</option>
                    {savedDrafts.map((draft) => (
                      <option value={draft.id} key={draft.id}>{draft.name}</option>
                    ))}
                  </select>
                </label>
                <button className="secondary-button" type="button" disabled={!selectedDraftId || scenarioBusy} onClick={loadSelectedDraft}>Load</button>
                <button className="icon-button" type="button" aria-label="Delete selected transition draft" disabled={!selectedDraftId || scenarioBusy} onClick={removeSelectedDraft}><Trash2 size={17} /></button>
              </div>
              {draftNotice && <p className="saved-transition-notice" role="status">{draftNotice}</p>}
            </section>
            <div className="factor-scope-summary" aria-label="Current factor scenario scope">
              <div><span>Constrained factors</span><strong>{policy.enabled_factor_keys.length} of {data.factor_analysis.exposures.length}</strong><small>{omittedFactors.length ? `${omittedFactors.map((factor) => factor.label).join(", ")} omitted` : "Full factor set"}</small></div>
              <div><span>Approved destinations</span><strong>{policy.completion_destination_symbols.length}</strong><small>Existing funds, cash, or supported profiles</small></div>
              <div><span>Classification caps</span><strong>{Number(policy.sector_constraint_enabled) + Number(policy.theme_constraint_enabled)} of 2</strong><small>Enabled only with complete labels</small></div>
            </div>

            <section className="factor-scope-section" aria-labelledby="factor-selection-heading">
              <div className="factor-scope-heading"><div><span>1 · Evidence scope</span><h3 id="factor-selection-heading">Factors to constrain</h3></div><p>Partial and unavailable factors stay visible but cannot be selected.</p></div>
              <div className="factor-scope-list">
                {policy.factor_bands.map((band) => {
                  const exposure = exposureByKey.get(band.key);
                  const available = exposure?.gate === "ready" && exposure.score_scope === "full_portfolio";
                  const enabled = policy.enabled_factor_keys.includes(band.key);
                  return (
                    <label className={`factor-scope-row${available ? "" : " factor-scope-row--disabled"}`} key={band.key}>
                      <input type="checkbox" checked={enabled} disabled={scenarioBusy || !available} onChange={() => toggleFactor(band.key)} aria-label={`Constrain ${band.label}`} />
                      <span><strong>{band.label}</strong><small>{available ? band.direction : `${percent.format(exposure?.coverage.covered_weight ?? 0)} current-value coverage`}</small></span>
                      <b>{enabled ? "Constrained" : available ? "Available" : "Omitted"}</b>
                    </label>
                  );
                })}
              </div>
            </section>

            <section className="factor-scope-section" aria-labelledby="destination-selection-heading">
              <div className="factor-scope-heading"><div><span>2 · User approval</span><h3 id="destination-selection-heading">Completion destinations</h3></div><p>Selecting a current fund or cash holding permits the solver to increase it. This is not a product recommendation.</p></div>
              <div className="factor-scope-list">
                {data.factor_analysis.completion_candidates.map((candidate) => {
                  const selectedDestination = policy.completion_destination_symbols.includes(candidate.symbol);
                  const compatible = policy.enabled_factor_keys.every((key) => candidate.available_factor_keys.includes(key));
                  return (
                    <label className={`factor-scope-row${compatible ? "" : " factor-scope-row--disabled"}`} key={candidate.symbol}>
                      <input type="checkbox" checked={selectedDestination} disabled={scenarioBusy || (!selectedDestination && !compatible)} onChange={() => toggleDestination(candidate.symbol)} aria-label={`Approve ${candidate.symbol} as a completion destination`} />
                      <span><strong>{candidate.symbol} · {candidate.name}</strong><small>{candidate.approval_kind === "current_holding" ? `${percent.format(candidate.current_weight)} current weight · ${candidate.instrument_kind}` : "Supported completion profile · no current weight"}</small></span>
                      <b>{selectedDestination ? "Approved" : compatible ? "Eligible" : "Missing factor"}</b>
                    </label>
                  );
                })}
              </div>
            </section>

            <section className="factor-scope-section" aria-labelledby="classification-selection-heading">
              <div className="factor-scope-heading"><div><span>3 · Optional concentration rules</span><h3 id="classification-selection-heading">Classification constraints</h3></div><p>Placeholder labels are never treated as a real sector or theme.</p></div>
              <div className="factor-scope-list factor-scope-list--short">
                <label className={`factor-scope-row${data.factor_analysis.sector_constraint_available ? "" : " factor-scope-row--disabled"}`}>
                  <input type="checkbox" checked={policy.sector_constraint_enabled} disabled={scenarioBusy || !data.factor_analysis.sector_constraint_available} onChange={() => toggleClassificationConstraint("sector_constraint_enabled")} aria-label="Enforce direct sector cap" />
                  <span><strong>Direct-stock sector cap</strong><small>{data.factor_analysis.sector_constraint_available ? "Every editable stock has a usable sector" : "Unavailable because one or more classifications are placeholders"}</small></span>
                  <b>{policy.sector_constraint_enabled ? "Enforced" : "Not enforced"}</b>
                </label>
                <label className={`factor-scope-row${data.factor_analysis.theme_constraint_available ? "" : " factor-scope-row--disabled"}`}>
                  <input type="checkbox" checked={policy.theme_constraint_enabled} disabled={scenarioBusy || !data.factor_analysis.theme_constraint_available} onChange={() => toggleClassificationConstraint("theme_constraint_enabled")} aria-label="Enforce direct theme cap" />
                  <span><strong>Direct-stock theme cap</strong><small>{data.factor_analysis.theme_constraint_available ? "Every editable stock has a usable theme" : "Unavailable because one or more classifications are placeholders"}</small></span>
                  <b>{policy.theme_constraint_enabled ? "Enforced" : "Not enforced"}</b>
                </label>
              </div>
            </section>

            <div className="factor-scope-heading factor-scope-heading--limits"><div><span>4 · Policy limits</span><h3>Weight and turnover guardrails</h3></div><p>The supplied presets are starting points, not recommendations.</p></div>
            <div className="factor-policy-fields">
              <label><span>Direct-security cap</span><input disabled={scenarioBusy} aria-label="Maximum position weight percent" type="number" min="0.1" max="100" step="0.5" value={policy.max_position_weight * 100} onChange={(event) => updatePolicy("max_position_weight", Number(event.target.value) / 100)} /><small>% of portfolio</small></label>
              <label><span>Direct sector cap</span><input disabled={scenarioBusy || !policy.sector_constraint_enabled} aria-label="Maximum sector weight percent" type="number" min="0.1" max="100" step="0.5" value={policy.max_sector_weight * 100} onChange={(event) => updatePolicy("max_sector_weight", Number(event.target.value) / 100)} /><small>{policy.sector_constraint_enabled ? "% of portfolio" : "not enforced"}</small></label>
              <label><span>Direct theme cap</span><input disabled={scenarioBusy || !policy.theme_constraint_enabled} aria-label="Maximum theme weight percent" type="number" min="0.1" max="100" step="0.5" value={policy.max_theme_weight * 100} onChange={(event) => updatePolicy("max_theme_weight", Number(event.target.value) / 100)} /><small>{policy.theme_constraint_enabled ? "% of portfolio" : "not enforced"}</small></label>
              <label><span>Approved destinations</span><input disabled={scenarioBusy} aria-label="Minimum approved destination weight percent" type="number" min="0" max="100" step="1" value={policy.min_completion_weight * 100} onChange={(event) => updatePolicy("min_completion_weight", Number(event.target.value) / 100)} /><small>minimum combined %</small></label>
              <label><span>Fund / sleeve cap</span><input disabled={scenarioBusy} aria-label="Maximum completion sleeve weight percent" type="number" min="0.1" max="100" step="0.5" value={policy.max_completion_sleeve_weight * 100} onChange={(event) => updatePolicy("max_completion_sleeve_weight", Number(event.target.value) / 100)} /><small>% per fund, cash, or sleeve</small></label>
              <label><span>Turnover budget</span><input disabled={scenarioBusy} aria-label="Maximum one-way turnover percent" type="number" min="0.1" max="100" step="1" value={policy.turnover_limit * 100} onChange={(event) => updatePolicy("turnover_limit", Number(event.target.value) / 100)} /><small>one-way %</small></label>
            </div>
            <div className="factor-band-editor" aria-label="Factor bands"><div className="factor-scope-heading factor-scope-heading--bands"><div><span>5 · Exposure bands</span><h3>Bounds for enabled factors</h3></div><p>Omitted factors remain visible and are not sent to the solver.</p></div>
              <div className="factor-band-header"><span>Factor</span><span>Lower</span><span>Upper</span></div>
              {policy.factor_bands.map((band) => (
                <div className={`factor-band-field${policy.enabled_factor_keys.includes(band.key) ? "" : " factor-band-field--omitted"}`} key={band.key}>
                  <span><strong>{band.label}</strong><small>{policy.enabled_factor_keys.includes(band.key) ? band.direction : "Omitted from this scenario"}</small></span>
                  <input disabled={scenarioBusy || !policy.enabled_factor_keys.includes(band.key)} aria-label={`${band.label} lower bound`} type="number" min="-5" max="5" step="0.05" value={band.lower_bound} onChange={(event) => updateBand(band.key, "lower_bound", Number(event.target.value))} />
                  <input disabled={scenarioBusy || !policy.enabled_factor_keys.includes(band.key)} aria-label={`${band.label} upper bound`} type="number" min="-5" max="5" step="0.05" value={band.upper_bound} onChange={(event) => updateBand(band.key, "upper_bound", Number(event.target.value))} />
                </div>
              ))}
            </div>
            <div className="factor-policy-action">
              <div role="status" aria-live="polite">
                <strong>{policy.label}</strong>
                <span>{scenarioBusy ? "Solving constrained least-change portfolio…" : policyIssues[0] ?? (scenario ? (scenario.solver_success ? "Feasible target returned; review all checks below." : "No feasible target; review the solver detail below.") : `${policy.enabled_factor_keys.length} factors and ${policy.completion_destination_symbols.length} approved destinations will be sent to the solver.`)}</span>
              </div>
              <button className="primary-button" onClick={runScenario} disabled={scenarioBusy || policyIssues.length > 0} aria-busy={scenarioBusy}>{scenarioBusy && <LoaderCircle className="busy-spin" size={15} aria-hidden="true" />}{scenarioBusy ? "Solving…" : "Run factor scenario"}</button>
            </div>
            {scenarioBusy && <div className="busy-bar" role="progressbar" aria-label="Solving the factor scenario" />}
            {scenarioError && <p className="factor-form-error" role="alert">{scenarioError}</p>}
          </section>

          {scenario && (
            <div className="busy-region" aria-busy={scenarioBusy}>
              {scenarioBusy && (
                <BusyOverlay
                  pinned
                  title="Solving the constrained least-change portfolio"
                  detail="The previous scenario stays visible behind this until the new target is checked."
                />
              )}
              <div className={`busy-region__content${scenarioBusy ? " is-dimmed" : ""}`}>

          {scenario && !scenario.solver_success && (
            <div className="model-callout model-callout--warning">
              <CircleAlert size={19} />
              <div><strong>No feasible target was returned.</strong><p>{scenario.solver_message}</p>{scenario.fixed_symbols.length > 0 && <p>Held fixed outside the editable universe: {scenario.fixed_symbols.join(", ")}.</p>}{scenario.remaining_violations.map((violation) => <p key={violation}>{violation}</p>)}</div>
            </div>
          )}

          {scenario?.solver_success && (
            <>
              <section className="metric-strip metric-strip--compact factor-scenario-metrics">
                <div className="metric"><span>Solver</span><strong>Feasible</strong><small>Post-solve checks passed</small></div>
                <div className="metric"><span>One-way turnover</span><strong>{percent.format(scenario.turnover)}</strong><small>Within {percent.format(scenario.policy.turnover_limit)} budget</small></div>
                <div className="metric"><span>Estimated sales</span><strong>{currency.format(scenario.estimated_sales)}</strong><small>Illustrative capital movement</small></div>
                <div className="metric"><span>Est. embedded gain</span><strong>{scenario.estimated_gain === null ? "Unavailable" : currency.format(scenario.estimated_gain)}</strong><small>{percent.format(scenario.gain_estimate_coverage)} of modeled sales have basis</small></div>
              </section>
              <section className="factor-constraint-summary" aria-labelledby="factor-constraint-summary-heading">
                <div className="section-heading"><div><span>Post-solve validation</span><h2 id="factor-constraint-summary-heading">Every enforced concentration check</h2><p>These values make the scenario assumptions printable and auditable.</p></div></div>
                <div className="factor-constraint-grid">
                  {scenario.constraint_checks.map((check) => (
                    <div key={check.key}>
                      <span>{check.label}</span>
                      <strong>{percent.format(check.target_value)}</strong>
                      <small>{check.relation === "at_most" ? "≤" : "≥"} {percent.format(check.limit)} · {check.passed ? "Pass" : "Review"}</small>
                    </div>
                  ))}
                </div>
                {scenario.fixed_symbols.length > 0 && <p className="factor-fixed-note">Held fixed outside the editable universe: {scenario.fixed_symbols.join(", ")}.</p>}
              </section>
              <section className="two-column-section factor-scenario-results">
                <article className="section-block">
                  <div className="section-heading"><div><span>Current to target</span><h2>Factor posture after guardrails</h2></div></div>
                  <div className="factor-scenario-scroll" tabIndex={0} aria-label="Current and target factor exposure scores">
                    <table className="factor-scenario-table">
                      <thead><tr><th>Factor</th><th>Current</th><th>Target</th><th>Band</th><th>Status</th></tr></thead>
                      <tbody>{scenario.exposures.map((exposure) => (
                        <tr className={`factor-scenario-row--${exposure.status}`} key={exposure.key}>
                          <th scope="row">{exposure.label}</th><td>{exposure.current_score.toFixed(2)}</td><td>{exposure.target_score.toFixed(2)}</td><td>{exposure.lower_bound.toFixed(2)} to {exposure.upper_bound.toFixed(2)}</td><td>{exposure.status === "inside_band" ? "Inside" : "Review"}</td>
                        </tr>
                      ))}</tbody>
                    </table>
                  </div>
                </article>
                <article className="section-block trade-list">
                  <div className="section-heading"><div><span>Largest changes</span><h2>Illustrative deltas</h2></div></div>
                  {scenario.target_weights.slice(0, 10).map((target) => (
                    <div className="trade-row" key={target.symbol}>
                      <div><strong>{target.symbol}</strong><span>{percent.format(target.current_weight)} → {percent.format(target.target_weight)}{target.profile_kind === "completion_sleeve" ? ` · ${target.name}` : ""}</span></div>
                      <b className={target.change_value < 0 ? "negative" : "positive"}>{target.change_value < 0 ? "−" : "+"}{currency.format(Math.abs(target.change_value))}</b>
                    </div>
                  ))}
                </article>
              </section>
              <div className="model-callout model-callout--warning">
                <CircleAlert size={19} />
                <div><strong>This is not tax-aware or executable.</strong><p>Estimated gains use aggregate cost basis allocated proportionally to modeled sales. Tax lots, holding periods, spreads, liquidity, and product selection remain outside this scenario.</p></div>
              </div>
            </>
          )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
