from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SetSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    reps: int = Field(..., gt=0)
    weight: float = Field(..., gt=0)
    rpe: float | None = Field(default=None, ge=0, le=10)
    order: int = Field(default=0, ge=0)


class ExerciseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str = Field(..., min_length=1, max_length=255)
    order: int = Field(default=0, ge=0)
    sets: list[SetSchema] = Field(default_factory=list, min_length=1)


class SkippedExercise(BaseModel):
    name: str = Field(..., min_length=1, description="Exercise name as given in the input.")
    reason: str = Field(..., min_length=1, description="Why it was excluded, e.g. 'no reps specified'.")


class SessionSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    logged_at: datetime | None = None
    notes: str | None = None
    exercises: list[ExerciseSchema] = Field(default_factory=list)
    skipped: list[SkippedExercise] = Field(
        default_factory=list,
        description="Exercises excluded because they lacked sufficient information.",
    )
