"""How the agent talks to an LLM. AREA 1 owns this file."""
from __future__ import annotations
import json
from typing import Any, Protocol, TypeVar
from pydantic import BaseModel, ValidationError
from fineprint import config

Reply = TypeVar("Reply", bound=BaseModel)

MAX_REPLY_TOKENS = 8000  # SCNet cuts a reply at 4096 if we do not ask for more
MAX_TRIES = 3  # how often to ask when the reply does not fit the format

class LLM(Protocol):
    """Anything with this ask() method can be used as the agent's LLM."""

    def ask(self, role: str, prompt: str, reply_type: type[Reply]) -> Reply: ...


class ChatLLM:
    """A real LLM: Ollama, SCNet or any other OpenAI-style service. See config.py."""

    def __init__(self, client=None):
        if client is None:
            if not config.LLM_API_KEY:
                raise ValueError(f"No API key for {config.LLM_PROVIDER}. Add it to .env")
            from openai import OpenAI

            client = OpenAI(
                base_url=config.LLM_BASE_URL,
                api_key=config.LLM_API_KEY,
                timeout=300,
                max_retries=config.LLM_RETRIES,
            )
        self.client = client
        self.usage = {"input": 0, "output": 0}  # tokens used by the last ask()

    def ask(self, role: str, prompt: str, reply_type: type[Reply]) -> Reply:
        schema = reply_type.model_json_schema()
        extra = {"reasoning_effort": config.LLM_REASONING} if config.LLM_REASONING else {}
        messages: list[Any] = [
            {
                "role": "system",
                "content": f"You are the {role}. Reply only with JSON "
                f"that fits this schema: {json.dumps(schema)}",
            },
            {"role": "user", "content": prompt},
        ]
        self.usage = {"input": 0, "output": 0}
        for tries_left in reversed(range(MAX_TRIES)):
            try:
                response = self.client.chat.completions.create(
                    model=config.LLM_MODEL,
                    temperature=0,
                    max_tokens=MAX_REPLY_TOKENS,
                    extra_body=extra,
                    messages=messages,
                    response_format={
                        "type": "json_schema",
                        "json_schema": {"name": reply_type.__name__, "schema": schema},
                    },
                )
            except Exception as error:
                if type(error).__name__ != "APIConnectionError":
                    raise
                raise ConnectionError(
                    f"Cannot reach {config.LLM_PROVIDER} at {config.LLM_BASE_URL}. "
                    "Is it running, and is LLM_PROVIDER right in .env?"
                ) from error
            if usage := getattr(response, "usage", None):
                self.usage["input"] += usage.prompt_tokens
                self.usage["output"] += usage.completion_tokens
            text = response.choices[0].message.content or ""
            try:
                return reply_type.model_validate_json(text)
            except ValidationError as error:
                if not tries_left:
                    raise
                # Show the model its mistake. The same prompt would give the same reply.
                messages += [
                    {"role": "assistant", "content": text},
                    {
                        "role": "user",
                        "content": f"That reply was not valid: {str(error)[:500]}\n"
                        "Reply again with only the corrected JSON.",
                    },
                ]
        raise AssertionError("unreachable")
