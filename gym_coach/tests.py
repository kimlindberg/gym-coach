import json
from pathlib import Path
from unittest.mock import mock_open, patch

from django.contrib.admin.sites import AdminSite
from django.test import TestCase
from django.utils import timezone
from pydantic import ValidationError

from .admin import SessionAdmin
from .llms import CostLogger, load_prompt
from .management.commands.test_workout_prompt import (
    format_resolved_session,
    unresolved_exercise_names,
)
from .models import CanonicalExercise, ExerciseAlias, Session
from .resolution import ExerciseAliasConflictError, resolve_session
from .resolver import Ambiguous, Resolved, Unknown, normalize, resolve
from .schemas import SessionSchema
from .services import create_session_from_schema


class SessionSchemaTests(TestCase):
    def test_set_defaults_unknown_reps_and_weight_to_zero(self):
        schema = SessionSchema.model_validate(
            {
                "name": "Chest",
                "exercises": [
                    {
                        "name": "bench press",
                        "sets": [{"weight": 100}],
                    }
                ]
            }
        )

        workout_set = schema.exercises[0].sets[0]
        self.assertEqual(workout_set.reps, 0)
        self.assertEqual(workout_set.weight, 100)

    def test_exercise_defaults_missing_sets_to_one_unknown_set(self):
        schema = SessionSchema.model_validate(
            {
                "name": "Back",
                "exercises": [
                    {
                        "name": "pull ups",
                    }
                ]
            }
        )

        self.assertEqual(len(schema.exercises[0].sets), 1)
        self.assertEqual(schema.exercises[0].sets[0].reps, 0)
        self.assertEqual(schema.exercises[0].sets[0].weight, 0)

    def test_exercises_accept_json_string_with_unknown_reps(self):
        schema = SessionSchema.model_validate(
            {
                "name": "Chest",
                "exercises": (
                    '[{"name": "bench press", "sets": [{"weight": 100, "rpe": null}]}]'
                )
            }
        )

        workout_set = schema.exercises[0].sets[0]
        self.assertEqual(workout_set.reps, 0)
        self.assertEqual(workout_set.weight, 100)

    def test_exercise_requires_name(self):
        with self.assertRaises(ValidationError):
            SessionSchema.model_validate(
                {
                    "name": "Chest",
                    "exercises": [
                        {
                            "sets": [{"reps": 5, "weight": 100}],
                        }
                    ]
                }
            )

    def test_session_with_no_exercises_is_valid(self):
        schema = SessionSchema.model_validate({"name": "Workout", "exercises": []})
        self.assertEqual(schema.exercises, [])

class CreateSessionFromSchemaTests(TestCase):
    def test_creates_session_with_exercises_and_sets(self):
        canonical_objects = CanonicalExercise.objects  # pyright: ignore[reportAttributeAccessIssue]
        canonical = canonical_objects.create(name="bench press")
        schema = SessionSchema.model_validate(
            {
                "logged_at": "2026-05-04T10:30:00",
                "name": "Chest",
                "notes": "LLM import",
                "exercises": [
                    {
                        "name": "bench press",
                        "order": 0,
                        "sets": [
                            {"reps": 5, "weight": 105, "rpe": None},
                            {"reps": 5, "weight": 100, "rpe": None},
                            {"reps": 5, "weight": 100, "rpe": None},
                            {"reps": 5, "weight": 100, "rpe": None},
                            {"reps": 5, "weight": 100, "rpe": None},
                        ],
                    }
                ],
            }
        )

        session = create_session_from_schema(schema, {"bench press": canonical})

        self.assertEqual(Session.objects.count(), 1)  # pyright: ignore[reportAttributeAccessIssue]
        self.assertEqual(session.name, "Chest")
        self.assertEqual(session.notes, "LLM import")
        self.assertTrue(timezone.is_aware(session.logged_at))
        exercises = session.exercises  # pyright: ignore[reportAttributeAccessIssue]
        self.assertEqual(exercises.count(), 1)
        self.assertEqual(exercises.get().canonical_exercise, canonical)
        self.assertEqual(exercises.get().sets.count(), 5)

    def test_defaults_logged_at_when_schema_omits_it(self):
        canonical_objects = CanonicalExercise.objects  # pyright: ignore[reportAttributeAccessIssue]
        canonical = canonical_objects.create(name="squat")
        before = timezone.now()
        schema = SessionSchema.model_validate(
            {
                "name": "Legs",
                "exercises": [
                    {
                        "name": "squat",
                        "order": 0,
                        "sets": [{"reps": 5, "weight": 100, "rpe": 8}],
                    }
                ],
            }
        )

        session = create_session_from_schema(schema, {"squat": canonical})

        self.assertGreaterEqual(session.logged_at, before)

    def test_persists_canonical_exercise_when_map_is_provided(self):
        canonical_objects = CanonicalExercise.objects  # pyright: ignore[reportAttributeAccessIssue]
        canonical = canonical_objects.create(name="bench press")
        schema = SessionSchema.model_validate(
            {
                "name": "Chest",
                "exercises": [
                    {
                        "name": "bench",
                        "sets": [{"reps": 5, "weight": 100}],
                    }
                ],
            }
        )

        session = create_session_from_schema(schema, {"bench": canonical})

        exercise = session.exercises.get()  # pyright: ignore[reportAttributeAccessIssue]
        self.assertEqual(exercise.canonical_exercise, canonical)

    def test_rejects_unresolved_exercise_when_map_is_provided(self):
        schema = SessionSchema.model_validate(
            {
                "name": "Full Body",
                "exercises": [
                    {
                        "name": "unknown movement",
                        "sets": [{"reps": 5, "weight": 100}],
                    }
                ],
            }
        )

        with self.assertRaises(ValueError):
            create_session_from_schema(schema, {"unknown movement": None})

        self.assertEqual(Session.objects.count(), 0)  # pyright: ignore[reportAttributeAccessIssue]


