import { ChevronDown, CircleAlert, ExternalLink } from "lucide-react";
import { percent, ratio, shortDate, signedPercent } from "../../lib/format";
import { investorEvidenceCopy } from "../../lib/presentationCopy";
import type {
  DashboardData,
  PassiveLeverageAnalysis,
  PassiveLeverageRequest,
} from "../../types";
import { PassiveLeverageLab } from "../passive-replica/PassiveLeverageLab";
import { PassiveReplicaPathChart } from "../passive-replica/PassiveReplicaPathChart";

export function PassiveReplicaComparison({
  data,
  onRunPassiveLeverage,
}: {
  data: DashboardData;
  onRunPassiveLeverage?: (
    request: PassiveLeverageRequest,
    signal: AbortSignal,
  ) => Promise<PassiveLeverageAnalysis>;
}) {
  const replica = data.passive_replica;
  const diagnostics = replica.diagnostics;
  const illustrativeDemo = data.portfolio.is_demo
    && data.daily_returns.evidence_status === "hypothetical_historical";

  if (!replica.available || !diagnostics) {
    return (
      <section className="passive-replica-comparison passive-replica-comparison--unavailable" id="tear-sheet-replica" aria-labelledby="passive-replica-heading">
        <div className="section-heading">
          <div>
            <span>Passive comparison</span>
            <h2 id="passive-replica-heading">No validated passive replica yet</h2>
            <p>{illustrativeDemo ? "The demo replica is prepared automatically from its bundled observed-return snapshot and public factor returns. The result remains separate from the SPY comparison." : "Build one above after complete daily portfolio values and cash flows are available. The result remains separate from your usual broad-market benchmark."}</p>
          </div>
        </div>
        <div className="passive-replica-boundary">
          <CircleAlert size={17} aria-hidden="true" />
          <p>{investorEvidenceCopy(replica.detail)}</p>
        </div>
      </section>
    );
  }

  const completePath = replica.full_points.length > 0;
  const showRiskWorkbench = Boolean(completePath && onRunPassiveLeverage);
  const maxLoadingDifference = Math.max(
    0.25,
    ...replica.factor_loadings.map((loading) => Math.abs(loading.difference)),
  );

  return (
    <section
      className={`passive-replica-comparison${showRiskWorkbench ? " passive-replica-comparison--risk-first" : ""}`}
      id="tear-sheet-replica"
      aria-labelledby="passive-replica-heading"
    >
      {showRiskWorkbench ? (
        <h2 className="sr-only" id="passive-replica-heading">Passive replica comparison</h2>
      ) : (
        <div className="section-heading passive-replica-comparison__heading">
          <div>
            <span>{illustrativeDemo ? "Passive mix matched to illustrative behavior" : "Passive mix matched to historical behavior"}</span>
            <h2 id="passive-replica-heading">How much of the portfolio could a small passive mix reproduce?</h2>
            <p>The dashed line shows the period used to build the mix. The solid line shows how those fixed weights behaved afterward.</p>
          </div>
          <span className="passive-replica-comparison__status">Validated holdout</span>
        </div>
      )}

      {showRiskWorkbench && onRunPassiveLeverage && (
        <PassiveLeverageLab
          portfolioId={data.portfolio.id}
          benchmarkSymbol={data.benchmark.symbol}
          benchmarkName={data.benchmark.name}
          replicaFundCount={replica.weights.length}
          onRun={onRunPassiveLeverage}
        />
      )}

      {showRiskWorkbench && (
        <details className="passive-replica-context">
          <summary>
            <span>
              <strong>About this comparison</strong>
              <small>Validated on later observations</small>
            </span>
            <ChevronDown size={16} aria-hidden="true" />
          </summary>
          <div>
            <p>
              {illustrativeDemo
                ? "This mix was matched to the illustrative portfolio using an earlier period, then evaluated with fixed weights on later observations."
                : "This mix was matched to the portfolio using an earlier period, then evaluated with fixed weights on later observations."}
            </p>
            <p>In the detailed charts below, dashed replica lines mark the period used to build the mix. Solid lines show how the fixed weights behaved afterward.</p>
          </div>
        </details>
      )}

      <dl className="passive-replica-metrics" aria-label="Passive replica holdout diagnostics">
        <div><dt>Tracking error</dt><dd>{percent.format(diagnostics.holdout_tracking_error)}</dd><small>Annualized holdout</small></div>
        <div><dt>Correlation</dt><dd>{ratio.format(diagnostics.holdout_correlation)}</dd><small>Daily holdout returns</small></div>
        <div><dt>R-squared</dt><dd>{percent.format(diagnostics.holdout_r_squared)}</dd><small>Descriptive fit</small></div>
        <div><dt>Residual return</dt><dd>{signedPercent.format(diagnostics.holdout_residual_return)}</dd><small>Portfolio minus replica wealth</small></div>
      </dl>

      <div className="passive-replica-comparison__grid">
        <div className="passive-replica-primary">
          <figure className="passive-replica-chart" aria-labelledby="passive-replica-chart-title">
            <figcaption>
              <span>{completePath ? "Complete comparable path" : "Holdout path"}</span>
              <h3 id="passive-replica-chart-title">Portfolio, frozen replica, and broad benchmark</h3>
              <p>{completePath ? "Full history includes a fitted backcast and independent holdout." : "This stored replica predates full-history tracking; refit it above to add the backcast."}</p>
            </figcaption>
            <PassiveReplicaPathChart replica={replica} height={330} />
          </figure>

          <section className="passive-replica-loadings" aria-labelledby="passive-replica-loadings-heading">
            <div><span>Factor fit</span><h3 id="passive-replica-loadings-heading">Training-interval loading differences</h3><p>Public factor regressions use identical observations for the portfolio and every proxy.</p></div>
            <div className="passive-replica-loading-head" aria-hidden="true"><span>Factor</span><span>Portfolio</span><span>Replica</span><span>Difference</span></div>
            {replica.factor_loadings.map((loading) => (
              <div className="passive-replica-loading" key={loading.key}>
                <strong>{loading.label}</strong>
                <span>{ratio.format(loading.portfolio_loading)}</span>
                <span>{ratio.format(loading.replica_loading)}</span>
                <span className="passive-replica-loading__difference">
                  <i style={{ width: `${Math.abs(loading.difference) / maxLoadingDifference * 100}%` }} />
                  <b>{loading.difference >= 0 ? "+" : ""}{ratio.format(loading.difference)}</b>
                </span>
              </div>
            ))}
          </section>
        </div>

        <aside className="passive-replica-weights" aria-labelledby="passive-replica-weights-heading">
          <div><span>Frozen mix</span><h3 id="passive-replica-weights-heading">Selected index proxies</h3><p>{replica.weights.length} of {data.passive_replica_catalog.length} eligible proxies · long-only · 5% minimum selected weight</p></div>
          {replica.weights.map((weight) => (
            <a href={weight.official_url} target="_blank" rel="noreferrer" key={weight.symbol}>
              <span><b>{weight.symbol}</b><small>{weight.category}</small></span>
              <i><em style={{ width: percent.format(weight.weight) }} /></i>
              <strong>{percent.format(weight.weight)}</strong>
              <ExternalLink size={13} aria-hidden="true" />
            </a>
          ))}
          <dl>
            <div><dt>Training interval</dt><dd>{replica.training_start_date && replica.training_end_date ? `${shortDate(replica.training_start_date)} – ${shortDate(replica.training_end_date)}` : "Unavailable"}</dd></div>
            <div><dt>Training observations</dt><dd>{replica.training_observations}</dd></div>
            <div><dt>Factor-loading RMSE</dt><dd>{ratio.format(diagnostics.factor_loading_rmse)}</dd></div>
            <div><dt>Factor source</dt><dd>{illustrativeDemo ? "Bundled FF5 plus momentum" : replica.factor_source_version ?? "Unavailable"}</dd></div>
            <div><dt>Model formula</dt><dd>{replica.formula_version}</dd></div>
            <div><dt>Catalog version</dt><dd>{replica.catalog_version}</dd></div>
          </dl>
        </aside>
      </div>

      <div className="passive-replica-disclosure">
        <CircleAlert size={17} aria-hidden="true" />
        <p><strong>Research comparison, not an investment recommendation.</strong> {illustrativeDemo ? "The demo portfolio is hypothetical; its security, proxy, and benchmark paths use a fixed observed-return snapshot." : "ETF adjusted returns proxy standard index exposures but do not create an investable custom index."} The replica is a constant-weight daily-rebalanced synthetic mix; it is not buy-and-hold. Residual return is a period geometric difference, not alpha or expected outperformance. No fees, spreads, taxes, lots, or trades are modeled.</p>
      </div>
    </section>
  );
}
