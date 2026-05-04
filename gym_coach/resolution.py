"""
DB-aware exercise resolution layer.

Loads the alias map from the database, runs the stateless resolver against each
exercise in a session schema, prompts the user for ambiguous or unknown cases,
and returns a mapping from raw exercise name to CanonicalExercise.

Confirmed user choices are persisted as new aliases so identical inputs resolve
automatically in future sessions.
"""

from typing import Callable

from .models import CanonicalExercise, ExerciseAlias
from .resolver import Ambiguous, Resolved, Unknown, normalize, resolve
from .schemas import SessionSchema

AliasMap = dict[str, str]  # normalized_alias → canonical_name
Writer = Callable[[str], None]


class ExerciseAliasConflictError(ValueError):
    pass


def _load_alias_map() -> tuple[AliasMap, dict[str, CanonicalExercise]]:
    """
    Returns:
      alias_map:      normalized alias → canonical name string
      canonical_map:  canonical name string → CanonicalExercise instance
    """
    aliases = ExerciseAlias.objects.select_related("canonical_exercise").all()  # pyright: ignore[reportAttributeAccessIssue]
    alias_map: AliasMap = {}
    canonical_instances: dict[str, CanonicalExercise] = {}
    for a in aliases:
        normalized_alias = normalize(a.alias)
        canonical_name = str(a.canonical_exercise.name)
        existing = alias_map.get(normalized_alias)
        if existing is not None and existing != canonical_name:
            raise ExerciseAliasConflictError(
                f"Alias '{a.alias}' normalizes to '{normalized_alias}', "
                f"which is already mapped to '{existing}'."
            )

        alias_map[normalized_alias] = canonical_name
        canonical_instances[canonical_name] = a.canonical_exercise
    return alias_map, canonical_instances


def _all_canonicals() -> list[CanonicalExercise]:
    return list(CanonicalExercise.objects.order_by("name"))  # pyright: ignore[reportAttributeAccessIssue]


def _persist_alias(raw_name: str, canonical: CanonicalExercise) -> None:
    """Store raw_name as a new alias for canonical if it isn't already one."""
    normalized = normalize(raw_name)
    existing_aliases = ExerciseAlias.objects.select_related("canonical_exercise").all()  # pyright: ignore[reportAttributeAccessIssue]
    for existing in existing_aliases:
        if normalize(existing.alias) != normalized:
            continue
        if existing.canonical_exercise_id == canonical.id:  # pyright: ignore[reportAttributeAccessIssue]
            return
        raise ExerciseAliasConflictError(
            f"Alias '{raw_name}' normalizes to '{normalized}', "
            f"which is already mapped to '{existing.canonical_exercise.name}'."
        )

    ExerciseAlias.objects.get_or_create(  # pyright: ignore[reportAttributeAccessIssue]
        alias=normalized,
        defaults={"canonical_exercise": canonical},
    )


def _prompt_choice(
    prompt_lines: list[str],
    options: list[str],
    ask: Callable[[str], str],
    write: Writer,
) -> int | None:
    """
    Display numbered options and ask the user to pick one or skip.
    Returns the 0-based index of the chosen option, or None to skip.
    """
    for line in prompt_lines:
        write(line)
    for i, opt in enumerate(options, start=1):
        write(f"  {i}. {opt}")
    write("  0. Skip this exercise")

    while True:
        raw = ask("  Your choice: ").strip()
        if raw == "0":
            return None
        if raw.isdigit():
            idx = int(raw) - 1
            if 0 <= idx < len(options):
                return idx
        write(f"  Please enter a number between 0 and {len(options)}.")


def resolve_session(
    schema: SessionSchema,
    *,
    ask: Callable[[str], str] = input,
    write: Writer = print,
    dry_run: bool = False,
) -> dict[str, CanonicalExercise | None]:
    """
    Resolve all exercise names in a session schema to CanonicalExercise instances.

    Returns a dict mapping raw exercise name → CanonicalExercise (or None if skipped).

    ask:     injectable prompt function (defaults to built-in input) for testability.
    write:   injectable output function (defaults to print) for command integration.
    dry_run: when True, skips alias write-back (used when --save is not passed).
    """
    alias_map, canonical_instances = _load_alias_map()
    result: dict[str, CanonicalExercise | None] = {}

    for exercise_schema in schema.exercises:
        raw = exercise_schema.name

        if raw in result:
            continue

        outcome = resolve(raw, alias_map)

        if isinstance(outcome, Resolved):
            canonical = canonical_instances[outcome.canonical_name]
            write(f"  ✓ '{raw}' → {canonical.name}" + (
                f" (fuzzy, score={outcome.score:.2f})" if outcome.score < 1.0 else ""
            ))
            result[raw] = canonical
            if not dry_run and outcome.score < 1.0:
                _persist_alias(raw, canonical)

        elif isinstance(outcome, Ambiguous):
            options = [name for name, _ in outcome.candidates]
            idx = _prompt_choice(
                [f"\n  '{raw}' is ambiguous. Which exercise did you mean?"],
                options,
                ask,
                write,
            )
            if idx is None:
                write(f"  Skipping '{raw}'.")
                result[raw] = None
            else:
                canonical = canonical_instances[options[idx]]
                result[raw] = canonical
                if not dry_run:
                    _persist_alias(raw, canonical)

        else:
            assert isinstance(outcome, Unknown)
            all_canonicals = _all_canonicals()
            options = [str(c.name) for c in all_canonicals]
            idx = _prompt_choice(
                [f"\n  '{raw}' didn't match any known exercise. Pick the closest one:"],
                options,
                ask,
                write,
            )
            if idx is None:
                write(f"  Skipping '{raw}'.")
                result[raw] = None
            else:
                canonical = all_canonicals[idx]
                result[raw] = canonical
                if not dry_run:
                    _persist_alias(raw, canonical)

    return result
