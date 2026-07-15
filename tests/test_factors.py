from datetime import date

import pytest
from portfolio_analyst.analysis.factors import (
    analyze_factor_model,
    default_factor_policy,
    optimize_factor_transition,
)
from portfolio_analyst.ingest.factors import parse_factor_profiles
from portfolio_analyst.types import (
    FACTOR_KEYS,
    FactorBand,
    FactorExposureVector,
    FactorModelEvidence,
    Holding,
    SecurityFactorProfile,
)
from pydantic import ValidationError


def vector(**overrides: float) -> FactorExposureVector:
    values = dict.fromkeys(FACTOR_KEYS, 0.0)
    values.update({"liquidity": 0.5, "quality": 0.2})
    values.update(overrides)
    return FactorExposureVector(**values)


def holdings() -> list[Holding]:
    return [
        Holding(
            symbol="AAA",
            name="Alpha",
            quantity=1,
            market_value=70,
            cost_basis=20,
            security_type="Stock",
        ),
        Holding(
            symbol="BBB",
            name="Broad fund",
            quantity=1,
            market_value=30,
            cost_basis=25,
            security_type="ETF",
        ),
    ]


def evidence(*, include_bbb: bool = True) -> FactorModelEvidence:
    profiles = [
        SecurityFactorProfile(
            symbol="AAA",
            name="Alpha",
            profile_kind="holding",
            sector="Technology",
            theme="Digital growth",
            country="United States",
            exposures=vector(growth=1.0, momentum=0.4),
        )
    ]
    if include_bbb:
        profiles.append(
            SecurityFactorProfile(
                symbol="BBB",
                name="Broad fund",
                profile_kind="holding",
                sector="Diversified core",
                theme="Diversified core",
                country="Global",
                exposures=vector(growth=0.0),
            )
        )
    profiles.append(
        SecurityFactorProfile(
            symbol="CORE",
            name="Completion sleeve",
            profile_kind="completion_sleeve",
            sector="Diversified core",
            theme="Diversified core",
            country="Global",
            exposures=vector(growth=-0.5, momentum=-0.1),
        )
    )
    return FactorModelEvidence(
        model_id="style_factor_proxy_v1",
        source_label="Synthetic test profile",
        as_of_date=date(2026, 7, 10),
        benchmark="Synthetic broad equity benchmark",
        centering="Approximately benchmark-centered units",
        profiles=profiles,
    )


def test_factor_analysis_uses_total_portfolio_weights_and_reports_drivers() -> None:
    result = analyze_factor_model(date(2026, 7, 10), holdings(), evidence())

    assert result.available is True
    assert result.coverage == pytest.approx(1.0)
    growth = next(item for item in result.exposures if item.key == "growth")
    assert growth.score == pytest.approx(0.7)
    assert growth.status == "above_band"
    assert growth.positive_drivers[0].symbol == "AAA"
    assert result.themes[0].label == "Digital growth"
    assert result.risk_attribution_available is False
    assert "factor covariance" in result.risk_attribution_detail


def test_missing_profile_blocks_scores_without_hiding_coverage_gap() -> None:
    result = analyze_factor_model(date(2026, 7, 10), holdings(), evidence(include_bbb=False))

    assert result.available is False
    assert result.coverage == pytest.approx(0.7)
    assert result.exposures == []
    assert [item.symbol for item in result.exclusions] == ["BBB"]


def test_tiny_uncovered_holding_cannot_pass_by_rounding() -> None:
    highly_skewed = [
        Holding(symbol="AAA", name="Large", quantity=1, market_value=10_000_000_000),
        Holding(symbol="TINY", name="Tiny", quantity=1, market_value=50),
    ]

    result = analyze_factor_model(date(2026, 7, 10), highly_skewed, evidence(include_bbb=False))

    assert result.available is False
    assert [item.symbol for item in result.exclusions] == ["TINY"]
    assert result.coverage < 1


