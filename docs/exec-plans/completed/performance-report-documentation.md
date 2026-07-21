# Performance report documentation

Status: Completed
Started: 2026-07-21
Completed: 2026-07-21

## Outcome

Add a durable, investor-facing guide to the Performance report without turning the repository
landing page into a long manual. The README will retain its concise product tour and link to a
new section-by-section guide. That guide will pair publication-safe screenshots from one bundled
hypothetical portfolio with explanations of the investor question each chart or metric answers,
how to read it, and the limits of the evidence.

The screenshot workflow will be reproducible: it will start the production application against a
fresh temporary database, resolve the intended synthetic demo by name, use a fixed browser
viewport, wait for deterministic page readiness, and capture governed page regions into an
untracked output directory. Approved static assets will follow the repository's existing
versioned-media publication convention.

## Non-goals

- Changing Performance analytics, page behavior, evidence gates, or application styling
- Publishing private investor data, browser-session state, local paths, or provider credentials
- Replacing the in-product metric definitions or duplicating every diagnostic as a long glossary
- Presenting historical results, the passive replica, or volatility matching as forecasts,
  recommendations, alpha, or uniquely correct passive alternatives
- Adding more auto-playing README animation or committing unstable capture output by default

## Evidence and constraints

- `README.md` already contains a static performance poster linked to a clean, click-to-play tour;
  the remaining gap is durable explanation rather than another landing-page animation.
- `docs/DESIGN.md` assigns Performance the full historical-analysis workspace and requires the
  passive replica, growth, metric catalog, calendar, rolling, drawdown, distribution, and
  methodology evidence to remain available in the long report.
- `docs/product-specs/v1-dashboard.md` governs chart meaning, the seven decision metrics,
  benchmark atomicity, unavailable states, the fixed 4% risk-free assumption, and the distinction
  between presentation-only Growth ranges and full-period statistics.
- The bundled `Demo High Return Low Sharpe` scenario is deliberately useful for showing why raw
  return alone does not settle the active-versus-passive decision. It uses hypothetical portfolio
  construction and bundled observed-return snapshots and must remain visibly labeled.
- Publication assets must follow the existing immutable GitHub Release convention. Every image
  requires manual pixel review because the repository publication-safety checker scans tracked
  text rather than screenshot contents.
- Capture artifacts must stay under `output/playwright/` and outside tracked documentation paths.

## Milestones

- [x] Add a repository-owned capture command that builds or uses the production application,
  starts it with a fresh temporary database, selects the intended demo deterministically, captures
  stable Performance regions at a fixed viewport, records provenance and checksums, and cleans up
  all temporary processes and data.
- [x] Capture and manually inspect a concise set of static Performance images covering the passive
  replica, growth and key statistics, volatility matching, calendar behavior, rolling diagnostics,
  drawdowns, distribution, and methodology/evidence gates.
- [x] Publish approved images under a fixed versioned media location, verify the downloaded bytes
  against the inspected originals, and avoid mutable or broken documentation URLs.
- [x] Add `docs/performance-report.md` with a page-order tour, useful alt text and captions, core
  metric explanations, supporting-diagnostic groupings, and evidence limitations that agree with
  the product specification and interface.
- [x] Link the guide from the existing README performance tour and `docs/index.md` without moving
  developer detail into the investor-facing landing-page hierarchy.
- [x] Verify GitHub-width legibility, local Markdown links, publication safety, screenshot
  provenance, browser console health, and the complete `make check` harness.

## Acceptance criteria

- Every screenshot uses the same visibly hypothetical scenario and report period.
- Every explanatory claim preserves the benchmark, evidence, and modeling boundaries.
- The README adds only a concise guide link rather than the complete walkthrough.
- The capture command succeeds from declared project dependencies and records reproducible output.
- Documentation, publication-safety, browser, and full repository validation pass.

## Progress log

- 2026-07-21: Audited the README, documentation map, Performance component hierarchy, metric
  ordering, product specification, design direction, existing browser smoke harness, demo seeding,
  and versioned README-media publication decisions.
- 2026-07-21: Chose a dedicated guide plus a concise README link and selected the bundled
  `Demo High Return Low Sharpe` scenario as the single explanatory capture state.
- 2026-07-21: Created this active execution plan before implementing documentation or media
  capture changes.
- 2026-07-21: Added `make performance-docs-media` and a Playwright-CLI capture script. A production
  build against a fresh temporary database resolved the named demo, captured nine fixed
  1600×1000 reduced-motion views, recorded provenance and checksums, and reported no browser
  console errors.
- 2026-07-21: Inspected the contact sheet and every original-resolution frame. OCR review found no
  private path, credential, account identifier, or customer-data text; one `@` match was chart
  noise. Every frame retained the illustrative-demo context.
- 2026-07-21: Published the nine reviewed PNGs to the immutable `performance-guide-v1` GitHub
  Release and downloaded them again. Every downloaded SHA-256 digest matched its inspected local
  source.
- 2026-07-21: Added the investor-facing Performance guide, linked it below the existing README
  tour and from the documentation index, and added the capture command to the repository map.
- 2026-07-21: `make performance-docs-media` passed end to end on a second fresh database; every
  regenerated PNG digest matched the corresponding `performance-guide-v1` release asset. The
  capture process explicitly clears external market-data and factor-provider configuration so it
  cannot substitute network evidence for the bundled synthetic-demo state.
- 2026-07-21: `make check` passed with 303 Python tests, 177 frontend tests, lint, typing,
  documentation, architecture, API-contract, frontend-style, Fidelity-access, publication-safety,
  production-build, and real-browser smoke checks.

## Decision log

- 2026-07-21: Keep the existing README performance poster and click-to-play tour. Put the deeper
  chart and metric explanation in `docs/performance-report.md` so the landing page remains a
  concise product introduction.
- 2026-07-21: Use static PNG section captures for close reading. Keep explanations in Markdown
  instead of baking annotations into images so copy remains accessible and independently editable.
- 2026-07-21: Explain all seven governed decision metrics individually, then group supporting
  diagnostics by investor question rather than reproducing a fifty-plus-row glossary.
- 2026-07-21: Reuse the repository's fixed GitHub Release pattern for approved media and retain
  capture scripts and manifests as the reproducibility source of truth.
- 2026-07-21: Publish all nine section captures under `performance-guide-v1`; do not publish the
  generated contact sheet, OCR review text, manifest, browser state, or temporary database.

## Validation commands

```bash
make performance-docs-media
uv run python scripts/check_docs.py
make publication-check
make check
```

## Remaining external inputs

None.
