# Personal Portfolio Analyst

**See whether your investment portfolio beats passive investing.**

Personal Portfolio Analyst is a private, local dashboard for self-directed Fidelity investors.
It compares your results with a passive benchmark, then shows whether the difference held up
after volatility, drawdowns, concentration, and other risks.

The app never asks for your Fidelity password, never places trades, and clearly labels missing
data, assumptions, estimates, and unsupported results.

> Personal Portfolio Analyst is a research and decision-support tool, not investment advice.

![An illustrative portfolio dashboard comparing active results with a passive benchmark](https://github.com/bgits/personal_portfolio_analyst/releases/download/readme-media-v2/verdict-dashboard.gif)

*Illustrative results from the bundled hypothetical demo, not investor results, forecasts, or
recommendations.*

## Quick start

```bash
make setup
make dev
```

Open `http://127.0.0.1:5173`. Two complete hypothetical historical portfolios are included so you
can explore performance, risk, passive comparison, and rebalancing before adding any Fidelity
data. Their narrow observed-return snapshots are bundled and require no market-data account or
network request.

## See it in action

Every scene below uses the bundled hypothetical demo. Missing results, modeling assumptions, and
comparison limits remain visible in the interface.

### Compare passive at the same modeled risk

Match SPY to the portfolio's modeled volatility, then compare the resulting historical paths.

![Matching SPY to an illustrative portfolio's modeled volatility and comparing the resulting paths](https://github.com/bgits/personal_portfolio_analyst/releases/download/readme-media-v2/risk-matched-spy.gif)

### See how your views change the modeled mix

Add an expected-return view and confidence level to see how the modeled allocation responds.

![Entering a QQQ return view and recalculating a modeled maximum-Sharpe allocation](https://github.com/bgits/personal_portfolio_analyst/releases/download/readme-media-v2/black-litterman-views.gif)

### Tour the complete performance report

Review comparative charts, period returns, drawdowns, and risk metrics without hiding unavailable
or unsupported results. Select the preview to play the full tour.

[![Performance-report preview with passive-replica metrics and comparative charts](https://github.com/bgits/personal_portfolio_analyst/releases/download/readme-media-v2/performance-tear-sheet-poster.png)](https://github.com/bgits/personal_portfolio_analyst/releases/download/readme-media-v2/performance-tear-sheet.gif)

Read the [Performance report guide](docs/performance-report.md) for a section-by-section tour of
the charts, decision metrics, passive-replica evidence, and unavailable-result gates.

## What can it tell me?

- Did my portfolio outperform after accounting for deposits and withdrawals?
- Was any additional return worth the additional risk?
- Which holdings drove return, risk, and concentration?
- What styles and characteristics does the portfolio lean toward?
- Could a simpler passive mix have produced a similar historical result?
- Which results are measured, estimated, partial, or unavailable?

## How it works

1. Add your current positions, daily account values, and account activity from Fidelity.
2. Confirm anything the app was not sure about, such as transfers.
3. Compare your portfolio with a passive benchmark across performance and risk.

## Getting your Fidelity data in

The primary analysis needs three pieces of information from the same Fidelity account or account
group:

| What you provide | What it is used for |
| --- | --- |
| Current Positions CSV | Holdings, weights, and concentration |
| Pasted BalanceHistory response JSON already in your possession | Performance over time |
| Activity & Orders CSVs covering the same period | Deposits, withdrawals, and transfers |

Manual import is the only supported Fidelity setup path. The app processes the JSON you paste and
files you select from your device; it does not access an authenticated Fidelity session. See the
[Fidelity import guide](docs/fidelity-import.md) for accepted inputs and the compliance boundary.

## Privacy and boundaries

- You obtain Fidelity files directly and select them yourself; the app never collects passwords
  or verification codes and does not control or observe your Fidelity session.
- The app does not automate trades and cannot place or execute orders.
- Original uploads are checked on your device and discarded by default.
- The account history, holdings, and analysis needed by the dashboard stay in its local database.
- Optional market-data services are contacted only when you configure them; their limited data-
  sharing boundaries are documented in [Security and privacy](docs/SECURITY.md).
- Missing information, unsupported holdings, exclusions, assumptions, and failed analyses remain
  visible instead of being filled with guesses.
- Any future automated Fidelity integration requires Fidelity's written authorization or an
  approved Fidelity Access integration.
- The two included demos are always visibly hypothetical. Their fixed security, SPY, and
  passive-proxy paths are reconstructed from bundled observed adjusted returns; bundled public
  FF5-plus-momentum returns support the passive comparison. The constructed portfolios are not
  investor accounts, representative results, forecasts, or recommendations.
- An optional third demo can be built from your own fixed allocation by setting
  `PORTFOLIO_CUSTOM_DEMO_ALLOCATION` (for example `BDMIX:0.4,AQMIX:0.3,BPLSX:0.3`),
  `PORTFOLIO_CUSTOM_DEMO_INITIAL_VALUE`, and `PORTFOLIO_CUSTOM_DEMO_NAME` before starting the
  application. Symbols outside the bundled snapshot are fetched once from Tiingo over the same
  fixed window and cached locally; they are never bundled with the repository. The result is
  the same quarterly-rebalanced hypothetical simulation and is labeled as such.
- With a market-data key configured, a demo portfolio's analysis window can be changed from the
  Performance or Overview heading. Fund history for the chosen span is fetched once from Tiingo
  into a separate local cache, trimmed to the dates every fund and SPY share, and the demo is
  re-simulated over it; Reset returns to the fixed bundled span.
- The Performance page of a demo has a what-if mix panel: edit starting weights for held and
  candidate assets, add leverage with an explicit borrow rate, and the quarterly-rebalanced path
  is re-simulated over the active window and compared with the stored mix and SPY. Nothing is saved.
- A "Find the smoothest mix" search in that panel, and a "Smoothest ride" preset on the
  Rebalance frontier, look for the starting mix with the lowest ulcer index over the active
  window, with every assumption and the search's limits stated.
- Rebalance Lab can add candidate assets (tickers you do not hold) to the historical efficient
  frontier. Their price history is fetched once from the configured market-data source and cached
  locally; candidates enter at 0% weight, never change the Risk page, and are listed with a reason
  whenever they cannot share the frontier's exact price dates.
- A documented provider-record correction registry (`services/api/app/market_data/corrections.py`)
  overrides individual distribution records that an issuer document contradicts. Corrections apply
  only to custom-demo symbols fetched at runtime, never to bundled snapshots or account data, and
  every applied correction is disclosed on the dashboard with its source.

## Current limitations

- Reliable performance comparisons require complete daily account history and a complete review
  of deposits, withdrawals, and transfers.
- Some assets cannot be modeled or may be excluded from a particular analysis.
- Historical results and scenarios are not forecasts.
- Tax effects are not modeled.
- Transition scenarios are research comparisons, not trade instructions.
- One benchmark may not represent every portfolio equally well.
- Style and risk results can be partial when the available information does not cover every
  holding or characteristic.

## How this was built: Codex + GPT-5.6

Over the eight-day build documented here, this product was developed through a sustained
human–Codex engineering workflow: **119 commits across 175 substantive Codex sessions**, using
the **GPT-5.6 model family throughout**, organized by **45 versioned execution plans** that served
as durable agent memory, with a validation harness that grew from **17 Python tests plus two
frontend tests to 480 total tests**.

The repository itself is the working memory: [`AGENTS.md`](AGENTS.md) maps agents to narrow
sources of truth, plans live in [`docs/exec-plans/`](docs/exec-plans/), and `make check` turns
every learned lesson into an executable gate. When Codex reviewed Fidelity's terms of service,
it helped retire its own most ambitious data-access feature—and added
[a mechanical check](scripts/check_fidelity_access_compliance.py) so it cannot return.

**Full account:** [How Codex was used to build Personal Portfolio Analyst](docs/CODEX_PROJECT_HISTORY.md)

## Developer documentation

- [Architecture](ARCHITECTURE.md)
- [Product specification](docs/product-specs/v1-dashboard.md)
- [Import formats](docs/product-specs/v1-dashboard.md#inputs)
- [Analytics and reliability methodology](docs/RELIABILITY.md)
- [Style-factor methodology](docs/factor-methodology.md)
- [Provider configuration](docs/provider-configuration.md)
- [Local operations](docs/operations.md)
- [Security and privacy](docs/SECURITY.md)
- [Contributing](CONTRIBUTING.md)

## License and data rights

The original project code, documentation, and synthetic fixtures are licensed under the
[GNU Affero General Public License, version 3 only](LICENSE). Modified versions used to provide
the application over a network must offer their corresponding source to those users.

The two bundled third-party return snapshots are excluded from the AGPL. Their source
attribution and redistribution boundary are documented in [Notices](NOTICE.md) and
[License scope](LICENSE-SCOPE.md). Do not redistribute those snapshots without independently
confirming the necessary provider rights. The project does not claim ownership of brokerage
inputs supplied by a user or of the user's underlying financial facts.
