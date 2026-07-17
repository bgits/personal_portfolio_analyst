# Harness-engineering adoption

Source: [Harness engineering: leveraging Codex in an agent-first world](https://openai.com/index/harness-engineering/)

The repository applies the article's operational principles through concrete,
versioned controls:

- `AGENTS.md` is a compact map into deeper repository-owned knowledge.
- Product, design, architecture, security, reliability, and quality decisions have
  explicit owners under `docs/`.
- Complex work uses execution plans with progress and decision logs.
- `make setup`, `make dev`, `make check`, and `make crap` provide reproducible setup,
  observability, validation, and change-hotspot paths.
- Dependency direction and knowledge-file presence are mechanically checked.
- Typed boundaries make untrusted financial inputs legible before analysis.
- Corrections become tests, documentation, or lint rules rather than conversational
  memory.
- `docs/QUALITY_SCORE.md` records current gaps so unfinished work remains visible.

This is a small application, so the harness stays intentionally compact. It does
not add orchestration infrastructure without a demonstrated repository need.
