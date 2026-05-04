import json
import os
from pathlib import Path
from typing import Any, Mapping

from anthropic import (
    Anthropic,
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    RateLimitError,
)
from dotenv import load_dotenv
from pydantic import BaseModel
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from .base import T, load_prompt
from .costs import CostLogger

load_dotenv()


def _decode_json_strings(obj: Any) -> Any:
    """Recursively parse string values that the LLM accidentally JSON-encoded."""
    if isinstance(obj, str):
        stripped = obj.strip()
        if stripped.startswith(("{", "[")):
            try:
                return json.loads(stripped)
            except json.JSONDecodeError:
                pass
    elif isinstance(obj, dict):
        return {k: _decode_json_strings(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_decode_json_strings(v) for v in obj]
    return obj


DEFAULT_MODEL = "claude-haiku-4-5-20251001"
DEFAULT_MAX_TOKENS = 4096

# USD per 1M tokens. Override this in AnthropicLLMClient if pricing changes.
DEFAULT_PRICES_PER_MILLION = {
    DEFAULT_MODEL: {
        "input": 0.80,
        "output": 4.00,
    },
}


class AnthropicLLMClient:
    def __init__(
        self,
        *,
        model: str | None = None,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        cost_log_path: str | Path | None = None,
        cost_logger: CostLogger | None = None,
        prices_per_million: Mapping[str, Mapping[str, float]] | None = None,
        api_key: str | None = None,
    ) -> None:
        self.model = model or os.getenv("ANTHROPIC_MODEL", DEFAULT_MODEL)
        self.max_tokens = max_tokens
        self.cost_logger = cost_logger or CostLogger(cost_log_path)
        self.prices_per_million = prices_per_million or DEFAULT_PRICES_PER_MILLION
        self.client = Anthropic(api_key=api_key or os.environ["ANTHROPIC_API_KEY"])

    @retry(
        retry=retry_if_exception_type(
            (APIConnectionError, APITimeoutError, InternalServerError, RateLimitError)
        ),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    def complete(
        self,
        *,
        prompt_file: str | Path,
        response_model: type[T],
        context: Mapping[str, Any] | None = None,
    ) -> T:
        prompt = load_prompt(prompt_file, context)
        tool_name = self._tool_name(response_model)

        message = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            messages=[{"role": "user", "content": prompt}],
            tools=[
                {
                    "name": tool_name,
                    "description": f"Return a valid {response_model.__name__} object.",
                    "input_schema": response_model.model_json_schema(),
                }
            ],
            tool_choice={"type": "tool", "name": tool_name},
        )

        self._log_cost(message)
        return response_model.model_validate(
            self._extract_tool_input(message, tool_name)
        )

    def _extract_tool_input(self, message: Any, tool_name: str) -> dict[str, Any]:
        for block in message.content:
            if (
                getattr(block, "type", None) == "tool_use"
                and getattr(block, "name", None) == tool_name
            ):
                return _decode_json_strings(dict(block.input))  # type: ignore[return-value]

        raise ValueError(
            f"Anthropic response did not include the expected {tool_name} tool output."
        )

    def _log_cost(self, message: Any) -> None:
        usage = message.usage
        input_tokens = int(getattr(usage, "input_tokens", 0) or 0)
        output_tokens = int(getattr(usage, "output_tokens", 0) or 0)
        cache_creation_input_tokens = int(
            getattr(usage, "cache_creation_input_tokens", 0) or 0
        )
        cache_read_input_tokens = int(getattr(usage, "cache_read_input_tokens", 0) or 0)
        estimated_cost_usd = self._estimate_cost(input_tokens, output_tokens)

        entry: dict[str, Any] = {
            "provider": "anthropic",
            "model": self.model,
            "message_id": getattr(message, "id", None),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cache_creation_input_tokens": cache_creation_input_tokens,
            "cache_read_input_tokens": cache_read_input_tokens,
        }
        if estimated_cost_usd is not None:
            entry["estimated_cost_usd"] = estimated_cost_usd

        self.cost_logger.log(entry)

    def _estimate_cost(self, input_tokens: int, output_tokens: int) -> float | None:
        prices = self.prices_per_million.get(self.model)
        if prices is None:
            return None

        input_cost = input_tokens * prices["input"] / 1_000_000
        output_cost = output_tokens * prices["output"] / 1_000_000
        return round(input_cost + output_cost, 8)

    def _tool_name(self, response_model: type[BaseModel]) -> str:
        return f"return_{response_model.__name__.lower()}"