def test_factor_transition_is_feasible_long_only_and_post_validated() -> None:
    policy = default_factor_policy().model_copy(
        update={
            "max_position_weight": 0.4,
            "max_sector_weight": 0.5,
            "max_theme_weight": 0.5,
            "min_completion_weight": 0.3,
            "max_completion_sleeve_weight": 0.7,
            "turnover_limit": 0.6,
        }
    )

    result = optimize_factor_transition(date(2026, 7, 10), holdings(), evidence(), policy)

    assert result.solver_success is True, result.solver_message
    assert sum(item.target_weight for item in result.target_weights) == pytest.approx(1.0)
    assert result.turnover <= policy.turnover_limit
    alpha = next(item for item in result.target_weights if item.symbol == "AAA")
    assert alpha.target_weight <= policy.max_position_weight + 1e-8
    assert alpha.estimated_gain > 0
    assert all(item.status == "inside_band" for item in result.exposures)
    assert result.gain_estimate_coverage == pytest.approx(1.0)
    assert result.constraint_checks
    assert all(item.passed for item in result.constraint_checks)
    assert result.fixed_symbols == []
    assert result.remaining_violations == []


def test_infeasible_factor_transition_returns_no_plausible_target() -> None:
    policy = default_factor_policy().model_copy(
        update={"max_position_weight": 0.4, "turnover_limit": 0.01}
    )

    result = optimize_factor_transition(date(2026, 7, 10), holdings(), evidence(), policy)

    assert result.solver_success is False
    assert result.target_weights == []
    assert result.exposures == []


def test_factor_profile_parser_requires_versioned_non_barra_model() -> None:
    header = ",".join(
        ("symbol", "name", "profile_kind", "sector", "theme", "country", *FACTOR_KEYS)
    )
    values = ",".join(
        ["AAA", "Alpha", "holding", "Technology", "Growth", "US", *("0" for _ in FACTOR_KEYS)]
    )

    parsed = parse_factor_profiles(
        f"{header}\n{values}\n",
        model_id="style_factor_proxy_v1",
        source_label="Synthetic",
        as_of_date=date(2026, 7, 10),
        benchmark="Broad benchmark",
        centering="Centered units",
    )

    assert parsed.profiles[0].symbol == "AAA"
    with pytest.raises(ValueError, match="must not imply licensed"):
        parse_factor_profiles(
            f"{header}\n{values}\n",
            model_id="style_factor_proxy_barra",
            source_label="Synthetic",
            as_of_date=date(2026, 7, 10),
            benchmark="Broad benchmark",
            centering="Centered units",
        )

    for metadata in (
        {"source_label": "Licensed MSCI factor data"},
        {"centering": "Historical risk-model z scores"},
        {"source_label": "Official Barra-style output"},
    ):
        with pytest.raises(ValueError, match="must not imply licensed"):
            parse_factor_profiles(
                f"{header}\n{values}\n",
                model_id="style_factor_proxy_v1",
                source_label=metadata.get("source_label", "Synthetic"),
                as_of_date=date(2026, 7, 10),
                benchmark="MSCI ACWI policy benchmark",
                centering=metadata.get("centering", "Centered units"),
            )

    with pytest.raises(ValueError, match="version such as"):
        parse_factor_profiles(
            f"{header}\n{values}\n",
            model_id="style_factor_proxy_custom",
            source_label="Synthetic",
            as_of_date=date(2026, 7, 10),
            benchmark="Broad benchmark",
            centering="Centered units",
        )


