from pathlib import Path
from string import Template
from typing import Any, Mapping, Protocol, TypeVar

from pydantic import BaseModel


T = TypeVar("T", bound=BaseModel)


class LLMClient(Protocol):
    def complete(
        self,
        *,
        prompt_file: str | Path,
        response_model: type[T],
        context: Mapping[str, Any] | None = None,
    ) -> T:
        """Call an LLM and validate the response into response_model."""
        ...


def load_prompt(prompt_file: str | Path, context: Mapping[str, Any] | None = None) -> str:
    prompt = Path(prompt_file).read_text(encoding="utf-8")
    if context is None:
        return prompt

    values = {key: str(value) for key, value in context.items()}
    return Template(prompt).substitute(values)
