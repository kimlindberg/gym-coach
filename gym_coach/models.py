from django.db import models
from django.utils import timezone


class Session(models.Model):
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


class Goal(models.Model):
    description = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "goals"


class Equipment(models.Model):
    name = models.CharField(max_length=255, unique=True)

    class Meta:
        db_table = "equipment"
