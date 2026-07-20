"""Shared, conservative schema normalization for untrusted tabular inputs."""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence

HeaderAliases = Mapping[str, Sequence[str]]


def normalize_field_name(value: str) -> str:
    """Normalize presentation-only header drift without guessing field semantics."""
    normalized = unicodedata.normalize("NFKC", value).replace("\ufeff", "")
    normalized = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", normalized)
    normalized = normalized.replace("%", " percent ").replace("$", " dollars ")
    normalized = normalized.replace("&", " and ").casefold()
    return re.sub(r"[\W_]+", " ", normalized, flags=re.UNICODE).strip()


def _alias_index(aliases: HeaderAliases) -> dict[str, str]:
    index: dict[str, str] = {}
    for canonical, variants in aliases.items():
        for variant in (canonical, *variants):
            normalized = normalize_field_name(variant)
            existing = index.get(normalized)
            if existing is not None and existing != canonical:
                raise RuntimeError(
                    f"Header alias {variant!r} maps to both {existing!r} and {canonical!r}"
                )
            index[normalized] = canonical
    return index


def header_matches(fieldnames: Sequence[str], aliases: HeaderAliases) -> set[str]:
    """Return the distinct known canonical fields in a possible header row."""
    alias_index = _alias_index(aliases)
    return {
        canonical
        for field in fieldnames
        if (canonical := alias_index.get(normalize_field_name(field))) is not None
    }


def header_match_count(fieldnames: Sequence[str], aliases: HeaderAliases) -> int:
    """Count distinct known canonical fields in a possible header row."""
    return len(header_matches(fieldnames, aliases))


def resolve_columns(
    fieldnames: Sequence[str],
    aliases: HeaderAliases,
    required: Collection[str],
    *,
    source_label: str,
) -> dict[str, str]:
    """Map normalized semantic fields to source headers and reject ambiguity."""
    if not fieldnames:
        raise ValueError(f"{source_label} has no header")

    normalized_sources: dict[str, list[str]] = defaultdict(list)
    for field in fieldnames:
        normalized = normalize_field_name(field)
        if not normalized:
            raise ValueError(f"{source_label} contains a blank column header")
        normalized_sources[normalized].append(field)

    duplicate = next((sources for sources in normalized_sources.values() if len(sources) > 1), None)
    if duplicate is not None:
        raise ValueError(
            f"{source_label} contains duplicate column headers after case and formatting "
            f"normalization: {', '.join(duplicate)}"
        )

    alias_index = _alias_index(aliases)
    matches: dict[str, list[str]] = defaultdict(list)
    for normalized, sources in normalized_sources.items():
        canonical = alias_index.get(normalized)
        if canonical is not None:
            matches[canonical].append(sources[0])

    ambiguous = next(
        ((canonical, sources) for canonical, sources in matches.items() if len(sources) > 1),
        None,
    )
    if ambiguous is not None:
        canonical, sources = ambiguous
        raise ValueError(
            f"{source_label} contains multiple columns for {canonical}: {', '.join(sources)}"
        )

    result = {canonical: sources[0] for canonical, sources in matches.items()}
    if missing := set(required) - result.keys():
        raise ValueError(
            f"Missing required {source_label.lower()} columns: {', '.join(sorted(missing))}"
        )
    return result
