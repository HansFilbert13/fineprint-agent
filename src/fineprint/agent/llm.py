"""How the agent talks to an LLM. AREA 1 owns this file."""
from __future__ import annotations
import json
from typing import Protocol, TypeVar
from pydantic import BaseModel
from fineprint import config

Reply = TypeVar("Reply", bound=BaseModel)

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
            )
        self.client = client

    def ask(self, role: str, prompt: str, reply_type: type[Reply]) -> Reply:
        schema = reply_type.model_json_schema()
        response = self.client.chat.completions.create(
            model=config.LLM_MODEL,
            temperature=0,
            messages=[
                {
                    "role": "system",
                    "content": f"You are the {role}. Reply only with JSON "
                    f"that fits this schema: {json.dumps(schema)}",
                },
                {"role": "user", "content": prompt},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {"name": reply_type.__name__, "schema": schema},
            },
        )
        return reply_type.model_validate_json(response.choices[0].message.content or "")