from contextlib import AbstractContextManager
from typing import Any, cast

from django.db import transaction
from django.utils import timezone

from .models import CanonicalExercise, Exercise, Session, Set
from .schemas import SessionSchema


def create_session_from_schema(
    schema: SessionSchema,
    canonical_map: dict[str, CanonicalExercise | None],
) -> Session:
    with cast(AbstractContextManager[Any], transaction.atomic()):
        session_values: dict[str, Any] = {"name": schema.name, "notes": schema.notes}
        if schema.logged_at is not None:
            logged_at = schema.logged_at
            if timezone.is_naive(logged_at):
                logged_at = timezone.make_aware(
                    logged_at,
                    timezone.get_current_timezone(),
                )

            session_values["logged_at"] = logged_at

        session = Session.objects.create(**session_values)  # pyright: ignore[reportAttributeAccessIssue]

        for exercise_schema in schema.exercises:
            canonical = canonical_map.get(exercise_schema.name)
            if canonical is None:
                raise ValueError(
                    f"Cannot create exercise '{exercise_schema.name}' without a canonical exercise."
                )

            exercise = Exercise.objects.create(  # pyright: ignore[reportAttributeAccessIssue]
                session=session,
                name=exercise_schema.name,
                canonical_exercise=canonical,
                order=exercise_schema.order,
            )

            Set.objects.bulk_create(  # pyright: ignore[reportAttributeAccessIssue]
                [
                    Set(
                        exercise=exercise,
                        reps=set_schema.reps,
                        weight=set_schema.weight,
                        rpe=set_schema.rpe,
                        order=set_schema.order,
                    )
                    for set_schema in exercise_schema.sets
                ]
            )

        return session