class FormatResolvedSessionTests(TestCase):
    def test_includes_resolved_canonical_exercise_and_sets(self):
        canonical = CanonicalExercise(name="bench press")
        schema = SessionSchema.model_validate(
            {
                "logged_at": "2026-05-04T10:30:00",
                "name": "Chest",
                "notes": "LLM import",
                "exercises": [
                    {
                        "name": "bench",
                        "order": 0,
                        "sets": [
                            {"reps": 5, "weight": 100, "rpe": 8, "order": 0},
                            {"reps": 4, "weight": 100, "rpe": None, "order": 1},
                        ],
                    }
                ],
            }
        )

        output = format_resolved_session(schema, {"bench": canonical})

        self.assertIn("Resolved Django session:", output)
        self.assertIn("Name: Chest", output)
        self.assertIn("Notes: LLM import", output)
        self.assertIn("Exercise | Canonical", output)
        self.assertIn("bench    | bench press", output)
        self.assertIn("5    | 100", output)
        self.assertIn("4    | 100", output)
        self.assertIn("-   | 0", output)

    def test_unresolved_exercise_names_returns_skipped_entries(self):
        canonical = CanonicalExercise(name="bench press")

        self.assertEqual(
            unresolved_exercise_names({"bench": canonical, "mystery": None}),
            ["mystery"],
        )


class SessionAdminTests(TestCase):
    def test_session_visualization_renders_saved_exercises_and_sets(self):
        canonical_objects = CanonicalExercise.objects  # pyright: ignore[reportAttributeAccessIssue]
        canonical = canonical_objects.create(name="bench press")
        schema = SessionSchema.model_validate(
            {
                "name": "Chest",
                "notes": "Admin preview",
                "exercises": [
                    {
                        "name": "<bench>",
                        "order": 0,
                        "sets": [
                            {"reps": 5, "weight": 100, "rpe": 8, "order": 0},
                            {"reps": 4, "weight": 100, "rpe": None, "order": 1},
                        ],
                    }
                ],
            }
        )
        session = create_session_from_schema(schema, {"<bench>": canonical})
        session_admin = SessionAdmin(Session, AdminSite())

        html = str(session_admin.session_visualization(session))  # pyright: ignore[reportAttributeAccessIssue]

        self.assertIn("border-base-200", html)
        self.assertIn("data-label=\"Exercise\"", html)
        self.assertIn("Weight (kg)", html)
        self.assertIn("&lt;bench&gt;", html)
        self.assertIn("bench press", html)
        self.assertRegex(html, r">\s*5\s*<")
        self.assertRegex(html, r">\s*100\s*<")
        self.assertRegex(html, r">\s*-\s*<")
        self.assertNotIn("Exercise order", html)
        self.assertNotIn("Set order", html)
        self.assertEqual(html.count("data-label=\"Exercise\""), 1)


class NormalizeTests(TestCase):
    def test_lowercases_and_strips(self):
        self.assertEqual(normalize("  Back Squat  "), "back squat")

    def test_collapses_whitespace(self):
        self.assertEqual(normalize("bench   press"), "bench press")

    def test_removes_punctuation(self):
        self.assertEqual(normalize("pull-up"), "pull up")

    def test_strips_accents(self):
        self.assertEqual(normalize("café"), "cafe")


