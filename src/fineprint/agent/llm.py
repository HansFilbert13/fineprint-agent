"""How the agent talks to an LLM. AREA 1 owns this file."""
from __future__ import annotations
import json
from typing import Any, Protocol, TypeVar
from pydantic import BaseModel, ValidationError
from fineprint import config

Reply = TypeVar("Reply", bound=BaseModel)

MAX_TRIES = 3  # how often to ask when the reply does not fit the format

class LLM(Protocol):
    """Anything with this ask() method can be used as the agent's LLM."""

    def ask(self, role: str, prompt: str, reply_type: type[Reply]) -> Reply: ...


class ChatLLM:
    """A real LLM: Ollama now, or any other OpenAI-style service later."""

    def __init__(self, client=None):
        if client is None:
            from openai import OpenAI

            client = OpenAI(
                base_url=config.LLM_BASE_URL,
                api_key=config.LLM_API_KEY,
                timeout=300,
                max_retries=0,
            )
        self.client = client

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
        for tries_left in reversed(range(MAX_TRIES)):
            response = self.client.chat.completions.create(
                model=config.LLM_MODEL,
                temperature=0,
                extra_body=extra,
                messages=messages,
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": reply_type.__name__, "schema": schema},
                },
            )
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
