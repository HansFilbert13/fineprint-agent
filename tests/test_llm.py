from types import SimpleNamespace

import pytest
from pydantic import BaseModel, ValidationError

from fineprint.agent.llm import ChatLLM


class Answer(BaseModel):
    text: str


def fake_client(*contents):
    """Looks like the OpenAI client. Gives each reply in order, then repeats the last."""
    left = list(contents)

    def create(**kwargs):
        content = left.pop(0) if len(left) > 1 else left[0]
        message = SimpleNamespace(content=content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    completions = SimpleNamespace(create=create)
    return SimpleNamespace(chat=SimpleNamespace(completions=completions))


def test_reply_becomes_the_type_we_asked_for():
    llm = ChatLLM(fake_client('{"text": "hello"}'))
    assert llm.ask("skeptic", "Say hello", Answer) == Answer(text="hello")


def test_reply_that_is_not_valid_json_is_rejected():
    llm = ChatLLM(fake_client("Sure! Here is your answer."))
    with pytest.raises(ValidationError):
        llm.ask("skeptic", "Say hello", Answer)


def test_a_bad_reply_is_asked_again():
    llm = ChatLLM(fake_client("Sure!", '{"wrong": 1}', '{"text": "hello"}'))
    assert llm.ask("skeptic", "Say hello", Answer) == Answer(text="hello")
