# Performance report guide

The Performance report helps answer a harder question than “Did the portfolio go up?” It compares
the portfolio with the configured passive proxy, then shows whether any return edge survived a
closer look at volatility, drawdowns, benchmark sensitivity, consistency, and missing evidence.

Every screenshot below uses the bundled **Demo High Return Low Sharpe** scenario for the fixed
July 3, 2023 through July 10, 2026 report period. The portfolio is hypothetical. Its security,
benchmark, and passive-proxy paths are reconstructed from the repository's fixed, attributed
observed-return snapshots; the results are not investor results, forecasts, or recommendations.

![The Performance report heading, all-history period, hypothetical-history badge, section index, and beginning of the passive-replica comparison](https://github.com/bgits/personal_portfolio_analyst/releases/download/performance-guide-v1/performance-overview.png)

*The heading fixes the evidence period and keeps the hypothetical status visible before the report
shows a result.*

## A useful reading order

1. Confirm the report period, benchmark, and evidence status.
2. Compare compounded growth over identical dates.
3. Read the seven decision metrics together instead of choosing one favorable statistic.
4. Inspect drawdowns and rolling behavior to see what the full-period summary hides.
5. Use the evidence gates to identify calculations the available inputs cannot support.

The **Growth chart range** control changes only the dated Growth charts. Key statistics and the
precomputed tables remain tied to the full evidence period, so a shorter chart window never
silently changes the report's headline statistics.

## Could a small passive mix reproduce the behavior?

![Passive-replica holdout diagnostics, the portfolio and frozen replica paths, and the selected index proxy](https://github.com/bgits/personal_portfolio_analyst/releases/download/performance-guide-v1/passive-replica.png)

**Question answered:** Did the portfolio exhibit behavior that a small, rules-based mix of broad
index proxies could reproduce?

The app fits a long-only mix on an earlier training interval, freezes its weights, and evaluates
those same weights on later observations. The dashed replica line is an in-sample backcast; the
solid line is the independent holdout. The freeze boundary prevents later returns from changing
the selected mix.

The holdout diagnostics describe different aspects of resemblance:

- **Tracking error** measures the annualized variability of portfolio-minus-replica daily returns;
  lower means the paths stayed closer.
- **Correlation** measures daily co-movement; a high value does not mean the ending wealth matched.
- **R-squared** is squared correlation and is a descriptive fit statistic, not proof of causality.
- **Residual return** is the period geometric portfolio-minus-replica wealth difference. It is not
  alpha or expected outperformance.

The replica is a synthetic, constant-weight, daily-rebalanced comparison. It is not a buy-and-hold
portfolio or an investable custom index, and it does not include fees, spreads, taxes, lots, or
trades. The broad benchmark is also a proxy; neither comparison is uniquely right for every
investor.

## Growth and the decision metrics

![Cumulative portfolio, replica, and SPY return paths beside the full-period performance metric catalog](https://github.com/bgits/personal_portfolio_analyst/releases/download/performance-guide-v1/growth-and-key-statistics.png)

**Question answered:** Did the portfolio finish ahead, and what risk or benchmark dependence came
with that result?

The first chart compounds every reviewed daily return interval and rebases all comparable paths to
the same starting wealth. The regular scale makes percentage gaps direct. The following true-log
wealth view gives equal visual space to equal proportional changes, which can make early and late
growth rates easier to compare.

The metric catalog keeps the benchmark, passive replica, and strategy in one view. The seven core
decision metrics lead; supporting diagnostics follow. Search, pinning, and reordering change only
the presentation. They never recalculate a value or remove an evidence gate.

This demo illustrates why the page does not treat the highest ending line as a verdict. The
strategy finishes ahead of SPY over the full period, but its displayed Sharpe ratio is lower, its
annualized volatility is higher, and its maximum drawdown is deeper. A positive return edge can
therefore coexist with weaker risk-adjusted evidence.

Passive-replica full-period metrics mix an in-sample backcast before the freeze date with a later
holdout. The dated scope above the table makes that mixed evidence explicit; the dedicated passive
section retains the holdout-only validation statistics.

## Compare growth at the same realized volatility

![The portfolio rescaled to SPY realized volatility beside supporting full-period diagnostics](https://github.com/bgits/personal_portfolio_analyst/releases/download/performance-guide-v1/volatility-matched-growth.png)

**Question answered:** Would the growth comparison still look favorable if the portfolio and the
chosen passive reference had the same observed variability?

The control can match the portfolio return series to SPY or to the replica index's realized sample
volatility, then compounds the scaled portfolio returns. The SPY and replica reference paths remain
unchanged. This is an ex-post comparison over the same historical evidence—not an investable
leverage strategy, forecast, alpha estimate, or recommendation.

## Calendar behavior

![Calendar-year portfolio and benchmark returns with the shared-bin monthly-return distribution](https://github.com/bgits/personal_portfolio_analyst/releases/download/performance-guide-v1/calendar-behavior.png)

**Question answered:** Was the result broad-based across periods, or concentrated in a small
number of unusually strong intervals?

Annual bars show portfolio and benchmark returns side by side. An asterisk marks a partial first or
current calendar year; partial periods remain visible but are excluded from complete-period
averages. The monthly histogram uses identical backend-defined bins for both series so different
binning cannot create a misleading visual comparison.

Farther down this section, the active-return path sums daily portfolio-minus-benchmark arithmetic
differences. It is a path diagnostic, not the full-period geometric active-return metric in the
catalog.

## Rolling risk and efficiency

![Rolling beta and rolling volatility charts beside supporting return-period diagnostics](https://github.com/bgits/personal_portfolio_analyst/releases/download/performance-guide-v1/rolling-diagnostics.png)

**Question answered:** Did benchmark sensitivity, volatility, or risk-adjusted efficiency change
materially through time?

Short and long beta windows expose regime changes that one full-period beta can hide. Rolling
volatility and Sharpe compare the portfolio and benchmark across identical 126-observation
windows; rolling return retains a 252-observation strategy view. These are observation counts, not
promises about exact calendar-month or calendar-year spans.

Rolling windows overlap, so adjacent points are not independent evidence. Sharpe-family metrics
also use the disclosed fixed 4% annual effective risk-free assumption rather than a sourced daily
risk-free series.

## Drawdown depth and recovery

![The five deepest strategy drawdown episodes and the strategy's underwater path](https://github.com/bgits/personal_portfolio_analyst/releases/download/performance-guide-v1/drawdowns.png)

**Question answered:** How deep were observed losses from prior peaks, and how long did recovery
take?

The episode chart shades the five deepest strategy drawdowns against the compounded wealth path.
The underwater chart measures the distance below the prior peak on every date. Maximum drawdown is
the most negative observed peak-to-trough result; a value closer to zero is shallower. Completed
episodes show their recovery date, while an episode still open at the final observation is never
presented as recovered.

These are historical path diagnostics, not stress-test limits or estimates of the worst possible
future loss.

## Monthly pattern and observed ranges

![The geometric active monthly-return heatmap, horizon quantiles, trailing returns, and worst drawdown table](https://github.com/bgits/personal_portfolio_analyst/releases/download/performance-guide-v1/return-distribution.png)

**Question answered:** How were active outcomes distributed across months and across independent
return horizons?

Each heatmap cell is the strategy's monthly compounded wealth divided by benchmark monthly wealth
minus one. Positive and negative values remain printed, and partial periods retain an asterisk, so
the meaning does not depend on color alone.

The horizon ranges use independent daily, weekly, monthly, quarterly, and yearly observations.
Whiskers show observed minima and maxima; the teal band shows the interquartile range. These
empirical ranges and the best/worst-period tables describe this sample. They do not assign future
probabilities.

## Evidence gates and unavailable results

![Available and unavailable Performance evidence gates, including the fixed risk-free assumption and missing target-return and trade evidence](https://github.com/bgits/personal_portfolio_analyst/releases/download/performance-guide-v1/methodology-and-gates.png)

**Question answered:** Which claims can the attached inputs actually support?

Green gates identify available evidence or an explicit assumption. Amber gates keep unsupported
calculations visible and name what is missing. In this demo, the aligned target-return gate is
missing, so Sortino, Omega, and rolling Sortino remain unavailable. Historical exposure and trade
evidence is also absent, so time in market, Kelly criterion, and risk of ruin are not inferred from
account values or return observations.

An unavailable result is not zero and is not evidence that the portfolio did well or poorly. It is
a boundary on what the report can responsibly claim.

## The seven decision metrics

No single metric answers the active-versus-passive question. Read these together and retain the
same benchmark and evidence interval throughout.

| Metric | What it measures | How to interpret it |
| --- | --- | --- |
| Return edge vs benchmark | Full-period portfolio wealth divided by benchmark wealth minus one over identical dates | Positive means the portfolio compounded to more wealth. It is not annualized alpha or a forecast. |
| Alpha (annualized) | Arithmetic Jensen alpha annualized over 252 return periods using the fixed 4% assumption | Positive means the sample return exceeded what estimated benchmark sensitivity explained. It remains benchmark- and model-dependent. |
| Sharpe ratio | Annualized mean daily excess return divided by sample volatility | Higher means more observed excess return per unit of total variability. It does not isolate downside risk. |
| Maximum drawdown | Largest observed peak-to-trough decline in compounded wealth | Closer to zero is shallower. It describes the worst episode in the sample, not the worst possible loss. |
| Annualized volatility | Sample daily-return variability multiplied by the square root of 252 | Lower means a steadier observed path, but lower volatility is not automatically a better outcome. |
| Information ratio | Mean arithmetic daily active return divided by tracking error, annualized | Positive and higher indicates a more consistent historical edge relative to the selected benchmark. |
| Beta | Sample covariance with the benchmark divided by benchmark sample variance | Above one indicates greater estimated benchmark sensitivity; beta is context, not inherently favorable or unfavorable. |

## Supporting diagnostics by question

The remaining catalog is intentionally broad, but it is easier to use when grouped by the question
being investigated:

- **How much did the portfolio earn?** CAGR, cumulative return, expected-period returns, and
  trailing returns describe absolute growth over different horizons.
- **Was growth efficient?** Calmar, recovery factor, probabilistic Sharpe, and Treynor compare
  return with selected risk or benchmark dimensions. Each has its own evidence assumptions.
- **How benchmark-like was it?** Correlation, R-squared, rolling beta, and active-return statistics
  describe co-movement and relative behavior; they do not establish causality.
- **What did the downside look like?** Current and average drawdown, ulcer index, historical VaR,
  expected shortfall, tail ratio, skew, and excess kurtosis describe the observed loss path and
  distribution. They are empirical, not parametric forecasts.
- **How consistent were return intervals?** Positive-period rates, average up/down months,
  gain-to-pain, payoff, profit factor, and streaks count return observations—not investor trades.
- **What is deliberately unavailable?** Target-return-, exposure-, and trade-dependent metrics
  remain gated until their required evidence exists; the application does not fill those gaps with
  guesses.

For exact calculation and data gates, see the [product specification](product-specs/v1-dashboard.md#benchmark-comparison-performance-report)
and [analytics and reliability methodology](RELIABILITY.md).
