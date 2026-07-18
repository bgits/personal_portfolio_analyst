import csv
import io
import math
import re
from collections.abc import Iterator
from datetime import date

from portfolio_analyst.types import (
    FACTOR_KEYS,
    FactorExposureVector,
    FactorModelEvidence,
    SecurityFactorProfile,
)

PROFILE_COLUMNS = (
    "symbol",
    "name",
    "profile_kind",
    "sector",
    "theme",
    "country",
    *FACTOR_KEYS,
)
OPTIONAL_PROFILE_COLUMNS = ("instrument_kind",)
MAX_HOLDING_PROFILES = 250
MAX_COMPLETION_SLEEVES = 25
INSTRUMENT_KINDS = {
    "equity",
    "fund",
    "cash",
    "fixed_income",
    "derivative",
    "unknown",
}


def _reject_vendor_claims(metadata: dict[str, str]) -> None:
    combined = " ".join(metadata.values()).casefold()
    lineage = f"{metadata['source_label']} {metadata['centering']}".casefold()
    implies_vendor_output = (
        "barra" in combined
        or "msci" in lineage
        or re.search(r"\b(licensed|official|historical)\b", lineage)
    )
    if implies_vendor_output:
        raise ValueError(
            "Factor metadata must not imply licensed MSCI Barra or official vendor output"
        )


def _validate_model_id(model_id: str) -> None:
    if any(
        term in model_id.casefold()
        for term in ("barra", "msci", "licensed", "official", "historical")
    ):
        raise ValueError("Model ID must not imply licensed, official, or historical output")
    if not model_id.startswith("style_factor_proxy_"):
        raise ValueError("Model ID must use the style_factor_proxy_ prefix")
    if re.fullmatch(r"style_factor_proxy_v[1-9][0-9]*", model_id) is None:
        raise ValueError("Model ID must be a version such as style_factor_proxy_v1")


def _required_text(row: dict[str, str | None], column: str, row_number: int) -> str:
    value = (row.get(column) or "").strip()
    if not value:
        raise ValueError(f"Factor profile row {row_number} is missing {column}")
    limit = 32 if column == "symbol" else 200
    if len(value) > limit:
        raise ValueError(
            f"Factor profile row {row_number} {column} exceeds the {limit}-character limit"
        )
    return value


def _rows(reader: csv.DictReader) -> Iterator[dict[str, str | None]]:
    try:
        yield from reader
    except csv.Error as exc:
        raise ValueError(f"Factor profile CSV is malformed: {exc}") from exc


def _exposure(row: dict[str, str | None], key: str, row_number: int) -> float:
    raw = _required_text(row, key, row_number)
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(
            f"Factor profile row {row_number} has a non-numeric {key} exposure"
        ) from exc
    if not math.isfinite(value) or not -5 <= value <= 5:
        raise ValueError(
            f"Factor profile row {row_number} {key} exposure must be finite and between -5 and 5"
        )
    return value


def _classification(row: dict[str, str | None], column: str, row_number: int) -> str:
    return " ".join(_required_text(row, column, row_number).split())


def _evidence_metadata(evidence: FactorModelEvidence) -> dict[str, str]:
    metadata = {
        "source_label": evidence.source_label.strip(),
        "benchmark": evidence.benchmark.strip(),
        "centering": evidence.centering.strip(),
    }
    missing_metadata = [key for key, value in metadata.items() if not value]
    if missing_metadata:
        raise ValueError(f"Factor metadata is missing {', '.join(missing_metadata)}")
    if any(len(value) > 300 for value in metadata.values()):
        raise ValueError("Factor metadata exceeds the 300-character limit")
    _reject_vendor_claims(metadata)
    return metadata


def _source_references(evidence: FactorModelEvidence) -> set[tuple[str, str]]:
    references = {
        (reference.source_label, reference.source_version) for reference in evidence.source_manifest
    }
    if len(references) != len(evidence.source_manifest):
        raise ValueError("Factor evidence contains duplicate source-manifest entries")
    if any(
        reference.as_of_date is not None and reference.as_of_date > evidence.as_of_date
        for reference in evidence.source_manifest
    ):
        raise ValueError("Factor source-manifest dates cannot follow the model as-of date")
    claims = " ".join(
        f"{reference.source_label} {reference.source_version}"
        for reference in evidence.source_manifest
    ).casefold()
    if any(term in claims for term in ("barra", "msci", "licensed", "official")):
        raise ValueError("Factor source lineage must not imply licensed or official vendor output")
    return references


