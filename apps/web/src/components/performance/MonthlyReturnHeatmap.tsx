import type { CSSProperties } from "react";
import { monthName, signedPercent } from "../../lib/format";
import type { TearSheetCalendarComparison, TearSheetCalendarReturn } from "../../types";

const MONTHS = Array.from({ length: 12 }, (_, index) => index + 1);

function heatStyle(value: number): CSSProperties {
  const alpha = Math.min(0.42, 0.1 + Math.abs(value) * 1.8);
  return {
    backgroundColor: value < 0
      ? `rgba(166, 91, 80, ${alpha})`
      : `rgba(13, 118, 110, ${alpha})`,
  };
}

export function MonthlyReturnHeatmap({ returns }: { returns: TearSheetCalendarReturn[] }) {
  const monthly = returns.filter((item) => item.month != null);
  if (!monthly.length) {
    return <div className="section-empty">Monthly returns need at least one completed return interval.</div>;
  }

  const years = [...new Set(monthly.map((item) => item.year))].sort((a, b) => a - b);
  const values = new Map(monthly.map((item) => [`${item.year}-${item.month}`, item]));

  return (
    <div className="heatmap-scroll" tabIndex={0} aria-label="Scrollable monthly return heatmap">
      <table className="return-heatmap report-table" aria-label="Monthly returns by calendar year">
        <caption className="sr-only">
          Signed monthly return values. An asterisk marks a partial calendar month.
        </caption>
        <thead>
          <tr>
            <th scope="col">Year</th>
            {MONTHS.map((month) => <th scope="col" key={month}>{monthName(month)}</th>)}
          </tr>
        </thead>
        <tbody>
          {years.map((year) => (
            <tr key={year}>
              <th scope="row">{year}</th>
              {MONTHS.map((month) => {
                const item = values.get(`${year}-${month}`);
                if (!item) {
                  return <td className="heatmap-cell heatmap-cell--empty" key={month} aria-label={`${monthName(month)} ${year}: unavailable`}>—</td>;
                }
                const formatted = signedPercent.format(item.return_value);
                const partial = item.is_partial ? ", partial period" : "";
                return (
                  <td
                    className={item.return_value < 0 ? "heatmap-cell heatmap-cell--negative" : "heatmap-cell heatmap-cell--positive"}
                    key={month}
                    style={heatStyle(item.return_value)}
                    aria-label={`${monthName(month)} ${year}: ${formatted}${partial}`}
                  >
                    {formatted}{item.is_partial && <sup aria-hidden="true">*</sup>}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {monthly.some((item) => item.is_partial) && <p className="table-note">* Partial calendar period</p>}
    </div>
  );
}

export function MonthlyActiveReturnHeatmap({ comparisons }: { comparisons: TearSheetCalendarComparison[] }) {
  const monthly = comparisons.filter((item) => item.month != null);
  if (!monthly.length) {
    return <div className="section-empty">Monthly active returns require a completely aligned benchmark.</div>;
  }

  const years = [...new Set(monthly.map((item) => item.year))].sort((a, b) => a - b);
  const values = new Map(monthly.map((item) => [`${item.year}-${item.month}`, item]));

  return (
    <div className="heatmap-scroll" tabIndex={0} aria-label="Scrollable geometric active monthly return heatmap">
      <table className="return-heatmap report-table" aria-label="Geometric active monthly returns by calendar year">
        <caption className="sr-only">
          Signed geometric active monthly returns, calculated as strategy wealth divided by benchmark wealth minus one. An asterisk marks a partial calendar month.
        </caption>
        <thead>
          <tr>
            <th scope="col">Year</th>
            {MONTHS.map((month) => <th scope="col" key={month}>{monthName(month)}</th>)}
          </tr>
        </thead>
        <tbody>
          {years.map((year) => (
            <tr key={year}>
              <th scope="row">{year}</th>
              {MONTHS.map((month) => {
                const item = values.get(`${year}-${month}`);
                if (!item) {
                  return <td className="heatmap-cell heatmap-cell--empty" key={month} aria-label={`${monthName(month)} ${year}: unavailable`}>—</td>;
                }
                const value = item.geometric_active_return;
                const formatted = signedPercent.format(value);
                const partial = item.is_partial ? ", partial period" : "";
                return (
                  <td
                    className={value < 0 ? "heatmap-cell heatmap-cell--negative" : "heatmap-cell heatmap-cell--positive"}
                    key={month}
                    style={heatStyle(value)}
                    aria-label={`${monthName(month)} ${year}: ${formatted} geometric active return${partial}`}
                  >
                    {formatted}{item.is_partial && <sup aria-hidden="true">*</sup>}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {monthly.some((item) => item.is_partial) && <p className="table-note">* Partial calendar period</p>}
    </div>
  );
}
