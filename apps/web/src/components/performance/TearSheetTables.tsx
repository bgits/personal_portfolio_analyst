import { formatDays, percent, shortDate, signedPercent } from "../../lib/format";
import { hideMarketDataVendor } from "../../lib/presentationCopy";
import { tearSheetStatusLabel } from "../../lib/tearSheet";
import type {
  TearSheetCalendarReturn,
  TearSheetCalendarComparison,
  TearSheetDistribution,
  TearSheetDrawdown,
  TearSheetExtreme,
  TearSheetTrailingReturn,
} from "../../types";

function trailingValue(item?: TearSheetTrailingReturn) {
  if (!item || item.status !== "available" || item.return_value == null) {
    return <><strong>—</strong>{item && <span>{tearSheetStatusLabel(item.status)}</span>}</>;
  }
  return <strong>{signedPercent.format(item.return_value)}</strong>;
}

export function TrailingReturnsTable({
  returns,
  benchmarkReturns = [],
  strategyLabel = "Strategy",
  benchmarkLabel = "Benchmark",
}: {
  returns: TearSheetTrailingReturn[];
  benchmarkReturns?: TearSheetTrailingReturn[];
  strategyLabel?: string;
  benchmarkLabel?: string;
}) {
  if (!returns.length) return <div className="section-empty">Trailing return windows are unavailable.</div>;
  const benchmarkByKey = new Map(benchmarkReturns.map((item) => [item.key, item]));
  return (
    <div className="table-scroll report-table-scroll" tabIndex={0} aria-label="Scrollable trailing return table">
      <table className="report-table comparison-return-table">
        <caption className="sr-only">Trailing return windows comparing benchmark and strategy</caption>
        <thead>
          <tr><th scope="col">Window</th><th scope="col" className="number-cell">{benchmarkLabel}</th><th scope="col" className="number-cell">{strategyLabel}</th></tr>
        </thead>
        <tbody>
          {returns.map((item) => (
            <tr key={item.key}>
              <th scope="row">
                {item.label}
                {item.annualized && !item.label.toLowerCase().includes("annualized") && (
                  <span className="table-qualifier">Annualized</span>
                )}
                <span>{item.observations} strategy observations</span>
                {item.status !== "available" && <span>{hideMarketDataVendor(item.detail)}</span>}
              </th>
              <td className="number-cell">{trailingValue(benchmarkByKey.get(item.key))}</td>
              <td className="number-cell">{trailingValue(item)}</td>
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
      <table className="report-table drawdown-table comparison-rail-table">
        <caption className="sr-only">Worst portfolio drawdown periods</caption>
        <thead>
          <tr><th scope="col">Started</th><th scope="col">Recovered</th><th scope="col" className="number-cell">Depth</th><th scope="col" className="number-cell">Days</th></tr>
        </thead>
        <tbody>
          {drawdowns.map((item) => (
            <tr key={`${item.started}-${item.trough}`}>
              <td>{shortDate(item.started)}<span>Trough {shortDate(item.trough)}</span></td>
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

export function AnnualComparisonTable({
  comparisons,
  strategyLabel,
  benchmarkLabel,
}: {
  comparisons: TearSheetCalendarComparison[];
  strategyLabel: string;
  benchmarkLabel: string;
}) {
  if (!comparisons.length) return <div className="section-empty">Calendar-year comparison is unavailable.</div>;
  return (
    <div className="table-scroll report-table-scroll" tabIndex={0} aria-label="Scrollable calendar-year comparison table">
      <table className="report-table annual-comparison-table comparison-rail-table" aria-label={`End-of-year returns comparing ${benchmarkLabel} and ${strategyLabel}`}>
        <caption className="sr-only">Calendar-year benchmark and strategy returns with relative outcome.</caption>
        <thead><tr><th scope="col">Year</th><th scope="col" className="number-cell">Benchmark</th><th scope="col" className="number-cell">Strategy</th><th scope="col" className="number-cell">Mult.</th><th scope="col">Won</th></tr></thead>
        <tbody>
          {comparisons.map((item) => (
            <tr key={item.period_end}>
              <th scope="row">{item.year}{item.is_partial && <sup>*</sup>}</th>
              <td className={item.benchmark_return < 0 ? "number-cell negative" : "number-cell positive"}>{signedPercent.format(item.benchmark_return)}</td>
              <td className={item.strategy_return < 0 ? "number-cell negative" : "number-cell positive"}>{signedPercent.format(item.strategy_return)}</td>
              <td className="number-cell">{item.multiplier == null ? "—" : `${item.multiplier.toFixed(2)}×`}</td>
              <td><span className={`comparison-outcome comparison-outcome--${item.outcome}`}>{item.outcome === "won" ? "Yes" : item.outcome === "lost" ? "No" : "Tie"}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
      {comparisons.some((item) => item.is_partial) && <p className="table-note">* Partial first or current calendar year</p>}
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
              <p>{hideMarketDataVendor(item.detail)}</p>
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
