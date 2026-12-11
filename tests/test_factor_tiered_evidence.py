import json
import sqlite3
from contextlib import closing
from datetime import date, datetime

import pytest
from app.factor_data.fingerprint import holdings_fingerprint
from app.factor_data.orchestration import factor_model_readiness
from app.repo import PortfolioRepository
from portfolio_analyst.analysis.factors import (
    analyze_factor_model,
    default_factor_policy,
    optimize_factor_transition,
)
from portfolio_analyst.ingest.factors import validate_factor_evidence
from portfolio_analyst.types import (
    FACTOR_KEYS,
    FactorCompilationProgress,
    FactorEstimate,
    FactorEvidenceCoverage,
    FactorModelEvidence,
    FactorSourceReference,
    Holding,
    PortfolioRecord,
    SecurityFactorProfile,
)
from pydantic import ValidationError

AS_OF = date(2026, 7, 10)
SOURCE = FactorSourceReference(
    source_label="Synthetic public evidence",
    source_version="fixture-v1",
    as_of_date=AS_OF,
    retrieved_at=datetime(2026, 7, 10, 12, 0),
)


def estimate(
    key: str,
    value: float | None,
    tier: str = "direct_characteristic",
) -> FactorEstimate:
    unavailable = tier == "unavailable"
    return FactorEstimate(
        key=key,
        value=value,
        tier=tier,
        source_label=SOURCE.source_label,
        source_version=SOURCE.source_version,
        as_of_date=None if unavailable else AS_OF,
        observation_start_date=(date(2025, 7, 10) if tier == "returns_based" else None),
        observation_end_date=(AS_OF if tier == "returns_based" else None),
        observation_count=0 if unavailable else 252,
        formula_version="fixture-formula-v1",
        reason_code="source_unavailable" if unavailable else None,
        reason="No trustworthy estimate was available." if unavailable else None,
    )


def profile(
    symbol: str,
    *,
    overrides: dict[str, tuple[float | None, str]] | None = None,
    profile_kind: str = "holding",
) -> SecurityFactorProfile:
    values = {key: (0.0, "direct_characteristic") for key in FACTOR_KEYS}
    values.update(overrides or {})
    return SecurityFactorProfile(
        symbol=symbol,
        name=symbol,
        profile_kind=profile_kind,
        instrument_kind="fund" if profile_kind == "completion_sleeve" else "equity",
        sector="Diversified core" if profile_kind == "completion_sleeve" else "Technology",
        theme="Diversified core" if profile_kind == "completion_sleeve" else "Digital growth",
        country="United States",
        factor_estimates=[estimate(key, *values[key]) for key in FACTOR_KEYS],
    )


def evidence(profiles: list[SecurityFactorProfile]) -> FactorModelEvidence:
    return FactorModelEvidence(
        model_id="style_factor_proxy_v3",
        source_label="Synthetic tiered model",
        as_of_date=AS_OF,
        benchmark="Synthetic broad benchmark",
        centering="Synthetic centered units",
        profiles=profiles,
        origin="compiled_provider",
        formula_version="tiered-fixture-v1",
        schema_version=2,
        source_manifest=[SOURCE],
    )


def holdings() -> list[Holding]:
    return [
        Holding(symbol="AAA", name="Alpha", quantity=1, market_value=70),
        Holding(symbol="BBB", name="Beta", quantity=1, market_value=30),
    ]


def test_factor_estimate_enforces_available_and_unavailable_lineage() -> None:
    with pytest.raises(ValidationError, match="cannot contain a value"):
        estimate("beta", 1.0, "unavailable")
    with pytest.raises(ValidationError, match="require a value"):
        FactorEstimate(
            key="beta",
            tier="direct_characteristic",
            source_label="Synthetic",
            source_version="v1",
            formula_version="v1",
        )
    with pytest.raises(ValidationError, match="date range"):
        FactorEstimate(
            key="beta",
            value=1.0,
            tier="returns_based",
            source_label="Synthetic",
            source_version="v1",
            as_of_date=AS_OF,
            observation_count=252,
            formula_version="v1",
        )


