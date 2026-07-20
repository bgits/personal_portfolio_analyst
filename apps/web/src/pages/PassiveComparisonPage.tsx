import { PassiveReplicaBuilder } from "../components/factors/PassiveReplicaBuilder";
import { PassiveReplicaComparison } from "../components/performance/PassiveReplicaComparison";
import type {
  DashboardData,
  PassiveLeverageAnalysis,
  PassiveLeverageRequest,
} from "../types";

export function PassiveComparisonPage({
  data,
  onData,
  onRunPassiveLeverage,
}: {
  data: DashboardData;
  onData: (data: DashboardData) => void;
  onRunPassiveLeverage?: (
    request: PassiveLeverageRequest,
    signal: AbortSignal,
  ) => Promise<PassiveLeverageAnalysis>;
}) {
  const comparisonReady = data.passive_replica.available
    && data.passive_replica.diagnostics !== null;

  return (
    <div className="page-enter passive-comparison-page">
      <section className="page-heading">
        <div>
          <span>Passive comparison</span>
          <h1>Could passive do the same job?</h1>
          <p>Build a mix of index funds designed to resemble your portfolio&apos;s investment style, then compare it with your usual benchmark.</p>
        </div>
      </section>
      {comparisonReady && (
        <PassiveReplicaComparison data={data} onRunPassiveLeverage={onRunPassiveLeverage} />
      )}
      <PassiveReplicaBuilder data={data} onData={onData} />
      {!comparisonReady && (
        <PassiveReplicaComparison data={data} onRunPassiveLeverage={onRunPassiveLeverage} />
      )}
    </div>
  );
}
