# CRAP hotspot analysis

The repository has one cross-language change-risk report for the production Python and
TypeScript/JavaScript code. It adapts the formula, coverage-first workflow, descending report,
and optional source filtering from [unclebob/crap4clj](https://github.com/unclebob/crap4clj):

```text
CRAP(function) = CC² × (1 - coverage)³ + CC
```

`CC` is cyclomatic complexity and coverage is a fraction between zero and one. Scores at or
below 5 are low, scores above 5 and below 30 are moderate, and scores at or above 30 are high.
A high score is a prioritization signal, not a failing quality gate: reduce the function's
branching, add focused characterization tests, or do both before a risky change.

## Run the report

From the repository root:

```bash
make crap
```

The command always runs both test suites with fresh branch coverage, prints the 30 highest
scores, and writes every scored function to the ignored `.crap/crap-report.json` artifact.
Coverage failures stop the run; high CRAP scores do not.

Filter by case-insensitive path, function, or language fragments using OR semantics:

```bash
make crap CRAP_ARGS="risk market_data --limit 50"
make crap CRAP_ARGS="typescript --limit 0"
```

During report-format development only, reuse the existing coverage artifacts:

```bash
make crap CRAP_ARGS="--skip-tests"
```

That option can be stale, so do not use it for a refactoring decision after source or tests
have changed. The frontend analyzer can also consume an existing Vitest report directly with
`pnpm --dir apps/web crap:analyze`.

## What is measured

- Python scope is `packages/analytics/portfolio_analyst/` and `services/api/app/`. The analyzer
  uses the standard-library AST and coverage.py's executable lines and branch outcomes.
- Frontend scope is production `.js`, `.jsx`, `.ts`, and `.tsx` under `apps/web/src/`. Tests,
  test support, and declarations are excluded. The analyzer uses the TypeScript compiler AST
  and Vitest's V8 statement and branch outcomes.
- Named nested Python functions and frontend callbacks are scored separately. Their bodies do
  not add complexity or coverage credit to the containing function. Python lambdas are also
  scored; because coverage.py is line-based, a same-line lambda and its parent can share that
  line's coverage outcome.
- Python decisions include conditionals, loops, exception handlers, Boolean paths,
  comprehensions, match alternatives and guards, and assertions.
- JavaScript/TypeScript decisions include conditionals, loops, catch handlers, non-default
  switch cases, logical and nullish operators or assignments, and optional-chain segments.

Coverage measures execution, not assertion quality. CRAP also does not measure coupling,
cohesion, mutation-test strength, runtime importance, or financial-model risk. Read the highest
scores alongside the code and the relevant product or reliability contract before choosing a
refactor.