def test_estimate_backed_profiles_require_every_factor_once() -> None:
    estimates = [estimate(key, 0.0) for key in FACTOR_KEYS[:-1]]
    with pytest.raises(ValidationError, match="missing dividend_yield"):
        SecurityFactorProfile(
            symbol="AAA",
            name="Alpha",
            profile_kind="holding",
            sector="Technology",
            theme="Growth",
            country="US",
            factor_estimates=estimates,
        )


def test_partial_scores_normalize_covered_holdings_and_withhold_policy_status() -> None:
    model = evidence(
        [
            profile("AAA", overrides={"beta": (1.0, "direct_characteristic")}),
            profile(
                "BBB",
                overrides={
                    "beta": (None, "unavailable"),
                    "momentum": (2.0, "returns_based"),
                },
            ),
        ]
    )

    result = analyze_factor_model(AS_OF, holdings(), model)

    assert result.available is True
    assert result.gate == "partial_coverage"
    assert result.coverage == pytest.approx(0.97)
    assert "benchmark-centered" not in result.detail
    assert "tiered" in result.methodology.casefold()
    beta = next(item for item in result.exposures if item.key == "beta")
    assert beta.available is True
    assert beta.gate == "partial_coverage"
    assert beta.score_scope == "covered_holdings_only"
    assert beta.score == pytest.approx(1.0)
    assert beta.status is None
    assert beta.coverage.covered_weight == pytest.approx(0.7)
    assert beta.coverage.direct_weight == pytest.approx(0.7)
    assert beta.coverage.unavailable_weight == pytest.approx(0.3)
    assert beta.coverage.unavailable_holdings == 1
    momentum = next(item for item in result.exposures if item.key == "momentum")
    assert momentum.gate == "ready"
    assert momentum.score == pytest.approx(0.6)
    assert momentum.status == "above_band"
    assert momentum.coverage.direct_weight == pytest.approx(0.7)
    assert momentum.coverage.returns_based_weight == pytest.approx(0.3)
    assert momentum.positive_drivers[0].evidence_kind == "returns_based"
    assert result.source_manifest == [SOURCE]


def test_fully_unavailable_factor_remains_visible_without_a_score() -> None:
    unavailable = {"leverage": (None, "unavailable")}
    result = analyze_factor_model(
        AS_OF,
        holdings(),
        evidence([profile("AAA", overrides=unavailable), profile("BBB", overrides=unavailable)]),
    )

    leverage = next(item for item in result.exposures if item.key == "leverage")
    assert leverage.available is False
    assert leverage.gate == "missing_evidence"
    assert leverage.score is None
    assert leverage.status is None
    assert leverage.score_scope == "unavailable"
    assert leverage.coverage.unavailable_weight == pytest.approx(1.0)
    assert leverage.coverage.unavailable_holdings == 2


def test_scoped_scenario_uses_only_complete_factors_and_user_approved_current_fund() -> None:
    unavailable = {
        "growth": (None, "unavailable"),
        "leverage": (None, "unavailable"),
        "liquidity": (None, "unavailable"),
    }
    current_fund = profile("BBB", overrides=unavailable).model_copy(
        update={"instrument_kind": "fund", "sector": "Unclassified", "theme": "Unclassified"}
    )
    model = evidence(
        [
            profile(
                "AAA",
                overrides={"growth": (None, "unavailable"), "leverage": (None, "unavailable")},
            ),
            current_fund,
        ]
    )

    analysis = analyze_factor_model(AS_OF, holdings(), model)

    assert analysis.rebalance_ready is False
    assert analysis.scenario_configurable is True
    assert analysis.default_policy.enabled_factor_keys == [
        "beta",
        "size",
        "momentum",
        "residual_volatility",
        "value",
        "quality",
        "dividend_yield",
    ]
    assert analysis.default_policy.completion_destination_symbols == []
    assert analysis.sector_constraint_available is True
    assert analysis.theme_constraint_available is True
    assert [(item.symbol, item.approval_kind) for item in analysis.completion_candidates] == [
        ("BBB", "current_holding")
    ]

    policy = analysis.default_policy.model_copy(
        update={
            "completion_destination_symbols": ["BBB"],
            "max_position_weight": 0.8,
            "max_sector_weight": 1.0,
            "max_theme_weight": 1.0,
            "min_completion_weight": 0.3,
            "max_completion_sleeve_weight": 0.8,
            "turnover_limit": 0.8,
        }
    )
    solved = optimize_factor_transition(AS_OF, holdings(), model, policy)

    assert solved.solver_success is True, solved.solver_message
    assert [item.key for item in solved.exposures] == analysis.default_policy.enabled_factor_keys
    assert solved.policy.completion_destination_symbols == ["BBB"]


