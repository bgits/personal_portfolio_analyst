# Third-party demo-data redistribution

Status: Inactive — provider permission or replacement dataset not yet selected
Started: 2026-07-21
Inactivated: 2026-07-21

## Outcome

Make every public or downstream repository distribution independently authorized by either
documenting written redistribution rights for both bundled return snapshots or replacing them
with data that carries a clear compatible redistribution license.

## Non-goals

- Treating attribution or a repository-owner acknowledgement as provider permission
- Weakening demo analytical gates or presenting synthetic paths as observed returns
- Publishing credentials, raw provider responses, or a general-purpose market dataset
- Expanding the hosted or multi-tenant product boundary

## Evidence and constraints

- `demo_market_returns.csv` is normalized from Tiingo adjusted-close data.
- Tiingo's published documentation says its ordinary individual and commercial plans do not
  permit redistribution and directs redistributors to obtain separate permission.
- `demo_factor_returns.csv` comes from the Kenneth R. French Data Library, whose pages display
  copyright notices but did not expose an express redistribution license during this review.
- Removing or replacing either file changes the clone-complete offline demo and requires product,
  analytical, documentation, and test updates.
- The software license explicitly excludes both files but cannot itself cure upstream rights.

## Milestones

- [ ] Obtain written redistribution terms for the narrow Tiingo-derived snapshot or choose a
  licensed or synthetic replacement.
- [ ] Obtain written redistribution terms for the French factor snapshot or choose a licensed or
  synthetic replacement.
- [ ] Record the permitted uses, attribution, retention, transformation, and redistribution
  conditions without committing confidential contracts.
- [ ] Update or replace both snapshots, related source labels, documentation, and tests.
- [ ] Complete an external legal review before describing the repository as ready for unrestricted
  public redistribution.

## Acceptance criteria

- Every committed data observation has documented redistribution provenance.
- `NOTICE.md`, `LICENSE-SCOPE.md`, provider documentation, and application labels state the same
  rights and attribution boundary.
- A clean clone retains a complete and analytically valid demo without an unauthorized dataset.
- `make check` passes after the selected data strategy is implemented.

## Progress log

- 2026-07-21: Identified the distinction between owner approval and upstream permission.
- 2026-07-21: Excluded both datasets from AGPL, strengthened the export guard, and deferred the
  product-changing provider-or-replacement choice.

## Decision log

- 2026-07-21: Do not remove the two files as part of the code-license change because doing so
  would materially remove the offline demo without an agreed replacement.
- 2026-07-21: Treat both datasets as unresolved rather than assuming that transformed returns or
  public download access create redistribution rights.

## Validation commands

- `make licensing-check`
- `make publication-check`
- `make check`

## Remaining external inputs

- Written provider permission or a user decision to replace the Tiingo-derived snapshot
- Written source permission or a user decision to replace the French factor snapshot
- External legal review of the selected public-distribution boundary
