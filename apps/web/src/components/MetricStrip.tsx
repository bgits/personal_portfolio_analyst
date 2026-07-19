import { currency, percent } from "../lib/format";
import type { DashboardData } from "../types";

export function MetricStrip({ data }: { data: DashboardData }) {
  const metrics = [
    { label: "Account value", value: currency.format(data.concentration.total_value), note: "Latest holdings snapshot" },
    { label: "Largest position", value: percent.format(data.concentration.largest_weight), note: data.concentration.largest_symbol },
    { label: "Effective holdings", value: data.concentration.effective_holdings.toFixed(1), note: `${data.concentration.holding_count} line items` },
    {
      label: "Modeled volatility",
      value: data.risk.modeled_volatility == null ? "—" : percent.format(data.risk.modeled_volatility),
      note: data.risk.available ? (data.risk.evidence.status === "historical_adjusted_returns" ? "Based on daily market prices" : "Based on asset-type assumptions") : "Unavailable",
    },
    {
      label: "Risk contributors",
      value: data.risk.effective_risk_contributors?.toFixed(1) ?? "—",
      note: `${percent.format(data.risk.coverage)} value coverage`,
    },
  ];
  return (
    <section className="metric-strip" aria-label="Portfolio summary">
      {metrics.map((metric) => (
        <div className="metric" key={metric.label}>
          <span>{metric.label}</span>
          <strong>{metric.value}</strong>
          <small>{metric.note}</small>
        </div>
      ))}
    </section>
  );
}
