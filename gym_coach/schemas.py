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


class SessionSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    logged_at: datetime | None = None
    notes: str | None = None
    exercises: list[ExerciseSchema] = Field(default_factory=list, min_length=1)
