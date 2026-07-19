# Style-factor methodology

Style-factor analysis describes the current portfolio's observable characteristics and
evidence gaps. It is a research aid for understanding tilts and testing constrained scenarios;
it is not a forecast, a source of expected returns, or factor-risk attribution.

The model uses ten named characteristics: beta, size, momentum, residual volatility,
liquidity, value, growth, quality, leverage, and dividend yield.

## Evidence paths

The Factors view starts compilation only when the investor chooses **Generate factor
analysis**. Dashboard reads use stored normalized results and never start provider work.

Evidence is selected in this order:

1. A configured normalized provider, when present.
2. The in-process public-source compiler when a backend Tiingo key is configured.
3. A reviewed normalized factor-profile CSV as an advanced attachment path.

Every generated holding receives an explicit result for all ten characteristics. A result is
`direct_characteristic`, `returns_based`, or `unavailable`; missing evidence is never converted
to zero or filled with a model guess.

## Direct price characteristics

Subject to factor-specific observation and validation gates, Tiingo adjusted prices, raw
prices, volume, distributions, and split factors can support:

- Beta
- 12-minus-1 momentum
- Residual volatility
- Dollar-volume liquidity
- Trailing dividend yield

Price data alone does not establish complete point-in-time size, value, growth, quality, or
leverage evidence. Fund descriptions and fee fields are not holdings look-through evidence.

## Returns-based evidence

When direct evidence is unavailable, a versioned Kenneth R. French five-factor plus momentum
regression may supply eligible returns-based beta, size, value, quality, momentum, or residual-
volatility evidence.

The regression requires at least 252 identical return intervals, a full-rank design, finite
inputs, and a latest aligned return no more than 62 calendar days before the holdings snapshot.
The source manifest uses the newest observation eligible for that snapshot and cannot look
ahead to later downloaded data.

The methodology does not relabel the Fama–French investment factor, CMA, as growth. Returns do
not establish leverage. Growth, leverage, short histories, ineligible assets, and unmapped
evidence remain explicitly unavailable without a governed direct source.

## Scores and coverage

Generated scores are robust normalized units relative to comparable covered holdings in the
current portfolio. They are not centered on a market or benchmark universe. The portfolio
score is holding-weighted over covered value.

For every characteristic, the interface reports:

- Direct-evidence portfolio weight
- Returns-based portfolio weight
- Unavailable portfolio weight
- Source and formula lineage
- Eligible source date and retrieval date

A partially covered score describes covered holdings only. It receives no policy-band status
and cannot be presented as a complete portfolio exposure. Analysis is ready when at least one
current-holding characteristic is usable; that does not imply that a factor-based rebalance is
ready.

Reviewed provided-model scores follow their supplied lineage and require profiles covering
100% of positive portfolio value, with an exposure date no more than 31 calendar days from the
holdings snapshot.

## Scenario gates

A scoped factor transition requires 100% evidence for every characteristic the investor
enables and at least one compatible destination the investor explicitly approves. Eligible
destinations are supported current fund or cash holdings or reviewed completion profiles.
Current holdings are never approved automatically.

Strict full-model readiness requires complete evidence for all ten characteristics, canonical
instrument routing, a governed completion sleeve, and every existing scenario gate. A solver
failure or any post-solve violation returns no target weights.

Factor covariance, security-specific risk, governed factor returns, and fund look-through are
separate evidence contracts. Without them, the application cannot calculate factor-risk shares
or claim a complete institutional risk model.

## Model and licensing boundaries

Reviewed style-factor evidence begins at `style_factor_proxy_v1`; generated tiered public-
source evidence uses `style_factor_proxy_v3`. These are unlicensed proxy models. They are not:

- Licensed MSCI Barra data or official Barra output
- Official or market-universe z-scores
- Historical factor results or factor returns
- Expected returns, factor premia, or forecasts
- Factor covariance, specific risk, or factor-risk attribution
- Product recommendations or trade instructions

The historical passive replica is a separate held-out research comparison. It estimates
historical factor loadings, freezes a governed long-only ETF-proxy mix, and evaluates the later
period. It does not use current portfolio-relative factor scores as ETF targets and is not a
custom index or recommendation.

## Related documentation

- [Provider configuration](provider-configuration.md)
- [Reliability and analytical guardrails](RELIABILITY.md#factor-and-passive-replica-data-gates)
- [V1 product specification](product-specs/v1-dashboard.md#automated-style-factor-compilation)
- [Tiered factor evidence plan](exec-plans/inactive/tiered-factor-evidence.md)
- [Passive factor replica plan](exec-plans/completed/passive-factor-replica.md)
