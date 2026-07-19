import { percent } from "../../lib/format";
import type { DashboardData } from "../../types";
import { RiskMetricHelp } from "./RiskMetricHelp";

export function RiskDecisionStrip({ data }: { data: DashboardData }) {
  const { risk } = data;
  const modeledHoldingCount = data.holdings.filter(
    (holding) => holding.modeled_capital_share != null && holding.risk_contribution != null,
  ).length;
  const largestContributor =
    risk.largest_contributor_symbol && risk.largest_contributor_share != null
      ? `${risk.largest_contributor_symbol} · ${percent.format(risk.largest_contributor_share)}`
      : "—";

  const metrics = [
    {
      label: "Modeled annual volatility",
      help: "How widely the portfolio's returns vary in the model, expressed as a yearly rate. Higher means larger swings.",
      value: risk.modeled_volatility == null ? "—" : percent.format(risk.modeled_volatility),
      note: risk.evidence.status === "historical_adjusted_returns" ? "Based on daily market prices" : "Based on asset-type assumptions",
    },
    {
      label: "Effective risk contributors",
      help: "How many equally important risk contributors would produce the same concentration. Lower means modeled risk is dominated by fewer positions.",
      value: risk.effective_risk_contributors?.toFixed(1) ?? "—",
      note: `${modeledHoldingCount} modeled ${modeledHoldingCount === 1 ? "position" : "positions"}`,
    },
    {
      label: "Largest contributor",
      help: "The position responsible for the largest share of the portfolio's modeled risk.",
      value: largestContributor,
      note:
        risk.largest_contributor_delta == null
          ? "Modeled variance share"
          : formatPercentagePointGap(risk.largest_contributor_delta),
    },
    {
      label: "Modeled value coverage",
      help: "The percentage of total positive portfolio value included in the risk model. Unsupported holdings are left out rather than estimated.",
      value: percent.format(risk.coverage),
      note: "Of total positive portfolio value",
    },
  ];

  return (
    <section className="metric-strip risk-metric-strip" aria-label="Modeled risk summary">
      {metrics.map((metric) => (
        <div className="metric" key={metric.label}>
          <RiskMetricHelp label={metric.label} text={metric.help} />
          <strong>{metric.value}</strong>
          <small>{metric.note}</small>
        </div>
      ))}
    </section>
  );
}

function formatPercentagePointGap(value: number): string {
  const direction = value >= 0 ? "above" : "below";
  return `${Math.abs(value * 100).toFixed(1)} pp ${direction} modeled capital`;
}
