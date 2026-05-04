# Project Instructions

## Commit Messages

Use Conventional Commits:

- `feat: ...` for new features
- `fix: ...` for bug fixes
- `docs: ...` for documentation
- `chore: ...` for maintenance
- `test: ...` for tests
- `refactor: ...` for code changes that do not alter behavior

Keep the subject under 72 characters.
Use imperative mood.
Do not add AI attribution or co-authored-by trailers.

## Django

Before finalizing code changes, run:

```bash
.venv/bin/python manage.py check
uv run pyright
.venv/bin/python manage.py test
```

For model changes, create migrations with:

```bash
.venv/bin/python manage.py makemigrations
```

Then verify migrations with:

```bash
.venv/bin/python manage.py migrate
```

## Project Context

- Workout extraction uses Pydantic schemas in `gym_coach/schemas.py`. Keep the schema focused on the current `Session -> Exercise -> Set` workflow unless the user asks for more.
- LLM access is abstracted under `gym_coach/llms/`. `AnthropicLLMClient` is currently the only concrete provider.
- Anthropic credentials are loaded from `.env` via `ANTHROPIC_API_KEY`; do not commit `.env`.
- The sample extraction prompt lives at `gym_coach/prompts/extract_workout.md`.
- The manual test path is:

```bash
.venv/bin/python manage.py test_workout_prompt "bench press 5x5 100kg"
```

Use `--save` to persist the extracted session, exercises, and sets to Django models.
- LLM cost logging is append-only JSON Lines via `llm_costs.jsonl`; keep runtime cost logs ignored.
- Static checking uses `pyrightconfig.json` as the single source of truth. It is intentionally tuned for a Django app and suppresses noisy BasedPyright warnings for missing Django stubs and unknown dynamic Django types.
- Where Django's missing stubs still cause Pyright errors (e.g. `.objects`, reverse relations, `IntegerField(default=0)`), suppress them with a targeted inline comment — `# pyright: ignore[reportAttributeAccessIssue]` or `# pyright: ignore[reportArgumentType]` — rather than wrapping the expression in `cast(Any, ...)`.