def test_scoped_scenario_rejects_unavailable_classification_switches() -> None:
    model = evidence(
        [
            profile("AAA").model_copy(update={"sector": "Unclassified", "theme": "Unknown"}),
            profile("BBB").model_copy(
                update={
                    "instrument_kind": "fund",
                    "sector": "Unclassified",
                    "theme": "Unclassified",
                }
            ),
        ]
    )
    analysis = analyze_factor_model(AS_OF, holdings(), model)
    assert analysis.scenario_configurable is True
    assert analysis.sector_constraint_available is False
    assert analysis.theme_constraint_available is False

    policy = analysis.default_policy.model_copy(
        update={
            "completion_destination_symbols": ["BBB"],
            "sector_constraint_enabled": True,
        }
    )
    result = optimize_factor_transition(AS_OF, holdings(), model, policy)

    assert result.solver_success is False
    assert "governed classifications" in result.solver_message


def test_legacy_vectors_keep_provided_model_coverage() -> None:
    from portfolio_analyst.types import FactorExposureVector

    values = dict.fromkeys(FACTOR_KEYS, 0.0)
    values["beta"] = 1.0
    vector = FactorExposureVector(**values)
    profiles = [
        SecurityFactorProfile(
            symbol=holding.symbol,
            name=holding.name,
            profile_kind="holding",
            sector="Technology",
            theme="Growth",
            country="US",
            exposures=vector,
        )
        for holding in holdings()
    ]
    result = analyze_factor_model(AS_OF, holdings(), evidence(profiles))

    assert result.gate == "ready"
    assert all(item.coverage.provided_weight == pytest.approx(1.0) for item in result.exposures)
    beta = next(item for item in result.exposures if item.key == "beta")
    assert beta.positive_drivers
    assert all(driver.evidence_kind == "provided_model" for driver in beta.positive_drivers)


def test_unknown_editable_instrument_kind_blocks_readiness_and_solver(monkeypatch) -> None:
    current = profile("AAA").model_copy(update={"instrument_kind": "unknown"})
    sleeve = profile("CORE", profile_kind="completion_sleeve")
    model = evidence([current, sleeve])
    current_holdings = [
        Holding(
            symbol="AAA",
            name="Alpha",
            quantity=1,
            market_value=100,
            security_type="Margin",
            supported=True,
        )
    ]
    portfolio = PortfolioRecord(
        id="portfolio-1",
        name="Synthetic portfolio",
        source_label="Synthetic fixture",
        snapshot_date=AS_OF,
        created_at=datetime(2026, 7, 10, 12, 0),
    )
    solver_called = False

    def fail_if_called(*_args, **_kwargs):
        nonlocal solver_called
        solver_called = True
        raise AssertionError("Solver must not run for an unresolved instrument kind")

    monkeypatch.setattr("portfolio_analyst.analysis.factors.linprog", fail_if_called)

    analysis = analyze_factor_model(AS_OF, current_holdings, model)
    analysis_ready, rebalance_ready = factor_model_readiness(
        portfolio,
        current_holdings,
        model,
    )
    transition = optimize_factor_transition(
        AS_OF,
        current_holdings,
        model,
        default_factor_policy(),
    )

    assert analysis.available is True
    assert analysis.gate == "ready"
    assert analysis.rebalance_ready is False
    assert "instrument kind" in analysis.rebalance_detail
    assert analysis_ready is True
    assert rebalance_ready is False
    assert transition.available is False
    assert "governed instrument kind" in transition.solver_message
    assert solver_called is False


def test_optimizer_rejects_partial_values_but_accepts_complete_estimate_profiles() -> None:
    policy = default_factor_policy().model_copy(
        update={
            "max_position_weight": 0.8,
            "max_sector_weight": 1.0,
            "max_theme_weight": 1.0,
            "min_completion_weight": 0.1,
            "max_completion_sleeve_weight": 0.8,
            "turnover_limit": 0.8,
        }
    )
    partial = evidence(
        [
            profile("AAA"),
            profile("BBB", overrides={"beta": (None, "unavailable")}),
            profile("CORE", profile_kind="completion_sleeve"),
        ]
    )
    blocked = optimize_factor_transition(AS_OF, holdings(), partial, policy)
    assert blocked.solver_success is False
    assert "requires complete evidence" in blocked.solver_message

    complete = evidence(
        [profile("AAA"), profile("BBB"), profile("CORE", profile_kind="completion_sleeve")]
    )
    solved = optimize_factor_transition(AS_OF, holdings(), complete, policy)
    assert solved.solver_success is True, solved.solver_message


