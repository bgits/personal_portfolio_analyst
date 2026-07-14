import { formatDays, percent, shortDate, signedPercent } from "../../lib/format";
import { tearSheetStatusLabel } from "../../lib/tearSheet";
import type {
  TearSheetCalendarReturn,
  TearSheetDistribution,
  TearSheetDrawdown,
  TearSheetExtreme,
  TearSheetTrailingReturn,
} from "../../types";

export function TrailingReturnsTable({ returns }: { returns: TearSheetTrailingReturn[] }) {
  if (!returns.length) return <div className="section-empty">Trailing return windows are unavailable.</div>;
  return (
    <div className="table-scroll report-table-scroll" tabIndex={0} aria-label="Scrollable trailing return table">
      <table className="report-table">
        <caption className="sr-only">Trailing portfolio return windows and their evidence status</caption>
        <thead>
          <tr><th scope="col">Window</th><th scope="col">Coverage</th><th scope="col">Observations</th><th scope="col" className="number-cell">Return</th></tr>
        </thead>
        <tbody>
          {returns.map((item) => (
            <tr key={item.key}>
              <th scope="row">
                {item.label}
                {item.annualized && !item.label.toLowerCase().includes("annualized") && (
                  <span className="table-qualifier">Annualized</span>
                )}
              </th>
              <td>
                {item.start_date && item.end_date
                  ? <><strong>{shortDate(item.start_date)}</strong><span>to {shortDate(item.end_date)}</span></>
                  : <span>{item.detail}</span>}
                {item.start_date && item.end_date && item.status !== "available" && (
                  <span>{item.detail}</span>
                )}
              </td>
              <td>{item.observations}</td>
              <td className="number-cell">
                {item.status === "available" && item.return_value != null
                  ? <strong>{signedPercent.format(item.return_value)}</strong>
                  : <><strong>Not available</strong><span>{tearSheetStatusLabel(item.status)}</span></>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function DrawdownPeriodsTable({ drawdowns }: { drawdowns: TearSheetDrawdown[] }) {
  if (!drawdowns.length) return <div className="section-empty">No drawdown episodes were identified.</div>;
  return (
    <div className="table-scroll report-table-scroll" tabIndex={0} aria-label="Scrollable worst drawdown table">
      <table className="report-table drawdown-table">
        <caption className="sr-only">Worst portfolio drawdown periods</caption>
        <thead>
          <tr><th scope="col">Started</th><th scope="col">Trough</th><th scope="col">Recovered</th><th scope="col" className="number-cell">Depth</th><th scope="col" className="number-cell">Duration</th></tr>
        </thead>
        <tbody>
          {drawdowns.map((item) => (
            <tr key={`${item.started}-${item.trough}`}>
              <td>{shortDate(item.started)}</td>
              <td>{shortDate(item.trough)}<span>{formatDays(item.days_to_trough)} to trough</span></td>
              <td>{item.recovered ? shortDate(item.recovered) : <strong className="ongoing-label">Ongoing</strong>}{item.recovery_days != null && <span>{formatDays(item.recovery_days)} to recover</span>}</td>
              <td className="number-cell negative"><strong>{signedPercent.format(item.depth)}</strong></td>
              <td className="number-cell">{formatDays(item.total_days)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function AnnualReturnsTable({ returns }: { returns: TearSheetCalendarReturn[] }) {
  if (!returns.length) return <div className="section-empty">Calendar-year returns are unavailable.</div>;
  return (
    <div className="table-scroll report-table-scroll" tabIndex={0} aria-label="Scrollable calendar-year return table">
      <table className="report-table annual-return-table">
        <caption className="sr-only">Calendar-year portfolio returns</caption>
        <thead><tr><th scope="col">Year</th><th scope="col">Coverage</th><th scope="col">Observations</th><th scope="col" className="number-cell">Return</th></tr></thead>
        <tbody>
          {returns.map((item) => (
            <tr key={item.period_end}>
              <th scope="row">{item.year}{item.is_partial && <sup>*</sup>}</th>
              <td>{item.is_partial ? "Partial year" : "Full year"}<span>Ends {shortDate(item.period_end)}</span></td>
              <td>{item.observations}</td>
              <td className={item.return_value < 0 ? "number-cell negative" : "number-cell positive"}><strong>{signedPercent.format(item.return_value)}</strong></td>
            </tr>
          ))}
        </tbody>
      </table>
      {returns.some((item) => item.is_partial) && <p className="table-note">* Partial first or current calendar year</p>}
    </div>
  );
}

export function ExtremesTable({ extremes }: { extremes: TearSheetExtreme[] }) {
  if (!extremes.length) return <div className="section-empty">Period extremes are unavailable.</div>;
  return (
    <div className="table-scroll report-table-scroll" tabIndex={0} aria-label="Scrollable period extremes table">
      <table className="report-table extremes-table">
        <caption className="sr-only">Best and worst return observations by period horizon</caption>
        <thead><tr><th scope="col">Horizon</th><th scope="col">Direction</th><th scope="col">Period end</th><th scope="col" className="number-cell">Return</th></tr></thead>
        <tbody>
          {extremes.map((item) => (
            <tr key={`${item.horizon}-${item.direction}`}>
              <th scope="row">{item.horizon}</th>
              <td>{item.direction === "best" ? "Best" : "Worst"}</td>
              <td>{shortDate(item.period_end)}{item.is_partial && <span>Partial period</span>}</td>
              <td className={item.return_value < 0 ? "number-cell negative" : "number-cell positive"}><strong>{signedPercent.format(item.return_value)}</strong></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function position(value: number, minimum: number, maximum: number): number {
  if (minimum === maximum) return 50;
  return ((value - minimum) / (maximum - minimum)) * 100;
}

type AvailableDistribution = TearSheetDistribution & {
  status: "available";
  minimum: number;
  q1: number;
  median: number;
  q3: number;
  maximum: number;
};

function isAvailableDistribution(item: TearSheetDistribution): item is AvailableDistribution {
  return item.status === "available"
    && item.minimum != null
    && item.q1 != null
    && item.median != null
    && item.q3 != null
    && item.maximum != null;
}

export function DistributionRanges({ distributions }: { distributions: TearSheetDistribution[] }) {
  if (!distributions.length) return <div className="section-empty">Return quantiles are unavailable.</div>;
  const usable = distributions.filter(isAvailableDistribution);
  const minimum = usable.length ? Math.min(...usable.map((item) => item.minimum)) : 0;
  const maximum = usable.length ? Math.max(...usable.map((item) => item.maximum)) : 0;

  return (
    <div className="distribution-ranges" role="list" aria-label="Return distribution quantiles">
      {distributions.map((item) => {
        if (!isAvailableDistribution(item)) {
          return (
            <div className="distribution-row distribution-row--unavailable" role="listitem" key={item.horizon}>
              <div><strong>{item.label}</strong><span>{item.observations} observation{item.observations === 1 ? "" : "s"}</span></div>
              <p>{item.detail}</p>
            </div>
          );
        }
        const whiskerStart = position(item.minimum, minimum, maximum);
        const whiskerEnd = position(item.maximum, minimum, maximum);
        const boxStart = position(item.q1, minimum, maximum);
        const boxEnd = position(item.q3, minimum, maximum);
        const median = position(item.median, minimum, maximum);
        const label = `${item.label}: ${item.observations} observations; minimum ${percent.format(item.minimum)}, first quartile ${percent.format(item.q1)}, median ${percent.format(item.median)}, third quartile ${percent.format(item.q3)}, maximum ${percent.format(item.maximum)}.`;
        return (
          <div className="distribution-row" role="listitem" key={item.horizon} aria-label={label}>
            <div><strong>{item.label}</strong><span>{item.observations} observations</span></div>
            <div className="quantile-track" aria-hidden="true">
              <i className="quantile-whisker" style={{ left: `${whiskerStart}%`, width: `${whiskerEnd - whiskerStart}%` }} />
              <i className="quantile-box" style={{ left: `${boxStart}%`, width: `${Math.max(boxEnd - boxStart, 1)}%` }} />
              <i className="quantile-median" style={{ left: `${median}%` }} />
            </div>
            <div className="quantile-values"><span>{signedPercent.format(item.minimum)}</span><strong>{signedPercent.format(item.median)}</strong><span>{signedPercent.format(item.maximum)}</span></div>
          </div>
        );
      })}
    </div>
  );
}
