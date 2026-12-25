import os
import subprocess
import sys

import pytest

from fineprint import config
from fineprint.agent.llm import ChatLLM

SHOW = "from fineprint import config as c; print(c.LLM_BASE_URL, c.LLM_MODEL, c.LLM_API_KEY, c.LLM_RETRIES)"


def load(**settings):
    """Load the settings in a fresh Python. Empty values hide what is in .env."""
    names = ("LLM_PROVIDER", "LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY", "SC_NET_APIKEY")
    env = {**os.environ, "PYTHONPATH": str(config.ROOT / "src"), **dict.fromkeys(names, ""), **settings}
    return subprocess.run([sys.executable, "-c", SHOW], env=env, capture_output=True, text=True)


def test_ollama_is_the_default():
    assert load().stdout.split() == ["http://localhost:11434/v1", "qwen3.5:9b", "ollama", "0"]


def test_scnet_needs_only_the_provider_and_the_key():
    result = load(LLM_PROVIDER="scnet", SC_NET_APIKEY="test-key").stdout.split()
    assert result == ["https://api.scnet.ai/api/llm/v1", "DeepSeek-V4.1-Flash-1017", "test-key", "2"]


def test_the_model_can_be_changed():
    result = load(LLM_PROVIDER="scnet", SC_NET_APIKEY="test-key", LLM_MODEL="Kimi-K3")
    assert "Kimi-K3" in result.stdout


def test_an_unknown_provider_fails_clearly():
    assert "LLM_PROVIDER must be one of" in load(LLM_PROVIDER="scnte").stderr


def test_a_missing_key_fails_before_any_call(monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    with pytest.raises(ValueError, match="No API key"):
        ChatLLM()
