# Exercise Identity Resolution

## Feature Metadata

- Status: implemented
- Owner: product/engineering
- Created: 2026-05-04
- Last updated: 2026-05-04
- Primary code: `gym_coach/resolver.py`, `gym_coach/resolution.py`
- Related code: `gym_coach/models.py`, `gym_coach/services.py`,
  `gym_coach/management/commands/test_workout_prompt.py`
- Seed data: `gym_coach/fixtures/canonical_exercises.json`

## Purpose

Users log exercises under inconsistent names: shorthand, misspellings, and ambiguous terms
that can refer to different movements depending on context.

Examples:

```text
rdl       -> romanian deadlift
bck sqaut -> back squat
squat     -> ambiguous: back squat, front squat, goblet squat
```

Without resolving these names to stable identities, the app cannot reliably track exercise
history over time. Two sessions with `rdl` and `romanian deadlift` would otherwise be treated
as unrelated exercises.

## Scope

This feature resolves extracted exercise names to curated `CanonicalExercise` records before
workout sessions are saved.

In scope:

- Resolve known aliases without user input.
- Resolve single confident fuzzy matches without user input.
- Prompt for ambiguous or unknown exercise names.
- Persist confirmed matches as future aliases.
- Prevent saved session rows from containing unresolved exercises.

Out of scope:

- Creating new canonical exercises during workout logging.
- Asking the LLM to choose canonical exercise identity.
- Modeling equipment, muscle groups, variations, or exercise taxonomy beyond the current
  canonical exercise name.

## Product Decisions

Exercise identity is resolved locally, not by the LLM.

The LLM should extract workout structure from free-form text: exercise names, sets, reps,
weight, RPE, and notes. It should preserve what the user wrote as much as possible.

Canonical identity must be deterministic because it affects long-term history and analytics.
LLM outputs can change across model versions, prompt edits, and phrasing, so identity
resolution lives in application code and curated database records instead of the prompt.

New canonical exercises are curated separately. Workout logging can select an existing
canonical exercise or skip an unresolved item, but it cannot create a new canonical exercise.
This prevents accidental proliferation of near-duplicate identities.

## Behavior

Resolution runs after LLM extraction and before persistence.

1. The LLM returns a `Session -> Exercise -> Set` schema.
2. The resolver loads aliases from the database.
3. Each extracted exercise name is matched against normalized aliases.
4. Exact alias matches resolve automatically.
5. Fuzzy matches resolve automatically only when there is no close competing canonical.
6. Ambiguous matches prompt the user to choose a canonical exercise.
7. Unknown names prompt the user to choose from existing canonicals or skip.
8. Confirmed choices are written back as aliases, unless the command is running as a dry run.
9. `--save` is blocked if any exercise remains unresolved.

## Acceptance Criteria

- Every saved `Exercise` record links to a `CanonicalExercise` via `canonical_exercise`.
- Known aliases, such as `rdl` and `romanian dl`, resolve without user input.
- Misspellings within tolerance of a single canonical resolve automatically.
- Close fuzzy matches across multiple canonicals are treated as ambiguous, even if the best
  score is high.
- Ambiguous inputs prompt the user to pick a canonical before saving.
- Unknown inputs prompt the user to pick from existing canonicals or skip the exercise.
- Unknown inputs do not create new canonical exercises.
- Confirmed user choices are persisted as aliases so future identical inputs resolve
  automatically.
- Dry runs print the resolved session without writing aliases or sessions.
- If any exercise is skipped, `--save` fails instead of creating unresolved `Exercise` rows.
- Normalized alias conflicts fail loudly instead of depending on database row order.

## Test Coverage

Expected test coverage lives in `gym_coach/tests.py`.

- Schema tests cover the current `Session -> Exercise -> Set` extraction shape.
- Resolver unit tests cover normalization, exact matches, fuzzy matches, ambiguity, and
  unknown names.
- Resolution integration tests cover database alias loading, prompting, alias write-back,
  dry-run behavior, deduplication, fixture behavior, and normalized alias conflicts.
- Service tests cover persistence of `canonical_exercise` and rejection of unresolved
  exercises.
- Command formatter tests cover the resolved session display and skipped exercise detection.

When this feature changes, update the relevant acceptance criteria and add or adjust tests in
the same change.

## Operational Notes

After running migrations on a fresh database, seed the curated exercise list and aliases:

```bash
.venv/bin/python manage.py loaddata gym_coach/fixtures/canonical_exercises.json
```

Manual prompt test:

```bash
.venv/bin/python manage.py test_workout_prompt "bench press 5x5 100kg"
```

Use `--save` to persist the resolved session:

```bash
.venv/bin/python manage.py test_workout_prompt "bench press 5x5 100kg" --save
```

## Dependencies and Precedence

Depends on:

- Workout extraction producing `SessionSchema`.
- Seeded canonical exercises and aliases.

Precedence rules:

- This feature owns canonical exercise identity for saved workouts.
- If LLM extraction behavior conflicts with this feature, preserve the raw extracted exercise
  name but require local resolution before saving.
- If a future feature needs unresolved exercises to be stored, it must explicitly update this
  document and the persistence tests.

## Change History

- 2026-05-04: Added local exercise identity resolution, canonical exercise persistence,
  fixture seed data, CLI resolved-session display, skipped-save blocking, and alias conflict
  detection.
