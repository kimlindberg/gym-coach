# Gym Coach

Gym Coach is a small Django app for logging workouts with help from
generative AI. The current workflow turns free-form workout notes into
structured sessions, exercises, and sets so a lifter can record training
quickly without filling out every field by hand.

The project is intended to grow into a more complete coaching tool that can
create workout programs, track progress, and give useful feedback based on a
training history.

## Requirements

- Python 3.14 or newer
- [uv](https://docs.astral.sh/uv/)
- An Anthropic API key for AI workout extraction

## Install

Clone the repository and install the Python dependencies:

```bash
uv sync
```

Create a `.env` file in the project root and add your Anthropic API key:

```bash
ANTHROPIC_API_KEY=your_api_key_here
```

Set up the local SQLite database:

```bash
.venv/bin/python manage.py migrate
```

Optionally create an admin user:

```bash
.venv/bin/python manage.py createsuperuser
```

## Start

Run the Django development server:

```bash
.venv/bin/python manage.py runserver
```

Then open the app at:

```text
http://127.0.0.1:8000/
```

The Django admin is available at:

```text
http://127.0.0.1:8000/admin/
```

## Test Workout Extraction

Use the manual prompt command to try AI workout extraction:

```bash
.venv/bin/python manage.py test_workout_prompt "bench press 5x5 100kg"
```

Add `--save` to persist the extracted session, exercises, and sets:

```bash
.venv/bin/python manage.py test_workout_prompt "bench press 5x5 100kg" --save
```
