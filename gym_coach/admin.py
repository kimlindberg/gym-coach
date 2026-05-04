from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group, User
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe
from unfold.admin import ModelAdmin
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from .models import (
    CanonicalExercise,
    Equipment,
    Exercise,
    Goal,
    Session,
    Set,
)


admin.site.unregister(User)
admin.site.unregister(Group)


def _display_value(value: object) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


class SessionExerciseRow(dict[str, object]):
    def __init__(self, cols: list[str], set_rows: list[list[str]]) -> None:
        super().__init__(
            cols=cols,
            table={
                "headers": ["Set", "Reps", "Weight (kg)", "RPE"],
                "rows": set_rows,
            },
        )


class SessionVisualizationComponent:
    def get_context_data(self, **kwargs):
        return kwargs


@admin.register(Session)
class SessionAdmin(ModelAdmin):
    readonly_fields = ("session_visualization",)
    fields = ("name", "logged_at", "notes", "session_visualization")
    list_display = ("id", "name", "logged_at", "notes")

    @admin.display(description="Session visualization")
    def session_visualization(self, obj: Session):
        rows: list[SessionExerciseRow] = []
        exercises = obj.exercises.select_related("canonical_exercise").prefetch_related("sets")  # pyright: ignore[reportAttributeAccessIssue]

        for exercise_index, exercise in enumerate(exercises, start=1):
            canonical = exercise.canonical_exercise
            canonical_name = canonical.name if canonical is not None else None
            set_rows: list[list[str]] = []
            for set_index, workout_set in enumerate(exercise.sets.all(), start=1):  # pyright: ignore[reportAttributeAccessIssue]
                set_rows.append(
                    [
                        str(set_index),
                        _display_value(workout_set.reps),
                        _display_value(workout_set.weight),
                        _display_value(workout_set.rpe),
                    ]
                )
            rows.append(
                SessionExerciseRow(
                    [
                        str(exercise_index),
                        exercise.name,
                        _display_value(canonical_name),
                        str(len(set_rows)),
                    ],
                    set_rows,
                )
            )

        return mark_safe(
            render_to_string(
                "unfold/components/table.html",
                {
                    "component": SessionVisualizationComponent(),
                    "striped": 1,
                    "table": {
                        "headers": [
                            "#",
                            "Exercise",
                            "Canonical",
                            "Sets",
                        ],
                        "rows": rows,
                        "collapsible": False,
                    },
                },
            )
        )


@admin.register(Exercise)
class ExerciseAdmin(ModelAdmin):
    pass


@admin.register(Set)
class SetAdmin(ModelAdmin):
    pass


@admin.register(CanonicalExercise)
class CanonicalExerciseAdmin(ModelAdmin):
    pass


@admin.register(Goal)
class GoalAdmin(ModelAdmin):
    pass


@admin.register(Equipment)
class EquipmentAdmin(ModelAdmin):
    pass


@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):  # pyright: ignore[reportGeneralTypeIssues]
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm


@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):  # pyright: ignore[reportGeneralTypeIssues]
    pass