def test_parser_rejects_ungoverned_sleeves_and_extra_csv_values() -> None:
    header = ",".join(
        ("symbol", "name", "profile_kind", "sector", "theme", "country", *FACTOR_KEYS)
    )
    sleeve = ",".join(
        [
            "TECH",
            "Technology sleeve",
            "completion_sleeve",
            "Technology",
            "Fintech",
            "US",
            *("0" for _ in FACTOR_KEYS),
        ]
    )
    with pytest.raises(ValueError, match="Diversified core"):
        parse_factor_profiles(
            f"{header}\n{sleeve}\n",
            model_id="style_factor_proxy_v1",
            source_label="Synthetic",
            as_of_date=date(2026, 7, 10),
            benchmark="Broad benchmark",
            centering="Centered units",
        )
    with pytest.raises(ValueError, match="more values than columns"):
        parse_factor_profiles(
            f"{header}\n{sleeve},extra\n",
            model_id="style_factor_proxy_v1",
            source_label="Synthetic",
            as_of_date=date(2026, 7, 10),
            benchmark="Broad benchmark",
            centering="Centered units",
        )
    oversized = ",".join(
        ["AAA", "x" * 200_000, "holding", "Technology", "Growth", "US", *("0" for _ in FACTOR_KEYS)]
    )
    with pytest.raises(ValueError, match="malformed|character limit"):
        parse_factor_profiles(
            f"{header}\n{oversized}\n",
            model_id="style_factor_proxy_v1",
            source_label="Synthetic",
            as_of_date=date(2026, 7, 10),
            benchmark="Broad benchmark",
            centering="Centered units",
        )
    with pytest.raises(ValueError, match="malformed"):
        parse_factor_profiles(
            f"{'x' * 200_000}\n",
            model_id="style_factor_proxy_v1",
            source_label="Synthetic",
            as_of_date=date(2026, 7, 10),
            benchmark="Broad benchmark",
            centering="Centered units",
        )


def test_parser_rejects_duplicate_or_unexpected_headers() -> None:
    header = ",".join(
        ("symbol", "name", "profile_kind", "sector", "theme", "country", *FACTOR_KEYS)
    )
    values = ",".join(
        ["AAA", "Alpha", "holding", "Technology", "Growth", "US", *("0" for _ in FACTOR_KEYS)]
    )
    duplicate_growth_header = header.replace("growth,", "growth,growth,", 1)
    duplicate_growth_values = values.replace(",0,0,0", ",0,5,0,0", 1)

    with pytest.raises(ValueError, match="duplicate column headers"):
        parse_factor_profiles(
            f"{duplicate_growth_header}\n{duplicate_growth_values}\n",
            model_id="style_factor_proxy_v1",
            source_label="Synthetic",
            as_of_date=date(2026, 7, 10),
            benchmark="Broad benchmark",
            centering="Centered units",
        )

    with pytest.raises(ValueError, match="unexpected columns"):
        parse_factor_profiles(
            f"{header},vendor_score\n{values},1\n",
            model_id="style_factor_proxy_v1",
            source_label="Synthetic",
            as_of_date=date(2026, 7, 10),
            benchmark="Broad benchmark",
            centering="Centered units",
        )


def test_factor_band_rejects_nonfinite_or_out_of_domain_bounds() -> None:
    with pytest.raises(ValidationError):
        FactorBand(
            key="beta",
            label="Beta",
            direction="Positive",
            lower_bound=float("-inf"),
            upper_bound=0.2,
        )


def test_negative_position_blocks_long_only_factor_analysis() -> None:
    mixed = holdings() + [
        Holding(symbol="SHORT", name="Short", quantity=-1, market_value=-10, supported=False)
    ]

    result = analyze_factor_model(date(2026, 7, 10), mixed, evidence())

    assert result.available is False
    assert "SHORT" in result.detail
    assert result.exposures == []


def test_case_variants_cannot_bypass_direct_concentration_caps() -> None:
    same_sector_holdings = [
        Holding(symbol="AAA", name="Alpha", quantity=1, market_value=50),
        Holding(symbol="BBB", name="Beta", quantity=1, market_value=50),
    ]
    model = evidence()
    model.profiles[0].sector = "Information technology"
    model.profiles[0].theme = "AI"
    model.profiles[1].sector = " Information  technology "
    model.profiles[1].theme = " aI "
    policy = default_factor_policy().model_copy(
        update={
            "max_position_weight": 1.0,
            "max_sector_weight": 0.6,
            "max_theme_weight": 0.6,
            "min_completion_weight": 0.0,
            "max_completion_sleeve_weight": 1.0,
            "turnover_limit": 0.3,
        }
    )

    result = optimize_factor_transition(date(2026, 7, 10), same_sector_holdings, model, policy)

    assert result.solver_success is False
    grouped = analyze_factor_model(date(2026, 7, 10), same_sector_holdings, model)
    assert grouped.sectors[0].weight == pytest.approx(1.0)


