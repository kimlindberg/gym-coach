from django.core.management.base import BaseCommand
from django.conf import settings

from gym_coach.llms import AnthropicLLMClient
from gym_coach.schemas import SessionSchema
from gym_coach.services import create_session_from_schema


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

        for skipped in result.skipped:
            self.stderr.write(
                self.style.WARNING(f"Skipped '{skipped.name}': {skipped.reason}")  # pyright: ignore[reportAttributeAccessIssue]
            )

        if not result.exercises:
            self.stderr.write(
                self.style.ERROR("No exercises could be extracted from the workout text.")  # pyright: ignore[reportAttributeAccessIssue]
            )
            return

        self.stdout.write(result.model_dump_json(indent=2))

        if options["save"]:
            session = create_session_from_schema(result)
            self.stdout.write(f"Saved session {session.id}")  # pyright: ignore[reportAttributeAccessIssue]
