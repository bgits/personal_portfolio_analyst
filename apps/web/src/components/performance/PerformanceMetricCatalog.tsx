import { formatTearSheetValue } from "../../lib/format";
import { tearSheetStatusLabel } from "../../lib/tearSheet";
import type { TearSheetMetric } from "../../types";

function groupLabel(value: string): string {
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

export function PerformanceMetricCatalog({ metrics }: { metrics: TearSheetMetric[] }) {
  const groups = new Map<string, TearSheetMetric[]>();
  metrics.forEach((metric) => {
    groups.set(metric.group, [...(groups.get(metric.group) ?? []), metric]);
  });

  if (!metrics.length) {
    return <div className="section-empty">Detailed performance metrics are unavailable.</div>;
  }

  return (
    <div className="metric-catalog">
      {[...groups.entries()].map(([group, items]) => (
        <section className="metric-catalog-group" key={group} aria-labelledby={`metric-group-${group}`}>
          <h3 id={`metric-group-${group}`}>{groupLabel(group)}</h3>
          <dl>
            {items.map((metric) => (
              <div className={metric.status === "available" ? "metric-catalog-row" : "metric-catalog-row metric-catalog-row--unavailable"} key={metric.key}>
                <dt>
                  <strong>{metric.label}</strong>
                  <span>{metric.detail}</span>
                </dt>
                <dd>
                  <strong>{formatTearSheetValue(metric.value, metric.format)}</strong>
                  {metric.status !== "available" && <span>{tearSheetStatusLabel(metric.status)}</span>}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      ))}
    </div>
  );
}
