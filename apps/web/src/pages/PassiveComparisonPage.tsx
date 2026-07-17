import { PassiveReplicaBuilder } from "../components/factors/PassiveReplicaBuilder";
import { PassiveReplicaComparison } from "../components/performance/PassiveReplicaComparison";
import type { DashboardData } from "../types";

export function PassiveComparisonPage({
  data,
  onData,
}: {
  data: DashboardData;
  onData: (data: DashboardData) => void;
}) {
  return (
    <div className="page-enter passive-comparison-page">
      <section className="page-heading">
        <div>
          <span>Passive comparison</span>
          <h1>Could passive do the same job?</h1>
          <p>Build and inspect a governed index-proxy mix separately from the configured broad-market benchmark.</p>
        </div>
      </section>
      <PassiveReplicaBuilder data={data} onData={onData} />
      <PassiveReplicaComparison data={data} />
    </div>
  );
}
