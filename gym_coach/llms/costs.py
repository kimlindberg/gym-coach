import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from django.conf import settings


DEFAULT_COST_LOG_FILENAME = "llm_costs.jsonl"


class CostLogger:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_cost_log_path()

    def log(self, entry: dict[str, Any]) -> None:
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            **entry,
        }

        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as log_file:
            log_file.write(json.dumps(entry, sort_keys=True) + "\n")


def default_cost_log_path() -> Path:
    if settings.configured:
        return Path(settings.BASE_DIR) / DEFAULT_COST_LOG_FILENAME

    return Path.cwd() / DEFAULT_COST_LOG_FILENAME
