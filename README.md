# Personal Portfolio Analyst

**See whether your stock-picking decisions added value, or whether a simpler passive portfolio
would have done as well or better.**

Personal Portfolio Analyst is a private, local application for self-directed Fidelity
investors. Add your positions, balance history, and activity exports; review any ambiguous
money movements; then compare your portfolio with a benchmark across performance, risk,
concentration, style exposure, and a historical passive alternative.

The app never asks for your Fidelity password, never places trades, and clearly labels missing
data, assumptions, estimates, and unsupported results.

> Personal Portfolio Analyst is a research and decision-support tool, not investment advice.

[Try the local demo](#quick-start) · [Run locally](#quick-start) ·
[See how it works](#how-it-works)

> **Visual placeholder:** Add a publication-ready dashboard screenshot or short GIF made only
> with the bundled synthetic portfolio. Never use private or customer portfolio data here.

## What can it help me understand?

- Did my portfolio outperform after accounting for deposits and withdrawals?
- Was any additional return accompanied by additional risk?
- Which holdings drove the portfolio's return and risk?
- Where is the portfolio concentrated?
- What styles and characteristics does the portfolio lean toward?
- Could a simpler passive mix have produced a similar historical result?
- Which results are observed, estimated, partial, or unavailable?

## How it works

1. Export positions, balance history, and activity data from Fidelity.
2. Add the files locally.
3. Review duplicate holdings and ambiguous money movements.
4. Confirm that the evidence covers the same account and period.
5. Compare performance, risk, exposures, and passive alternatives.

## What data is required?

| Evidence | Why it is needed | Required? |
| --- | --- | --- |
| Positions export | Current holdings and weights | Yes |
| BalanceHistory response | Daily account values | Yes for daily performance |
| Activity & Orders exports | Deposits, withdrawals, and transfers | Yes for cash-flow-aware returns |
| Monthly history template | Reduced legacy analysis | Optional |

Use the same account boundary for all three primary inputs. Activity exports should cover the
entire BalanceHistory period without gaps.

```mermaid
flowchart LR
    F["Fidelity"] --> P["Portfolio → Positions → Download CSV"]
    F --> B["Portfolio Summary → Balance chart → DevTools Response JSON"]
    F --> A["Activity & Orders → Custom range → Download CSV"]
    P --> L["Add locally"]
    B --> L
    A --> L
    L --> R["Review and confirm evidence"]
    R --> C["Compare active and passive outcomes"]
```

- **Positions:** Open **Portfolio → Positions**, select the intended account or account group,
  confirm that the holdings table is populated, and choose **Download** from the table actions.
- **Balance history:** Open **Portfolio Summary** and find the Balance card. In browser DevTools,
  choose **Network → Fetch/XHR**, filter for `BalanceHistory`, switch the chart to its longest
  range, select the successful request, and copy only its **Response** JSON. Never copy request
  headers, cookies, variables, or cURL commands.
- **Activity:** Open **Activity & Orders** for the same account. Choose a custom date range,
  keep every activity category enabled, and select **Download → Download as CSV**. Fidelity
  exports cover up to 365 days, so longer histories need contiguous files.

The exact parser and evidence contracts live in the
[V1 dashboard specification](docs/product-specs/v1-dashboard.md#inputs).

## Privacy and boundaries

- You sign in to Fidelity yourself; the app never collects passwords or MFA codes.
- The app does not automate brokerage login and cannot place or execute trades.
- Raw uploads are parsed in memory and discarded by default.
- Normalized portfolio and analysis records stay in the local application database.
- Missing evidence, unsupported holdings, exclusions, assumptions, and failed analyses remain
  visible instead of being filled with guesses.
- The included demo portfolio and committed fixtures are synthetic and visibly illustrative.

See [Security and privacy](docs/SECURITY.md) for the complete data-handling and deployment
boundary.

## Product tour

The application is organized around the questions an investor asks, not the order in which
the analytics are calculated.

| View | What it shows | Visual status |
| --- | --- | --- |
| Dashboard | The active-versus-passive decision summary and current portfolio snapshot | Synthetic screenshot placeholder |
| Performance / Strategy Tear Sheet | Growth, benchmark-relative results, drawdowns, and supporting statistics | Synthetic screenshot placeholder |
| Risk / Portfolio | Concentration, modeled risk, holding contributions, and disclosed exclusions | Synthetic screenshot placeholder |
| Style & exposures / Factors | Portfolio characteristics, evidence coverage, and unavailable factors | Synthetic screenshot placeholder |
| Passive comparison | A historical passive alternative, freeze boundary, and held-out comparison | Synthetic screenshot placeholder |
| Transition plan / Rebalance | Constrained what-if allocations and their stated assumptions | Synthetic screenshot placeholder |
| Data & assumptions | Sources, capabilities, methodology, revisions, and limitations | Synthetic screenshot placeholder |

All tour images must be captured from the bundled synthetic portfolio before publication.

## Quick start

```bash
make setup
make dev
```

Open `http://127.0.0.1:5173`. The app creates an illustrative portfolio on first run so you
can explore the complete interface before importing private data.

## Current limitations

- Some analyses require complete daily account history and complete cash-flow review.
- Some assets cannot be modeled or may be excluded from a particular analysis.
- Historical results and scenarios are not forecasts.
- Tax effects are not modeled.
- Transition scenarios are research comparisons, not trade instructions.
- One benchmark may not represent every portfolio equally well.
- Style and risk results can be partial when the available evidence does not cover every
  holding or characteristic.

## Developer documentation

- [Architecture](ARCHITECTURE.md)
- [Data model and storage](ARCHITECTURE.md#storage)
- [Import formats](docs/product-specs/v1-dashboard.md#inputs)
- [Analytics and reliability methodology](docs/RELIABILITY.md)
- [Style-factor methodology](docs/factor-methodology.md)
- [Provider configuration](docs/provider-configuration.md)
- [Local operations](docs/operations.md)
- [CRAP hotspot analysis](docs/crap-analysis.md)
- [Security and privacy](docs/SECURITY.md)
- [Product specification](docs/product-specs/v1-dashboard.md)
- [Contributing](CONTRIBUTING.md)
