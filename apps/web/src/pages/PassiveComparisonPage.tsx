import { PassiveReplicaComparison } from "../components/performance/PassiveReplicaComparison";
import type { DashboardData } from "../types";

export function PassiveComparisonPage({
  data,
  onOpenExposures,
}: {
  data: DashboardData;
  onOpenExposures: () => void;
}) {
  return (
    <div className="page-enter passive-comparison-page">
      <section className="page-heading">
        <div>
          <span>Passive comparison</span>
          <h1>Historical passive replica</h1>
          <p>Inspect the governed frozen-weight replica separately from the configured broad-market benchmark.</p>
        </div>
        {!data.passive_replica.available && (
          <button className="primary-button" type="button" onClick={onOpenExposures}>
            Open Factors to build
          </button>
        )}
      </section>
      <PassiveReplicaComparison data={data} />
    </div>
  );
}
