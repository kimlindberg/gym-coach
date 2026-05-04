"""
Stateless exercise name resolver.

Takes a raw name and a mapping of normalized alias → canonical name, and returns
one of three outcomes: Resolved, Ambiguous, or Unknown.

No database access — callers are responsible for loading the alias map from the DB.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher

# Fuzzy match must score at or above this to be considered a candidate.
MATCH_THRESHOLD = 0.6
# If the best match scores at or above this, resolve automatically without prompting.
AUTO_RESOLVE_THRESHOLD = 0.85
# Two matches are "too close to call" if they are within this band of each other.
AMBIGUITY_BAND = 0.10


def normalize(name: str) -> str:
    """Lowercase, strip accents, collapse whitespace, remove non-alphanumeric chars."""
    name = unicodedata.normalize("NFD", name)
    name = "".join(c for c in name if unicodedata.category(c) != "Mn")
    name = name.lower()
    name = re.sub(r"[^a-z0-9\s]", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


@dataclass(frozen=True)
class Resolved:
    canonical_name: str
    matched_alias: str
    score: float


@dataclass(frozen=True)
class Ambiguous:
    candidates: list[tuple[str, float]] = field(default_factory=list)


@dataclass(frozen=True)
class Unknown:
    pass


ResolveResult = Resolved | Ambiguous | Unknown


def _score(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def resolve(raw_name: str, alias_map: dict[str, str]) -> ResolveResult:
    """
    Resolve a raw exercise name against a normalized alias map.

    alias_map: {normalized_alias: canonical_name}

    Returns:
      Resolved  — single confident match (auto or exact)
      Ambiguous — multiple plausible matches too close to rank
      Unknown   — nothing close enough
    """
    normalized = normalize(raw_name)

    # Exact match first.
    if normalized in alias_map:
        return Resolved(
            canonical_name=alias_map[normalized],
            matched_alias=normalized,
            score=1.0,
        )

    # Score all aliases.
    scored: list[tuple[str, str, float]] = []  # (alias, canonical, score)
    for alias, canonical in alias_map.items():
        s = _score(normalized, alias)
        if s >= MATCH_THRESHOLD:
            scored.append((alias, canonical, s))

    if not scored:
        return Unknown()

    scored.sort(key=lambda x: x[2], reverse=True)
    best_alias, best_canonical, best_score = scored[0]

    # Collect all candidates within the ambiguity band of the best score.
    # Deduplicate by canonical name, keeping the highest score per canonical.
    canonical_best: dict[str, tuple[str, float]] = {}
    for alias, canonical, score in scored:
        if best_score - score <= AMBIGUITY_BAND:
            if canonical not in canonical_best or score > canonical_best[canonical][1]:
                canonical_best[canonical] = (alias, score)

    candidates = sorted(
        [(canonical, score) for canonical, (_, score) in canonical_best.items()],
        key=lambda x: x[1],
        reverse=True,
    )

    if len(candidates) > 1:
        return Ambiguous(candidates=candidates)

    # Auto-resolve only after ruling out close competing canonicals.
    if best_score >= AUTO_RESOLVE_THRESHOLD:
        return Resolved(
            canonical_name=best_canonical,
            matched_alias=best_alias,
            score=best_score,
        )

    if len(candidates) == 1:
        alias, score = canonical_best[candidates[0][0]]
        return Resolved(
            canonical_name=candidates[0][0],
            matched_alias=alias,
            score=score,
        )

    return Unknown()
