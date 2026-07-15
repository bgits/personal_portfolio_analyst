import { ExternalLink } from "lucide-react";
import { percent, ratio } from "../../lib/format";
import type { PassiveReplicaAnalysis } from "../../types";
import { PassiveReplicaPathChart } from "../passive-replica/PassiveReplicaPathChart";

export function PassiveReplicaResult({ replica }: { replica: PassiveReplicaAnalysis }) {
  if (!replica.available || !replica.diagnostics) return null;
  const completePath = replica.full_points.length > 0;

  return (
    <section className="factor-replica-result" aria-labelledby="factor-replica-result-heading">
      <div className="factor-replica-result__heading">
        <div>
          <span>Completed replica</span>
          <h3 id="factor-replica-result-heading">Component weights and complete return path</h3>
          <p>The weights were selected in training and then frozen. The dashed backcast uses that fitted mix before the freeze; only the solid later segment is held out.</p>
        </div>
        <dl>
          <div><dt>Training</dt><dd>{replica.training_observations} observations</dd></div>
          <div><dt>Holdout</dt><dd>{replica.holdout_observations} observations</dd></div>
        </dl>
      </div>

      <div className="factor-replica-result__grid">
        <section className="factor-replica-components" aria-labelledby="factor-replica-components-heading">
          <div>
            <span>Frozen mix</span>
            <h4 id="factor-replica-components-heading">{replica.weights.length} selected proxies</h4>
          </div>
          {replica.weights.map((weight) => (
            <a href={weight.official_url} target="_blank" rel="noreferrer" key={weight.symbol}>
              <span><b>{weight.symbol}</b><small>{weight.category}</small></span>
              <i><em style={{ width: percent.format(weight.weight) }} /></i>
              <strong>{percent.format(weight.weight)}</strong>
              <ExternalLink size={13} aria-hidden="true" />
            </a>
          ))}
          <p>Long-only · selected weights total 100% · 5% minimum selected weight</p>
        </section>

        <figure className="factor-replica-timeseries" aria-labelledby="factor-replica-timeseries-heading">
          <figcaption>
            <span>{completePath ? "Full-history performance" : "Held-out time series"}</span>
            <h4 id="factor-replica-timeseries-heading">Portfolio, passive replica, and SPY</h4>
            <p>Holdout tracking error {percent.format(replica.diagnostics.holdout_tracking_error)} · Correlation {ratio.format(replica.diagnostics.holdout_correlation)} · validation statistics exclude the backcast</p>
          </figcaption>
          <PassiveReplicaPathChart replica={replica} height={260} />
        </figure>
      </div>
    </section>
  );
}