def test_manifest_validation_rejects_unreferenced_or_future_sources() -> None:
    model = evidence([profile("AAA")])
    with pytest.raises(ValueError, match="source manifest"):
        validate_factor_evidence(model.model_copy(update={"source_manifest": []}))
    with pytest.raises(ValueError, match="cannot follow"):
        validate_factor_evidence(
            model.model_copy(
                update={
                    "source_manifest": [SOURCE.model_copy(update={"as_of_date": date(2026, 7, 11)})]
                }
            )
        )

    provided_estimates = [
        estimate(key, 0.0).model_copy(update={"tier": "provided_model"}) for key in FACTOR_KEYS
    ]
    provided_profile = profile("AAA").model_copy(update={"factor_estimates": provided_estimates})
    with pytest.raises(ValueError, match="requires an acquired"):
        validate_factor_evidence(evidence([provided_profile]))

    unsafe_estimates = [
        estimate(key, 0.0).model_copy(update={"formula_version": "official_barra_v1"})
        for key in FACTOR_KEYS
    ]
    unsafe_profile = profile("AAA").model_copy(update={"factor_estimates": unsafe_estimates})
    with pytest.raises(ValueError, match="invalid formula"):
        validate_factor_evidence(evidence([unsafe_profile]))


def test_repository_round_trips_tiered_model_and_preserves_normalized_lineage(tmp_path) -> None:
    path = tmp_path / "tiered.sqlite3"
    repository = PortfolioRepository(path)
    repository.ensure_schema()
    record = repository.create_portfolio(
        "Tiered evidence",
        "Synthetic",
        AS_OF,
        holdings(),
        [],
        [],
    )
    model = evidence(
        [profile("AAA"), profile("BBB", overrides={"leverage": (None, "unavailable")})]
    )

    repository.replace_factor_model(record.id, model)
    stored = repository.get_factor_model(record.id)

    assert stored is not None
    assert stored.schema_version == 2
    assert stored.source_manifest == [SOURCE]
    assert stored.profiles[0].exposures is None
    assert len(stored.profiles[0].factor_estimates) == len(FACTOR_KEYS)
    leverage = next(item for item in stored.profiles[1].factor_estimates if item.key == "leverage")
    assert leverage.tier == "unavailable"
    assert leverage.reason_code == "source_unavailable"
    with closing(sqlite3.connect(path)) as connection, connection:
        row = connection.execute(
            "SELECT exposures_json, factor_estimates_json FROM factor_profiles "
            "WHERE portfolio_id = ? AND symbol = 'AAA'",
            (record.id,),
        ).fetchone()
    assert row is not None
    assert json.loads(row[0]) == {}
    assert len(json.loads(row[1])) == len(FACTOR_KEYS)


def test_atomic_completion_does_not_mark_partial_estimates_rebalance_ready(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "completion.sqlite3")
    repository.ensure_schema()
    record = repository.create_portfolio(
        "Partial completion",
        "Synthetic",
        AS_OF,
        holdings(),
        [],
        [],
    )
    current_holdings = repository.get_holdings(record.id)
    compilation = repository.create_factor_compilation(
        record.id,
        provider="synthetic-public-sources",
        model_id="style_factor_proxy_v3",
        formula_version="tiered-fixture-v1",
        snapshot_fingerprint=holdings_fingerprint(record, current_holdings),
        progress=FactorCompilationProgress(total_holdings=2),
        analysis_ready=False,
        rebalance_ready=False,
    )
    worker_token = repository.claim_factor_compilation(compilation.id)
    assert worker_token is not None
    progress = FactorCompilationProgress(
        total_holdings=2,
        completed_holdings=2,
        covered_holdings=2,
        coverage=0.95,
    )
    repository.set_factor_compilation_state(
        compilation.id,
        status="running",
        stage="persistence",
        progress=progress,
        worker_token=worker_token,
    )
    model = evidence(
        [
            profile("AAA"),
            profile("BBB", overrides={"leverage": (None, "unavailable")}),
            profile("CORE", profile_kind="completion_sleeve"),
        ]
    ).model_copy(update={"compilation_id": compilation.id})

    completed = repository.complete_factor_compilation(
        compilation.id,
        model,
        progress,
        worker_token=worker_token,
    )

    assert completed.status == "ready"
    assert completed.analysis_ready is True
    assert completed.rebalance_ready is False


