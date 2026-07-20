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
  return (
    <div className="page-enter passive-comparison-page">
      <section className="page-heading">
        <div>
          <span>Passive comparison</span>
          <h1>Could passive do the same job?</h1>
          <p>Build a mix of index funds designed to resemble your portfolio&apos;s investment style, then compare it with your usual benchmark.</p>
        </div>
      </section>
      <PassiveReplicaBuilder data={data} onData={onData} />
      <PassiveReplicaComparison data={data} onRunPassiveLeverage={onRunPassiveLeverage} />
    </div>
  );
}
