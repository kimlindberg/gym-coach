import json
from pathlib import Path
from unittest.mock import mock_open, patch

from django.test import TestCase
from django.utils import timezone
from pydantic import ValidationError

from .llms import CostLogger, load_prompt
from .models import Session
from .schemas import SessionSchema
from .services import create_session_from_schema


class SessionSchemaTests(TestCase):
    def test_set_defaults_unknown_reps_and_weight_to_zero(self):
        schema = SessionSchema.model_validate(
            {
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
                    "exercises": [
                        {
                            "sets": [{"reps": 5, "weight": 100}],
                        }
                    ]
                }
            )

    def test_session_with_no_exercises_is_valid(self):
        schema = SessionSchema.model_validate({"exercises": []})
        self.assertEqual(schema.exercises, [])

class CreateSessionFromSchemaTests(TestCase):
    def test_creates_session_with_exercises_and_sets(self):
        schema = SessionSchema.model_validate(
            {
                "logged_at": "2026-05-04T10:30:00",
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

        session = create_session_from_schema(schema)

        self.assertEqual(Session.objects.count(), 1)  # pyright: ignore[reportAttributeAccessIssue]
        self.assertEqual(session.notes, "LLM import")
        self.assertTrue(timezone.is_aware(session.logged_at))
        exercises = session.exercises  # pyright: ignore[reportAttributeAccessIssue]
        self.assertEqual(exercises.count(), 1)
        self.assertEqual(exercises.get().sets.count(), 5)

    def test_defaults_logged_at_when_schema_omits_it(self):
        before = timezone.now()
        schema = SessionSchema.model_validate(
            {
                "exercises": [
                    {
                        "name": "squat",
                        "order": 0,
                        "sets": [{"reps": 5, "weight": 100, "rpe": 8}],
                    }
                ],
            }
        )

        session = create_session_from_schema(schema)

        self.assertGreaterEqual(session.logged_at, before)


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
