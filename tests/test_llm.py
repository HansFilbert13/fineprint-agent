from types import SimpleNamespace

import pytest
from pydantic import BaseModel, ValidationError

from fineprint.agent.llm import ChatLLM


class Answer(BaseModel):
    text: str


def fake_client(content):
    """Looks like the OpenAI client, but always replies with content."""
    message = SimpleNamespace(content=content)
    response = SimpleNamespace(choices=[SimpleNamespace(message=message)])
    completions = SimpleNamespace(create=lambda **kwargs: response)
    return SimpleNamespace(chat=SimpleNamespace(completions=completions))


def test_reply_becomes_the_type_we_asked_for():
    llm = ChatLLM(fake_client('{"text": "hello"}'))
    assert llm.ask("skeptic", "Say hello", Answer) == Answer(text="hello")


def test_reply_that_is_not_valid_json_is_rejected():
    llm = ChatLLM(fake_client("Sure! Here is your answer."))
    with pytest.raises(ValidationError):
        llm.ask("skeptic", "Say hello", Answer)