def test_additive_schema_migration_and_old_progress_defaults(tmp_path) -> None:
    path = tmp_path / "legacy.sqlite3"
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.executescript(
            """
            CREATE TABLE factor_models (
                portfolio_id TEXT PRIMARY KEY, model_id TEXT NOT NULL,
                source_label TEXT NOT NULL, as_of_date TEXT NOT NULL,
                benchmark TEXT NOT NULL, centering TEXT NOT NULL
            );
            CREATE TABLE factor_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT, portfolio_id TEXT NOT NULL,
                symbol TEXT NOT NULL, name TEXT NOT NULL, profile_kind TEXT NOT NULL,
                sector TEXT NOT NULL, theme TEXT NOT NULL, country TEXT NOT NULL,
                exposures_json TEXT NOT NULL, UNIQUE(portfolio_id, symbol)
            );
            """
        )
    repository = PortfolioRepository(path)
    repository.ensure_schema()

    with closing(sqlite3.connect(path)) as connection, connection:
        model_columns = {row[1] for row in connection.execute("PRAGMA table_info(factor_models)")}
        profile_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(factor_profiles)")
        }
    assert {"schema_version", "source_manifest_json"} <= model_columns
    assert "factor_estimates_json" in profile_columns

    from portfolio_analyst.types import FactorCompilationIssue, FactorCompilationProgress

    progress = FactorCompilationProgress.model_validate_json(
        '{"total_holdings":2,"completed_holdings":1,"covered_holdings":1,"coverage":0.5}'
    )
    assert progress.factor_coverage == []
    assert progress.direct_estimates == 0
    issue = FactorCompilationIssue(
        code="legacy_issue",
        message="Legacy issue",
        stage="validation",
    )
    assert issue.scope == "run"


def test_legacy_compilation_issues_receive_capability_scopes_on_read(tmp_path) -> None:
    path = tmp_path / "legacy-issues.sqlite3"
    repository = PortfolioRepository(path)
    repository.ensure_schema()
    record = repository.create_portfolio(
        "Legacy issues",
        "Synthetic",
        AS_OF,
        holdings(),
        [],
        [],
    )
    current_holdings = repository.get_holdings(record.id)
    compilation = repository.create_factor_compilation(
        record.id,
        provider="tiingo_eod_only",
        model_id="style_factor_proxy_v2",
        formula_version="pending_provider_formula",
        snapshot_fingerprint=holdings_fingerprint(record, current_holdings),
        progress=FactorCompilationProgress(total_holdings=2),
        analysis_ready=False,
        rebalance_ready=False,
    )
    legacy_issues = [
        {
            "code": "tiingo_eod_only",
            "message": "Price data only",
            "stage": "provider_preflight",
            "retryable": False,
            "symbol": None,
        },
        {
            "code": "completion_sleeves_unavailable",
            "message": "No sleeves",
            "stage": "provider_preflight",
            "retryable": False,
            "symbol": None,
        },
        {
            "code": "worker_lease_expired",
            "message": "Worker stopped",
            "stage": "provider_request",
            "retryable": True,
            "symbol": None,
        },
    ]
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "UPDATE factor_compilations SET status = 'blocked', issues_json = ? WHERE id = ?",
            (json.dumps(legacy_issues), compilation.id),
        )

    restored = repository.get_factor_compilation(compilation.id)

    assert restored is not None
    assert [issue.scope for issue in restored.issues] == ["analysis", "rebalance", "run"]


def test_coverage_contract_rejects_inconsistent_weights() -> None:
    with pytest.raises(ValidationError):
        FactorEvidenceCoverage(
            covered_weight=0.8,
            direct_weight=0.4,
            returns_based_weight=0.2,
            provided_weight=0.0,
            unavailable_weight=0.2,
        )
