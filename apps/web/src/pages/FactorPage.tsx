import { useEffect, useMemo, useRef, useState, type CSSProperties, type FormEvent } from "react";
import { CircleAlert, FileUp, ShieldCheck } from "lucide-react";
import { importFactorModel } from "../api";
import { percent, shortDate } from "../lib/format";
import type {
  DashboardData,
  FactorBandStatus,
  FactorExposure,
  FactorGroupExposure,
  FactorKey,
} from "../types";

const signed = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 2,
  minimumFractionDigits: 2,
  signDisplay: "always",
});

const statusLabel: Record<FactorBandStatus, string> = {
  inside_band: "Inside band",
  above_band: "Above band",
  below_band: "Below band",
};

function railPosition(value: number, domain: number): string {
  return `${((value + domain) / (domain * 2)) * 100}%`;
}

function exposureStyle(exposure: FactorExposure, domain: number): CSSProperties {
  return {
    "--factor-score": railPosition(exposure.score, domain),
    "--factor-lower": railPosition(exposure.lower_bound, domain),
    "--factor-upper": railPosition(exposure.upper_bound, domain),
  } as CSSProperties;
}

function ConcentrationList({ title, rows }: { title: string; rows: FactorGroupExposure[] }) {
  return (
    <article className="factor-concentration">
      <div className="section-heading">
        <div><span>Current capital</span><h2>{title}</h2></div>
      </div>
      <div className="factor-concentration-list">
        {rows.slice(0, 8).map((row) => (
          <div key={row.label}>
            <span>{row.label}</span>
            <i><b style={{ width: percent.format(row.weight) }} /></i>
            <strong>{percent.format(row.weight)}</strong>
          </div>
        ))}
      </div>
    </article>
  );
}

interface FactorPageProps {
  data: DashboardData;
  onData: (data: DashboardData) => void;
}

