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
```

For model changes, create migrations with:

```bash
.venv/bin/python manage.py makemigrations
```

Then verify migrations with:

```bash
.venv/bin/python manage.py migrate
```