def _validate_factor_estimates(
    profile: SecurityFactorProfile,
    evidence: FactorModelEvidence,
    source_references: set[tuple[str, str]],
) -> None:
    for estimate in profile.factor_estimates:
        if estimate.as_of_date is not None and estimate.as_of_date > evidence.as_of_date:
            raise ValueError(
                f"Factor estimate {profile.symbol}:{estimate.key} is dated after the model"
            )
        if (estimate.source_label, estimate.source_version) not in source_references:
            raise ValueError(
                f"Factor estimate {profile.symbol}:{estimate.key} is missing from the "
                "source manifest"
            )
        if evidence.origin == "compiled_provider" and estimate.tier == "provided_model":
            raise ValueError(
                f"Generated factor estimate {profile.symbol}:{estimate.key} requires an acquired "
                "or unavailable evidence tier"
            )
        normalized_formula = estimate.formula_version.casefold()
        invalid_formula = re.fullmatch(
            r"[a-z][a-z0-9._-]{0,99}", estimate.formula_version
        ) is None or any(
            term in normalized_formula
            for term in ("barra", "msci", "licensed", "official", "historical")
        )
        if invalid_formula:
            raise ValueError(
                f"Factor estimate {profile.symbol}:{estimate.key} has an invalid formula version"
            )


def _validate_profile(
    profile: SecurityFactorProfile,
    evidence: FactorModelEvidence,
    source_references: set[tuple[str, str]],
    *,
    require_instrument_kind: bool,
) -> None:
    symbol = profile.symbol.strip()
    if not symbol or len(symbol) > 32 or symbol != symbol.upper():
        raise ValueError("Factor profile symbols must be uppercase and at most 32 characters")
    for field_name in ("name", "sector", "theme", "country"):
        value = getattr(profile, field_name).strip()
        if not value or len(value) > 200:
            raise ValueError(
                f"Factor profile {symbol} requires {field_name} of at most 200 characters"
            )
    _validate_factor_estimates(profile, evidence, source_references)
    if profile.profile_kind == "holding":
        if require_instrument_kind and profile.instrument_kind == "unknown":
            raise ValueError(
                f"Generated factor profile {symbol} requires a canonical instrument_kind"
            )
        return
    diversified_core = (
        " ".join(profile.sector.split()).casefold() == "diversified core"
        and " ".join(profile.theme.split()).casefold() == "diversified core"
    )
    if not diversified_core:
        raise ValueError(
            f"Factor profile {symbol} completion_sleeves must use Diversified core "
            "for both sector and theme"
        )


def validate_factor_evidence(
    evidence: FactorModelEvidence,
    *,
    require_instrument_kind: bool = False,
) -> None:
    """Validate normalized evidence received outside the CSV parser.

    Provider adapters return typed JSON rather than CSV, so they must pass the same
    lineage, cardinality, classification, and sleeve-governance boundary before analysis.
    """

    _validate_model_id(evidence.model_id)
    _evidence_metadata(evidence)
    if not evidence.profiles:
        raise ValueError("Factor evidence contains no profiles")

    estimate_backed = any(profile.factor_estimates for profile in evidence.profiles)
    if estimate_backed and not evidence.source_manifest:
        raise ValueError("Estimate-backed factor evidence requires a source manifest")
    if estimate_backed and evidence.schema_version < 2:
        raise ValueError("Estimate-backed factor evidence requires schema_version 2 or later")
    source_references = _source_references(evidence)

    seen_symbols: set[str] = set()
    holding_count = 0
    completion_count = 0
    for profile in evidence.profiles:
        symbol = profile.symbol.strip()
        if symbol in seen_symbols:
            raise ValueError(f"Factor evidence contains duplicate symbol {symbol}")
        seen_symbols.add(symbol)
        _validate_profile(
            profile,
            evidence,
            source_references,
            require_instrument_kind=require_instrument_kind,
        )
        if profile.profile_kind == "holding":
            holding_count += 1
        else:
            completion_count += 1
        if holding_count > MAX_HOLDING_PROFILES:
            raise ValueError(
                f"Factor evidence exceeds the V1 limit of {MAX_HOLDING_PROFILES} holding profiles"
            )
        if completion_count > MAX_COMPLETION_SLEEVES:
            raise ValueError(
                "Factor evidence exceeds the V1 limit of "
                f"{MAX_COMPLETION_SLEEVES} completion sleeves"
            )


