# README publication refresh

Status: Completed
Started: 2026-07-18
Completed: 2026-07-18

## Outcome

Turn the repository landing page into a concise product introduction led by the promise
"See whether your investment portfolio beats passive investing." Keep a concise synthetic-image
placeholder until the visual design is stable, move the local demo before detailed product and
data guidance, move Fidelity extraction instructions into a focused user guide, and align the
GitHub repository description with the same investor-facing voice.

## Non-goals

- Changing analytics, evidence gates, provider integrations, or storage behavior beyond adding
  the missing in-memory synthetic benchmark needed to make the bundled demo complete
- Claiming that the configured benchmark is uniquely appropriate for every investor
- Claiming that the application never contacts external market-data or factor providers
- Publishing private portfolio data, account identifiers, filenames, or browser-session details
- Removing precise analytical, privacy, provider, or licensing language from its source-of-truth
  documentation

## Evidence and constraints

- The landing-page promise should use the user's preferred wording while the supporting copy
  qualifies "passive investing" as a comparable benchmark and keeps risk-adjusted interpretation
  central.
- The application runs locally and never asks for brokerage passwords or places trades. Raw
  Fidelity inputs are parsed locally and discarded, but configured market-data and factor
  providers may receive the limited fields documented in `docs/SECURITY.md`; the README and
  GitHub description must not say "no cloud."
- The bundled demo is synthetic and can be rendered without provider credentials or private
  application state by starting the API against a fresh temporary database. Its synthetic
  benchmark must use the standard alignment and tear-sheet calculations, remain in memory, and
  never enter the provider cache.
- Do not commit a screenshot binary while the visual design is still changing. The placeholder
  must state that the eventual image will use only synthetic data.
- Publication-ready README media may be attached to a fixed, versioned GitHub Release and linked
  from Markdown so changing binaries never enter ordinary Git history. Every animation frame must
  be reviewed because the repository publication-safety checker intentionally scans text, not GIF
  pixels.
- Detailed Fidelity acquisition instructions must remain discoverable without preceding the
  local demo or competing with the product story.

## Milestones

- [x] Audit the current README, documentation map, guided-import UI, privacy boundary, demo
  seeding path, and screenshot tooling.
- [x] Validate a publication-safe synthetic Dashboard capture, then defer the binary asset until
  the visual design is stable.
- [x] Complete the bundled demo with a deterministic in-memory passive benchmark and focused
  regression coverage so a future screenshot matches the default local experience.
- [x] Rewrite and reorder the README around the product promise, visual placeholder, local demo,
  supported questions, concise data summary, privacy, limitations, and developer links.
- [x] Add a focused Fidelity import guide and link it from the README and documentation index.
- [x] Replace placeholder tour content and investor-facing infrastructure language.
- [x] Update the GitHub repository description with the approved product promise and accurate
  local/privacy boundary.
- [x] Pass documentation checks and the complete `make check` harness.

## Acceptance criteria

- The first README sentence is "See whether your investment portfolio beats passive investing."
- A concise screenshot placeholder appears above Quick start and no binary screenshot asset is
  committed.
- Quick start appears before product-detail, data-requirement, privacy, and methodology sections.
- The README contains no extraction walkthrough, Mermaid ingestion diagram, or product-tour
  placeholder table; only the intentional hero screenshot placeholder remains.
- README copy avoids "evidence," "account boundary," and "normalized" where plain investor
  language is accurate; technical source-of-truth documents retain precise terminology.
- A dedicated import guide accurately covers guided and manual setup, the three required Fidelity
  inputs, same-account/date coverage, cash-flow review, and sensitive-data safety.
- The GitHub repository description matches the investor-facing positioning without saying
  "no cloud" or overstating the benchmark comparison.
- A fresh demo exposes an available, visibly synthetic benchmark comparison without configured
  provider credentials, outbound requests, or shared-cache writes.
- `uv run python scripts/check_docs.py` and `make check` pass.

## Decision log

- 2026-07-18: Use the user's preferred lead promise verbatim and qualify it in the following
  sentence rather than lengthening the headline.
- 2026-07-18: Prefer one static PNG of the synthetic Dashboard over a GIF so the first GitHub
  view loads quickly and keeps the active-versus-passive result readable.
- 2026-07-18: At the user's request, defer that static PNG until the visual design is stable so
  repeated binary replacements do not create noisy Git history. Keep a short text placeholder.
- 2026-07-21: Replace the placeholder after the user supplied stable synthetic-demo footage. Keep
  the four GIFs and a derived tear-sheet poster in the fixed `readme-media-v1` GitHub Release,
  commit only their URLs, stack the readable interaction demos, and make the motion-heavy
  tear-sheet tour click-to-play from a static preview.
- 2026-07-21: Preserve `readme-media-v1` after its guided spotlight treatment proved distracting
  in the README. Publish the clean, full-brightness re-recordings as `readme-media-v2` and update
  only the versioned URLs rather than replacing release assets in place.
- 2026-07-18: Say the application runs locally and never requests brokerage credentials or
  places trades; do not say "no cloud" because optional external data providers exist.
- 2026-07-18: Keep a short three-input summary in the README and move acquisition mechanics to a
  user guide that mirrors the in-app setup flow.
- 2026-07-18: The first capture exposed that a fresh demo did not fulfill the product
  specification's "complete interface" promise because its benchmark was unavailable. Add a
  deterministic in-memory passive fallback for demo portfolios and pass it through the
  production benchmark-alignment calculations. Continue to prefer an aligned provider benchmark
  when one is already cached, and do not seed or bypass the provider cache for user data.

## Progress log

- 2026-07-18: Audited the existing landing page, completed investor-first README plan,
  documentation conventions, import UI, local demo behavior, and security/provider boundaries.
- 2026-07-18: Created this execution plan before changing the README or publication assets.
- 2026-07-18: Captured and inspected the unconfigured synthetic Dashboard, found the benchmark
  gap, and expanded the plan before changing demo behavior.
- 2026-07-18: Added the synthetic passive-benchmark fallback, retained cached configured-provider
  precedence, documented the boundary, and added deterministic and seeded-demo regressions.
- 2026-07-18: Validated a 1920×1080 synthetic Dashboard capture with the illustrative label,
  complete comparison, legible navigation, and zero browser-console errors, then excluded the
  binary from the repository at the user's request.
- 2026-07-18: Added an intentional screenshot placeholder, moved Quick start above product
  detail, replaced the placeholder tour and extraction walkthrough, added the Fidelity import
  guide, and completed the investor-facing voice pass.
- 2026-07-18: Updated and verified the live GitHub repository description with the approved
  product promise and local/password/trading boundary.
- 2026-07-18: `make check` passed with 260 Python tests, 23 Fidelity-skill tests, 148 frontend
  tests, formatting, typing, documentation, architecture, API-contract, style, publication-
  safety, production-build, and real-browser smoke checks.
- 2026-07-21: Reviewed all 398 GIF frames and embedded metadata, rejected one OCR false positive
  after inspecting the source frame, published the four animations and derived poster under the
  versioned `readme-media-v1` release, downloaded them back with matching SHA-256 digests, and
  replaced the README placeholder with a qualified hero and interaction tour.
- 2026-07-21: Reviewed all 334 frames from the clean re-recordings, confirmed the absence of
  spotlight effects and sensitive content, published a regenerated poster and four animations
  under `readme-media-v2`, verified their downloaded SHA-256 digests, and switched the README from
  v1 to v2 while retaining the prior release.

## Validation commands

```bash
uv run python scripts/check_docs.py
make check
```

## Remaining external inputs

- A hosted demo URL remains outside the current product boundary.