class ResolverTests(TestCase):
    def setUp(self):
        self.alias_map = {
            "romanian deadlift": "romanian deadlift",
            "rdl": "romanian deadlift",
            "romanian dl": "romanian deadlift",
            "back squat": "back squat",
            "bck squat": "back squat",
            "front squat": "front squat",
            "bench press": "bench press",
            "bench": "bench press",
            "overhead press": "overhead press",
            "ohp": "overhead press",
        }

    def test_exact_match(self):
        result = resolve("rdl", self.alias_map)
        self.assertIsInstance(result, Resolved)
        assert isinstance(result, Resolved)
        self.assertEqual(result.canonical_name, "romanian deadlift")
        self.assertEqual(result.score, 1.0)

    def test_exact_match_case_insensitive(self):
        result = resolve("RDL", self.alias_map)
        self.assertIsInstance(result, Resolved)
        assert isinstance(result, Resolved)
        self.assertEqual(result.canonical_name, "romanian deadlift")

    def test_fuzzy_match_misspelling(self):
        result = resolve("bck sqaut", self.alias_map)
        self.assertIsInstance(result, Resolved)
        assert isinstance(result, Resolved)
        self.assertEqual(result.canonical_name, "back squat")

    def test_ambiguous_returns_ambiguous(self):
        # "bck squat" alias makes "squat" resolve to "back squat" in the full map,
        # so use a minimal map that is genuinely equidistant between two canonicals.
        alias_map = {"back squat": "back squat", "front squat": "front squat"}
        result = resolve("squat", alias_map)
        self.assertIsInstance(result, Ambiguous)

    def test_close_high_confidence_matches_still_return_ambiguous(self):
        alias_map = {
            "bench press": "bench press",
            "bench pres": "bench press machine",
        }

        result = resolve("bench pess", alias_map)

        self.assertIsInstance(result, Ambiguous)

    def test_unknown_returns_unknown(self):
        result = resolve("xyzzy flibbertigibbet", self.alias_map)
        self.assertIsInstance(result, Unknown)

    def test_full_name_exact(self):
        result = resolve("romanian deadlift", self.alias_map)
        self.assertIsInstance(result, Resolved)
        assert isinstance(result, Resolved)
        self.assertEqual(result.score, 1.0)


class ResolveSessionTests(TestCase):
    def setUp(self):
        canonical_objects = CanonicalExercise.objects  # pyright: ignore[reportAttributeAccessIssue]
        alias_objects = ExerciseAlias.objects  # pyright: ignore[reportAttributeAccessIssue]

        self.rdl = canonical_objects.create(name="romanian deadlift")
        alias_objects.create(alias="rdl", canonical_exercise=self.rdl)
        alias_objects.create(alias="romanian deadlift", canonical_exercise=self.rdl)

        self.back_squat = canonical_objects.create(name="back squat")
        alias_objects.create(alias="back squat", canonical_exercise=self.back_squat)
        alias_objects.create(alias="bck squat", canonical_exercise=self.back_squat)

        self.front_squat = canonical_objects.create(name="front squat")
        alias_objects.create(alias="front squat", canonical_exercise=self.front_squat)

        # "squat a" / "squat b" both score 0.833 against "squat" (5 chars in a 7-char
        # alias), which beats all other aliases and creates genuine ambiguity.
        self.squat_a = canonical_objects.create(name="squat variant a")
        alias_objects.create(alias="squat a", canonical_exercise=self.squat_a)
        self.squat_b = canonical_objects.create(name="squat variant b")
        alias_objects.create(alias="squat b", canonical_exercise=self.squat_b)

    def _make_schema(self, *names):
        return SessionSchema.model_validate(
            {
                "name": "Workout",
                "exercises": [
                    {"name": n, "sets": [{"reps": 5, "weight": 100}]} for n in names
                ],
            }
        )

    def test_known_alias_resolves_automatically(self):
        schema = self._make_schema("rdl")
        result = resolve_session(schema, dry_run=True)
        self.assertEqual(result["rdl"], self.rdl)

    def test_misspelling_resolves_automatically(self):
        schema = self._make_schema("bck sqaut")
        result = resolve_session(schema, dry_run=True)
        self.assertEqual(result["bck sqaut"], self.back_squat)

    def test_ambiguous_name_prompts_user(self):
        schema = self._make_schema("squat")
        responses = iter(["1"])  # user picks first candidate
        result = resolve_session(schema, ask=lambda _: next(responses), dry_run=True)
        self.assertIsNotNone(result["squat"])

    def test_user_skip_returns_none(self):
        schema = self._make_schema("squat")
        responses = iter(["0"])
        result = resolve_session(schema, ask=lambda _: next(responses), dry_run=True)
        self.assertIsNone(result["squat"])

    def test_unknown_name_prompts_user_for_existing_canonical(self):
        schema = self._make_schema("xyzzy flibbertigibbet")
        responses = iter(["1"])
        result = resolve_session(schema, ask=lambda _: next(responses), dry_run=True)
        self.assertIsNotNone(result["xyzzy flibbertigibbet"])

    def test_confirmed_fuzzy_match_writes_alias(self):
        schema = self._make_schema("bck sqaut")
        resolve_session(schema, dry_run=False)
        alias_objects = ExerciseAlias.objects  # pyright: ignore[reportAttributeAccessIssue]
        self.assertTrue(
            alias_objects.filter(alias="bck sqaut", canonical_exercise=self.back_squat).exists()
        )

    def test_confirmed_user_choice_writes_alias(self):
        schema = self._make_schema("squat")
        responses = iter(["1"])
        resolve_session(schema, ask=lambda _: next(responses), dry_run=False)
        alias_objects = ExerciseAlias.objects  # pyright: ignore[reportAttributeAccessIssue]
        self.assertTrue(alias_objects.filter(alias="squat").exists())

    def test_deduplicate_same_exercise_in_session(self):
        schema = self._make_schema("rdl", "rdl")
        result = resolve_session(schema, dry_run=True)
        self.assertEqual(len(result), 1)

    def test_dry_run_does_not_write_alias(self):
        schema = self._make_schema("bck sqaut")
        resolve_session(schema, dry_run=True)
        alias_objects = ExerciseAlias.objects  # pyright: ignore[reportAttributeAccessIssue]
        self.assertFalse(alias_objects.filter(alias="bck sqaut").exists())

    def test_normalized_alias_conflict_raises(self):
        canonical_objects = CanonicalExercise.objects  # pyright: ignore[reportAttributeAccessIssue]
        alias_objects = ExerciseAlias.objects  # pyright: ignore[reportAttributeAccessIssue]
        pull_up = canonical_objects.create(name="pull-up")
        pull_up_machine = canonical_objects.create(name="pull-up machine")
        alias_objects.create(alias="pull-up", canonical_exercise=pull_up)
        alias_objects.create(alias="pull up", canonical_exercise=pull_up_machine)
        schema = self._make_schema("pullup")

        with self.assertRaises(ExerciseAliasConflictError):
            resolve_session(schema, dry_run=True)


