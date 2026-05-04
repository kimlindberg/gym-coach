from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from gym_coach.llms import AnthropicLLMClient
from gym_coach.models import CanonicalExercise, Session
from gym_coach.resolution import resolve_session
from gym_coach.schemas import SessionSchema
from gym_coach.services import create_session_from_schema


def _display_value(value: object) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def _format_table(headers: list[str], rows: list[list[str]]) -> str:
    widths = [
        max(len(header), *(len(row[i]) for row in rows))
        for i, header in enumerate(headers)
    ]
    header_line = " | ".join(header.ljust(widths[i]) for i, header in enumerate(headers))
    separator = "-+-".join("-" * width for width in widths)
    body = [
        " | ".join(cell.ljust(widths[i]) for i, cell in enumerate(row))
        for row in rows
    ]
    return "\n".join([header_line, separator, *body])


def format_resolved_session(
    schema: SessionSchema,
    canonical_map: dict[str, CanonicalExercise | None],
    *,
    session: Session | None = None,
) -> str:
    lines = ["Resolved Django session:"]
    if session is not None:
        lines.append(f"Session ID: {session.id}")  # pyright: ignore[reportAttributeAccessIssue]
    lines.append(f"Name: {_display_value(schema.name)}")
    lines.append(f"Logged at: {_display_value(schema.logged_at)}")
    lines.append(f"Notes: {_display_value(schema.notes)}")
    lines.append("")

    rows: list[list[str]] = []
    for exercise_index, exercise in enumerate(schema.exercises, start=1):
        canonical = canonical_map.get(exercise.name)
        canonical_name = canonical.name if canonical is not None else None
        for set_index, workout_set in enumerate(exercise.sets, start=1):
            rows.append(
                [
                    str(exercise_index),
                    exercise.name,
                    _display_value(canonical_name),
                    str(set_index),
                    _display_value(workout_set.reps),
                    _display_value(workout_set.weight),
                    _display_value(workout_set.rpe),
                    _display_value(exercise.order),
                    _display_value(workout_set.order),
                ]
            )

    lines.append(
        _format_table(
            [
                "#",
                "Exercise",
                "Canonical",
                "Set",
                "Reps",
                "Weight",
                "RPE",
                "Exercise order",
                "Set order",
            ],
            rows,
        )
    )
    return "\n".join(lines)


def unresolved_exercise_names(
    canonical_map: dict[str, CanonicalExercise | None],
) -> list[str]:
    return [name for name, canonical in canonical_map.items() if canonical is None]


class Command(BaseCommand):
    help = "Test the workout extraction prompt against Anthropic."

    def add_arguments(self, parser):
        parser.add_argument("workout_text")
        parser.add_argument(
            "--prompt-file",
            default=settings.BASE_DIR / "gym_coach/prompts/extract_workout.md",
            help="Prompt template file to send to the LLM.",
        )
        parser.add_argument(
            "--model",
            default=None,
            help="Anthropic model override. Defaults to ANTHROPIC_MODEL or the client default.",
        )
        parser.add_argument(
            "--save",
            action="store_true",
            help="Persist the extracted workout into the Django database.",
        )

    def handle(self, *args, **options):
        client = AnthropicLLMClient(model=options["model"])
        result = client.complete(
            prompt_file=options["prompt_file"],
            response_model=SessionSchema,
            context={"workout_text": options["workout_text"]},
        )

        if not result.exercises:
            self.stderr.write(
                self.style.ERROR("No exercises could be extracted from the workout text.")  # pyright: ignore[reportAttributeAccessIssue]
            )
            return

        self.stdout.write(result.model_dump_json(indent=2))

        self.stdout.write("\nResolving exercise identities:")
        canonical_map = resolve_session(
            result,
            dry_run=not options["save"],
            write=self.stdout.write,
        )

        skipped = unresolved_exercise_names(canonical_map)
        if skipped:
            self.stdout.write(
                self.style.WARNING(  # pyright: ignore[reportAttributeAccessIssue]
                    f"  Skipped exercises (no canonical match): {', '.join(skipped)}"
                )
            )

        if options["save"]:
            if skipped:
                self.stdout.write("")
                self.stdout.write(format_resolved_session(result, canonical_map))
                raise CommandError(
                    "Cannot save a session with unresolved exercises. "
                    "Choose a canonical exercise for each item or rerun without --save."
                )

            session = create_session_from_schema(result, canonical_map)
            self.stdout.write("")
            self.stdout.write(format_resolved_session(result, canonical_map, session=session))
            self.stdout.write(f"Saved session {session.id}")  # pyright: ignore[reportAttributeAccessIssue]
        else:
            self.stdout.write("")
            self.stdout.write(format_resolved_session(result, canonical_map))
