from django.db import models
from django.utils import timezone


class Session(models.Model):
    name = models.CharField(max_length=255)
    logged_at = models.DateTimeField(default=timezone.now)
    notes = models.TextField(null=True, blank=True)

    class Meta:
        db_table = "sessions"


class Exercise(models.Model):
    session = models.ForeignKey(
        Session,
        related_name="exercises",
        on_delete=models.CASCADE,
    )
    name = models.CharField(max_length=255)
    canonical_exercise = models.ForeignKey(
        "CanonicalExercise",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="exercises",
    )
    order = models.IntegerField(default=0)  # pyright: ignore[reportArgumentType]

    class Meta:
        db_table = "exercises"
        ordering = ["order"]


class Set(models.Model):
    exercise = models.ForeignKey(
        Exercise,
        related_name="sets",
        on_delete=models.CASCADE,
    )
    reps = models.IntegerField()
    weight = models.FloatField()
    rpe = models.FloatField(null=True, blank=True)
    order = models.IntegerField(default=0)  # pyright: ignore[reportArgumentType]

    class Meta:
        db_table = "sets"
        ordering = ["order"]


class CanonicalExercise(models.Model):
    name = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "canonical_exercises"

    def __str__(self) -> str:
        return self.name  # pyright: ignore[reportReturnType]


class ExerciseAlias(models.Model):
    canonical_exercise = models.ForeignKey(
        CanonicalExercise,
        related_name="aliases",
        on_delete=models.CASCADE,
    )
    alias = models.CharField(max_length=255, unique=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "exercise_aliases"

    def __str__(self) -> str:
        return f"{self.alias} → {self.canonical_exercise.name}"


class Goal(models.Model):
    description = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "goals"


class Equipment(models.Model):
    name = models.CharField(max_length=255, unique=True)

    class Meta:
        db_table = "equipment"