class ResolveSessionFixtureTests(TestCase):
    """
    Integration tests against the real canonical_exercises fixture.
    These catch regressions where threshold tuning causes known-ambiguous inputs
    to silently auto-resolve instead of prompting the user.
    """

    fixtures = ["gym_coach/fixtures/canonical_exercises.json"]

    def _make_schema(self, *names):
        return SessionSchema.model_validate(
            {
                "name": "Workout",
                "exercises": [
                    {"name": n, "sets": [{"reps": 5, "weight": 100}]} for n in names
                ],
            }
        )

    def test_rdl_resolves_automatically(self):
        schema = self._make_schema("rdl")
        result = resolve_session(schema, dry_run=True)
        self.assertEqual(result["rdl"].name, "romanian deadlift")  # type: ignore[union-attr]

    def test_bck_squat_misspelling_resolves_automatically(self):
        schema = self._make_schema("bck sqaut")
        result = resolve_session(schema, dry_run=True)
        self.assertEqual(result["bck sqaut"].name, "back squat")  # type: ignore[union-attr]

    def test_squat_alone_is_ambiguous(self):
        schema = self._make_schema("squat")
        responses = iter(["0"])  # skip
        result = resolve_session(schema, ask=lambda _: next(responses), dry_run=True)
        # If "squat" had auto-resolved, ask would never be called and the iterator
        # would be unused. The skip response proves the prompt fired.
        self.assertIsNone(result["squat"])

    def test_ohp_resolves_automatically(self):
        schema = self._make_schema("ohp")
        result = resolve_session(schema, dry_run=True)
        self.assertEqual(result["ohp"].name, "overhead press")  # type: ignore[union-attr]


class PromptLoadingTests(TestCase):
    def test_load_prompt_requires_all_template_values(self):
        with self.assertRaises(KeyError):
            load_prompt("gym_coach/prompts/extract_workout.md", {})


class CostLoggerTests(TestCase):
    def test_appends_json_lines(self):
        log_path = Path("llm_costs.jsonl")
        file_handle = mock_open()
        with patch.object(Path, "mkdir"), patch.object(Path, "open", file_handle):
            logger = CostLogger(log_path)

            logger.log({"provider": "anthropic", "estimated_cost_usd": 0.01})
            logger.log({"provider": "anthropic", "estimated_cost_usd": 0.02})

        lines = [call.args[0] for call in file_handle().write.call_args_list]

        self.assertEqual(len(lines), 2)
        self.assertEqual(json.loads(lines[0])["estimated_cost_usd"], 0.01)
        self.assertEqual(json.loads(lines[1])["estimated_cost_usd"], 0.02)
