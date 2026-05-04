import json
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SetSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    reps: int = Field(default=0, ge=0)
    weight: float = Field(default=0, ge=0)
    rpe: float | None = Field(default=None, ge=0, le=10)
    order: int = Field(default=0, ge=0)


class ExerciseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str = Field(..., min_length=1, max_length=255)
    order: int = Field(default=0, ge=0)
    sets: list[SetSchema] = Field(default_factory=lambda: [SetSchema()], min_length=1)

    @model_validator(mode="before")
    @classmethod
    def default_missing_sets(cls, data: Any) -> Any:
        if isinstance(data, dict) and not data.get("sets"):
            return {**data, "sets": [{}]}
        return data


class SessionSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str = Field(..., min_length=1, max_length=255)
    logged_at: datetime | None = None
    notes: str | None = None
    exercises: list[ExerciseSchema] = Field(default_factory=list)

    @field_validator("exercises", mode="before")
    @classmethod
    def decode_json_string(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value

        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