export function FactorPage({ data, onData }: FactorPageProps) {
  const analysis = data.factor_analysis;
  const canAttachEvidence = !["long_only_scope", "invalid_portfolio"].includes(analysis.gate);
  const [selectedKey, setSelectedKey] = useState<FactorKey>(
    analysis.exposures[0]?.key ?? "beta",
  );
  const [profile, setProfile] = useState<File | null>(null);
  const [sourceLabel, setSourceLabel] = useState("Analyst-provided factor profile");
  const [asOfDate, setAsOfDate] = useState(data.portfolio.snapshot_date);
  const [benchmark, setBenchmark] = useState("Broad equity policy benchmark");
  const [centering, setCentering] = useState(
    "Approximately benchmark-centered exposure units",
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showImport, setShowImport] = useState(!analysis.available && canAttachEvidence);
  const importRequest = useRef(0);
  const selected = useMemo(
    () => analysis.exposures.find((exposure) => exposure.key === selectedKey)
      ?? analysis.exposures[0],
    [analysis.exposures, selectedKey],
  );
  const railDomain = useMemo(() => {
    const largest = analysis.exposures.reduce(
      (current, exposure) => Math.max(
        current,
        Math.abs(exposure.score),
        Math.abs(exposure.lower_bound),
        Math.abs(exposure.upper_bound),
      ),
      2,
    );
    return Math.ceil(largest * 2) / 2;
  }, [analysis.exposures]);

  useEffect(() => {
    importRequest.current += 1;
    setSelectedKey(analysis.exposures[0]?.key ?? "beta");
    setProfile(null);
    setSourceLabel(analysis.available ? analysis.source_label : "Analyst-provided factor profile");
    setAsOfDate(data.portfolio.snapshot_date);
    setBenchmark(analysis.available ? analysis.benchmark : "Broad equity policy benchmark");
    setCentering(
      analysis.available
        ? analysis.centering
        : "Approximately benchmark-centered exposure units",
    );
    setBusy(false);
    setError(null);
    setShowImport(!analysis.available && canAttachEvidence);
  }, [
    analysis.available,
    analysis.benchmark,
    analysis.centering,
    analysis.exposures,
    analysis.source_label,
    canAttachEvidence,
    data.portfolio.id,
    data.portfolio.snapshot_date,
  ]);

  async function handleImport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!profile) return;
    const request = ++importRequest.current;
    const portfolioId = data.portfolio.id;
    setBusy(true);
    setError(null);
    try {
      const next = await importFactorModel(portfolioId, profile, {
        sourceLabel,
        asOfDate,
        benchmark,
        centering,
      });
      if (request === importRequest.current && next.portfolio.id === portfolioId) {
        onData(next);
        setProfile(null);
        setShowImport(false);
      }
    } catch (reason) {
      if (request === importRequest.current) {
        setError(reason instanceof Error ? reason.message : "Factor profile import failed");
      }
    } finally {
      if (request === importRequest.current) setBusy(false);
    }
  }

  const outsideBands = analysis.exposures.filter(
    (exposure) => exposure.status !== "inside_band",
  ).length;
  const largestTheme = analysis.themes[0];

  return (
    <div className="page-enter factor-page">
      <section className="page-heading">
        <div>
          <span>Factors</span>
          <h1>Style-factor exposure</h1>
          <p>Separate security characteristics, direct sectors, and economic themes before setting portfolio guardrails.</p>
        </div>
        <div className="factor-heading-actions">
          <div className="model-badge">{analysis.model_id}</div>
          {analysis.available && (
            <button className="secondary-button" disabled={busy} onClick={() => setShowImport((current) => !current)}>
              {showImport ? "Cancel update" : "Update evidence"}
            </button>
          )}
        </div>
      </section>

      <div className="model-callout">
        <CircleAlert size={19} />
        <div>
          <strong>This is a style-factor proxy, not licensed MSCI Barra output.</strong>
          <p>{analysis.detail} Coverage is {percent.format(analysis.coverage)} of positive portfolio value.</p>
        </div>
      </div>

      {!analysis.available && !canAttachEvidence && (
        <div className="locked-surface factor-scope-lock">
          <CircleAlert size={28} />
          <span>Factor capability unavailable</span>
          <h2>Resolve the portfolio scope before attaching evidence.</h2>
          <p>{analysis.detail}</p>
        </div>
      )}

      {canAttachEvidence && (!analysis.available || showImport) && (
        <section className="factor-evidence-setup" aria-labelledby="factor-evidence-title">
          <div className="factor-evidence-copy">
            <span>Evidence required</span>
            <h2 id="factor-evidence-title">Attach versioned security exposures</h2>
            <p>A normalized CSV can be prepared by Codex, an analyst, or a governed provider. The raw file is parsed in memory; only normalized profiles and model lineage are stored.</p>
            <code>symbol, name, profile_kind, sector, theme, country, beta … dividend_yield</code>
            <a className="factor-template-link" href="/factor-profile-template.csv" download>Download synthetic CSV template</a>
            {analysis.exclusions.length > 0 && (
              <div className="factor-exclusions">
                <strong>Uncovered holdings</strong>
                {analysis.exclusions.map((item) => (
                  <p key={item.symbol}>{item.symbol} · {percent.format(item.weight)} · {item.reason}</p>
                ))}
              </div>
            )}
          </div>
          <form className="factor-import-form" onSubmit={handleImport}>
            <label className="factor-file-input">
              <FileUp size={20} />
              <span><strong>{profile?.name ?? "Choose factor profile CSV"}</strong><small>Holding rows plus any covered completion sleeves</small></span>
              <input disabled={busy} type="file" accept=".csv,text/csv" onChange={(event) => setProfile(event.target.files?.[0] ?? null)} />
            </label>
            <div className="factor-metadata-grid">
              <label><span>Source label</span><input disabled={busy} required value={sourceLabel} onChange={(event) => setSourceLabel(event.target.value)} /></label>
              <label><span>Exposure date</span><input disabled={busy} required type="date" value={asOfDate} onChange={(event) => setAsOfDate(event.target.value)} /></label>
              <label><span>Centering benchmark</span><input disabled={busy} required value={benchmark} onChange={(event) => setBenchmark(event.target.value)} /></label>
              <label><span>Score convention</span><input disabled={busy} required value={centering} onChange={(event) => setCentering(event.target.value)} /></label>
            </div>
            {error && <p className="factor-form-error" role="alert">{error}</p>}
            <button className="primary-button" type="submit" disabled={!profile || busy}>{busy ? "Validating profile…" : "Attach factor evidence"}</button>
          </form>
        </section>
      )}

      {analysis.available && (
        <>
          <section className="metric-strip metric-strip--compact">
            <div className="metric"><span>Exposure coverage</span><strong>{percent.format(analysis.coverage)}</strong><small>{analysis.profile_count} normalized profiles</small></div>
            <div className="metric"><span>Outside review bands</span><strong>{outsideBands}</strong><small>Illustrative directional flags</small></div>
            <div className="metric"><span>Largest theme</span><strong>{largestTheme ? percent.format(largestTheme.weight) : "—"}</strong><small>{largestTheme?.label ?? "No classified themes"}</small></div>
            <div className="metric"><span>Completion sleeves</span><strong>{analysis.completion_sleeves}</strong><small>Covered scenario destinations</small></div>
          </section>

          <section className="factor-workspace">
            <article className="factor-exposure-panel">
              <div className="section-heading">
                <div><span>Benchmark-centered scores</span><h2>Current factor posture</h2><p>Zero is a reference point, not the optimization objective. Shaded intervals are illustrative review bands; edit scenario bands in Rebalance Lab.</p></div>
              </div>
              <div className="factor-axis" aria-hidden="true"><span>−{railDomain}</span><span>0</span><span>+{railDomain}</span></div>
              <div className="factor-exposure-list">
                {analysis.exposures.map((exposure) => (
                  <button
                    key={exposure.key}
                    className={`factor-row factor-row--${exposure.status} ${selected?.key === exposure.key ? "factor-row--selected" : ""}`}
                    style={exposureStyle(exposure, railDomain)}
                    aria-pressed={selected?.key === exposure.key}
                    onClick={() => setSelectedKey(exposure.key)}
                  >
                    <span><strong>{exposure.label}</strong><small>{exposure.direction}</small></span>
                    <i className="factor-track"><b /><em /></i>
                    <span className="factor-row-value"><strong>{signed.format(exposure.score)}</strong><small>{statusLabel[exposure.status]}</small></span>
                  </button>
                ))}
              </div>
            </article>

            <aside className="factor-driver-rail">
              <div className="section-heading"><div><span>Selected factor</span><h2>{selected?.label ?? "Drivers"}</h2><p>{selected?.direction}</p></div></div>
              {selected && (
                <>
                  <div className="factor-driver-group">
                    <strong>Positive contributors</strong>
                    {selected.positive_drivers.length ? selected.positive_drivers.map((driver) => (
                      <div key={driver.symbol}><span><b>{driver.symbol}</b><small>{percent.format(driver.portfolio_weight)} weight</small></span><strong>{signed.format(driver.contribution)}</strong></div>
                    )) : <p>No positive contribution.</p>}
                  </div>
                  <div className="factor-driver-group">
                    <strong>Negative contributors</strong>
                    {selected.negative_drivers.length ? selected.negative_drivers.map((driver) => (
                      <div key={driver.symbol}><span><b>{driver.symbol}</b><small>{percent.format(driver.portfolio_weight)} weight</small></span><strong>{signed.format(driver.contribution)}</strong></div>
                    )) : <p>No negative contribution.</p>}
                  </div>
                </>
              )}
            </aside>
          </section>

          <section className="factor-concentration-grid">
            <ConcentrationList title="Portfolio sectors" rows={analysis.sectors} />
            <ConcentrationList title="Economic themes" rows={analysis.themes} />
            <ConcentrationList title="Countries" rows={analysis.countries} />
          </section>

          <section className="methodology-footer factor-methodology">
            <strong><ShieldCheck size={16} /> Model boundary</strong>
            <div>
              <p><b>{analysis.source_label}</b> · As of {analysis.as_of_date ? shortDate(analysis.as_of_date) : "unavailable"} · {analysis.benchmark}.</p>
              <p>{analysis.centering}. Sector, theme, and country weights use attached security-level classifications, not look-through fund exposures. {analysis.risk_attribution_detail}</p>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
