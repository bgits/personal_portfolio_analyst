# Open-source code licensing

Status: Completed
Started: 2026-07-21
Completed: 2026-07-21

## Outcome

License the original Personal Portfolio Analyst code, documentation, and synthetic fixtures
under `AGPL-3.0-only`, expose the source and license from the application, and define an explicit
boundary around third-party datasets, user financial facts, dependencies, and trademarks.

## Non-goals

- Granting or representing rights in Tiingo or Kenneth R. French data
- Replacing the bundled return snapshots in this change
- Creating a hosted service, terms of service, privacy policy, or investment-advice framework
- Performing a complete transitive dependency-license audit

## Evidence and constraints

- The application is a complete React and FastAPI network application rather than an embeddable
  analytics library, so network copyleft matches the intended transparency boundary.
- Git history lists one author identity under two email addresses, simplifying the initial
  copyright-owner decision.
- The repository contained no root software license before this work.
- The bundled market and factor snapshots are separate data works whose upstream
  redistribution rights are not established by a repository-owner packaging decision.
- Financial and provider disclaimers remain separate from the software license.

## Milestones

- [x] Add the canonical, unmodified GNU AGPL version 3 text and declare version 3 only.
- [x] Add copyright, data, user-output, dependency, and trademark scope notices.
- [x] Declare `AGPL-3.0-only` in Python and frontend package metadata.
- [x] Expose source, license, and data notices from the interactive application.
- [x] Replace the demo-export acknowledgement with explicit confirmation of documented rights.
- [x] Add a licensing consistency check to the repository harness.

## Acceptance criteria

- `LICENSE` matches the canonical GNU AGPL version 3 text byte for byte.
- The repository states `AGPL-3.0-only` without silently opting into future versions.
- Both bundled third-party CSVs are explicitly outside the code license.
- The web application gives remote users a durable source and license link.
- Package metadata, notices, README copy, and the harness agree.
- The complete `make check` validation passes.

## Progress log

- 2026-07-21: Reviewed product, security, provider, dependency, and distribution boundaries.
- 2026-07-21: Implemented the license, notices, metadata, UI disclosure, export guard, and
  regression harness.

## Decision log

- 2026-07-21: Use `AGPL-3.0-only` because hosted modifications should preserve source access and
  the application is not intended as a permissively embeddable library.
- 2026-07-21: Keep third-party data outside the AGPL rather than implying that the code owner can
  relicense provider data.
- 2026-07-21: Keep unresolved provider permission as a separate inactive release plan so code
  licensing can be complete without describing data redistribution as complete.

## Validation commands

- `make licensing-check`
- `make check`

## Remaining external inputs

None for the code-license implementation. Third-party data permission or replacement is tracked
in `docs/exec-plans/inactive/third-party-data-redistribution.md`.