def test_unsupported_holding_is_fixed_and_disclosed() -> None:
    fixed_holdings = holdings()
    fixed_holdings[1] = fixed_holdings[1].model_copy(
        update={"security_type": "Option", "supported": False}
    )
    policy = default_factor_policy().model_copy(
        update={
            "max_position_weight": 0.4,
            "max_sector_weight": 0.5,
            "max_theme_weight": 0.5,
            "min_completion_weight": 0.3,
            "max_completion_sleeve_weight": 0.7,
            "turnover_limit": 0.6,
        }
    )

    result = optimize_factor_transition(date(2026, 7, 10), fixed_holdings, evidence(), policy)

    assert result.solver_success is True, result.solver_message
    fixed = next(item for item in result.target_weights if item.symbol == "BBB")
    assert fixed.target_weight == pytest.approx(fixed.current_weight)
    assert result.fixed_symbols == ["BBB"]

    infeasible = optimize_factor_transition(
        date(2026, 7, 10),
        fixed_holdings,
        evidence(),
        policy.model_copy(update={"turnover_limit": 0.01}),
    )
    assert infeasible.solver_success is False
    assert infeasible.fixed_symbols == ["BBB"]


def test_missing_cost_basis_makes_aggregate_gain_unavailable() -> None:
    missing_basis = holdings()
    missing_basis[0] = missing_basis[0].model_copy(update={"cost_basis": None})
    policy = default_factor_policy().model_copy(
        update={
            "max_position_weight": 0.4,
            "max_sector_weight": 0.5,
            "max_theme_weight": 0.5,
            "min_completion_weight": 0.3,
            "max_completion_sleeve_weight": 0.7,
            "turnover_limit": 0.6,
        }
    )

    result = optimize_factor_transition(date(2026, 7, 10), missing_basis, evidence(), policy)

    assert result.solver_success is True
    assert result.estimated_gain is None
    assert result.gain_estimate_coverage < 1


def test_tiny_missing_basis_sale_cannot_round_to_complete() -> None:
    skewed = [
        Holding(
            symbol="AAA",
            name="Large",
            quantity=1,
            market_value=10_000_000_000,
            cost_basis=5_000_000_000,
        ),
        Holding(symbol="BBB", name="Tiny", quantity=1, market_value=50, cost_basis=None),
    ]
    model = evidence()
    model.profiles[1].exposures.leverage = 5
    policy = default_factor_policy().model_copy(
        update={
            "max_position_weight": 0.4,
            "max_sector_weight": 0.5,
            "max_theme_weight": 0.5,
            "min_completion_weight": 0.3,
            "max_completion_sleeve_weight": 0.7,
            "turnover_limit": 0.7,
            "factor_bands": [
                band.model_copy(update={"upper_bound": 0.0}) if band.key == "leverage" else band
                for band in default_factor_policy().factor_bands
            ],
        }
    )

    result = optimize_factor_transition(date(2026, 7, 10), skewed, model, policy)

    assert result.solver_success is True, result.solver_message
    tiny = next(item for item in result.target_weights if item.symbol == "BBB")
    assert tiny.change_value < 0
    assert tiny.estimated_gain is None
    assert result.gain_estimate_coverage > 0.999999
    assert result.estimated_gain is None


def test_policy_display_metadata_is_canonicalized() -> None:
    policy = default_factor_policy().model_copy(
        update={
            "label": "Official Barra policy",
            "max_position_weight": 0.4,
            "max_sector_weight": 0.5,
            "max_theme_weight": 0.5,
            "min_completion_weight": 0.3,
            "max_completion_sleeve_weight": 0.7,
            "turnover_limit": 0.6,
            "factor_bands": [
                FactorBand(
                    key="growth",
                    label="Official growth",
                    direction="Guaranteed return",
                    lower_bound=-0.3,
                    upper_bound=0.3,
                )
            ],
        }
    )

    result = optimize_factor_transition(date(2026, 7, 10), holdings(), evidence(), policy)

    assert result.policy.label == "Custom factor guardrails"
    growth = next(item for item in result.policy.factor_bands if item.key == "growth")
    assert growth.label == "Growth"
    assert growth.direction == "Positive = faster-growth exposure"