def parse_factor_profiles(
    content: str,
    *,
    model_id: str,
    source_label: str,
    as_of_date: date,
    benchmark: str,
    centering: str,
) -> FactorModelEvidence:
    normalized_model_id = model_id.strip()
    _validate_model_id(normalized_model_id)

    metadata = {
        "source_label": source_label.strip(),
        "benchmark": benchmark.strip(),
        "centering": centering.strip(),
    }
    missing_metadata = [key for key, value in metadata.items() if not value]
    if missing_metadata:
        raise ValueError(f"Factor metadata is missing {', '.join(missing_metadata)}")
    _reject_vendor_claims(metadata)

    reader = csv.DictReader(io.StringIO(content))
    try:
        fieldnames = reader.fieldnames
    except csv.Error as exc:
        raise ValueError(f"Factor profile CSV is malformed: {exc}") from exc
    if fieldnames is None:
        raise ValueError("Factor profile CSV requires a header row")
    normalized_headers = [header.strip() for header in fieldnames]
    if any(not header for header in normalized_headers):
        raise ValueError("Factor profile CSV contains an empty column header")
    if len(set(normalized_headers)) != len(normalized_headers):
        raise ValueError("Factor profile CSV contains duplicate column headers")
    headers = set(normalized_headers)
    missing = [column for column in PROFILE_COLUMNS if column not in headers]
    if missing:
        raise ValueError(f"Factor profile CSV is missing columns: {', '.join(missing)}")
    unexpected = [
        column
        for column in normalized_headers
        if column not in PROFILE_COLUMNS and column not in OPTIONAL_PROFILE_COLUMNS
    ]
    if unexpected:
        raise ValueError(f"Factor profile CSV contains unexpected columns: {', '.join(unexpected)}")
    reader.fieldnames = normalized_headers

    profiles: list[SecurityFactorProfile] = []
    seen_symbols: set[str] = set()
    holding_count = 0
    completion_count = 0
    for row_number, row in enumerate(_rows(reader), start=2):
        if None in row or any(isinstance(value, list) for value in row.values()):
            raise ValueError(f"Factor profile row {row_number} has more values than columns")
        if not any((value or "").strip() for value in row.values()):
            continue
        symbol = _required_text(row, "symbol", row_number).upper()
        if symbol in seen_symbols:
            raise ValueError(f"Factor profile CSV contains duplicate symbol {symbol}")
        seen_symbols.add(symbol)
        profile_kind = _required_text(row, "profile_kind", row_number).lower()
        if profile_kind not in {"holding", "completion_sleeve"}:
            raise ValueError(
                f"Factor profile row {row_number} profile_kind must be holding or completion_sleeve"
            )
        if profile_kind == "holding":
            holding_count += 1
            if holding_count > MAX_HOLDING_PROFILES:
                raise ValueError(
                    "Factor profile CSV exceeds the V1 limit of "
                    f"{MAX_HOLDING_PROFILES} holding profiles"
                )
        else:
            completion_count += 1
            if completion_count > MAX_COMPLETION_SLEEVES:
                raise ValueError(
                    "Factor profile CSV exceeds the V1 limit of "
                    f"{MAX_COMPLETION_SLEEVES} completion sleeves"
                )
        if profile_kind == "completion_sleeve":
            sector = _classification(row, "sector", row_number)
            theme = _classification(row, "theme", row_number)
            if sector.casefold() != "diversified core" or theme.casefold() != "diversified core":
                raise ValueError(
                    f"Factor profile row {row_number} completion_sleeves must use "
                    "Diversified core for both sector and theme"
                )
        else:
            sector = _classification(row, "sector", row_number)
            theme = _classification(row, "theme", row_number)
        raw_instrument_kind = (row.get("instrument_kind") or "").strip().lower()
        instrument_kind = raw_instrument_kind or (
            "fund" if profile_kind == "completion_sleeve" else "unknown"
        )
        if instrument_kind not in INSTRUMENT_KINDS:
            raise ValueError(
                f"Factor profile row {row_number} has unsupported instrument_kind {instrument_kind}"
            )
        exposures = {key: _exposure(row, key, row_number) for key in FACTOR_KEYS}
        profiles.append(
            SecurityFactorProfile(
                symbol=symbol,
                name=_required_text(row, "name", row_number),
                profile_kind=profile_kind,
                instrument_kind=instrument_kind,
                sector=sector,
                theme=theme,
                country=_classification(row, "country", row_number),
                exposures=FactorExposureVector(**exposures),
            )
        )
    if not profiles:
        raise ValueError("Factor profile CSV contains no data rows")
    evidence = FactorModelEvidence(
        model_id=normalized_model_id,
        source_label=metadata["source_label"],
        as_of_date=as_of_date,
        benchmark=metadata["benchmark"],
        centering=metadata["centering"],
        profiles=profiles,
    )
    validate_factor_evidence(evidence)
    return evidence
