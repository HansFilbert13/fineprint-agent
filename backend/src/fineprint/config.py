"""Settings read from environment variables. Copy .env.example to .env locally.

Never commit a real key. .env is ignored by git.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")  # settings typed in the terminal win over .env

UPLOAD_DIR = Path(os.getenv("FINEPRINT_UPLOAD_DIR", ROOT / "data" / "uploads"))
SNAPSHOT_DIR = Path(os.getenv("FINEPRINT_SNAPSHOT_DIR", ROOT / "data" / "snapshots"))
RUN_DIR = Path(os.getenv("FINEPRINT_RUN_DIR", ROOT / "data" / "runs"))
# Every research of the website, see api/store.py. It holds text from the uploaded files.
DB_PATH = Path(os.getenv("FINEPRINT_DB", ROOT / "data" / "fineprint.db"))
RULES_DIR = Path(os.getenv("FINEPRINT_RULES_DIR", ROOT / "data" / "rules"))
ALLOWLIST_PATH = Path(os.getenv("FINEPRINT_ALLOWLIST", ROOT / "data" / "allowlist.yaml"))

FIRECRAWL_API_KEY = os.getenv("FIRECRAWL_API_KEY", "")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
# The borrower's own websites for this case, split by commas. See tools/web.py.
COMPANY_SITES = os.getenv("FINEPRINT_COMPANY_SITES", "")

# Optional. Shows each test run in a dashboard, see agent/observe.py.
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_BASE_URL = os.getenv("LANGFUSE_BASE_URL", "") or "https://cloud.langfuse.com"

# "ollama" runs on this computer. "scnet" sends the prompts to SCNet.AI.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "") or "ollama"
_PROVIDERS = {
    "ollama": {"url": "http://localhost:11434/v1", "model": "qwen3.5:9b", "key": "ollama"},
    "scnet": {
        "url": "https://api.scnet.ai/api/llm/v1",
        "model": "DeepSeek-V4.1-Flash-1017",
        "key": os.getenv("SC_NET_APIKEY", ""),
    },
}
if LLM_PROVIDER not in _PROVIDERS:
    raise ValueError(f"LLM_PROVIDER must be one of {list(_PROVIDERS)}, not '{LLM_PROVIDER}'")
_provider = _PROVIDERS[LLM_PROVIDER]

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "") or _provider["url"]
LLM_MODEL = os.getenv("LLM_MODEL", "") or _provider["model"]
LLM_API_KEY = os.getenv("LLM_API_KEY", "") or _provider["key"]
# "none" turns off long hidden thinking. Leave empty if a provider rejects it.
LLM_REASONING = os.getenv("LLM_REASONING", "none")
# An online service can be busy for a moment. Ollama is not asked again, because
# a slow answer there would only be slow again.
LLM_RETRIES = 0 if LLM_PROVIDER == "ollama" else 2
LLM_TIMEOUT = 300 if LLM_PROVIDER == "ollama" else 120  # seconds for one try
# Replace names and personal details by codes before a prompt goes online, see agent/privacy.py.
HIDE_NAMES = LLM_PROVIDER != "ollama" and os.getenv("FINEPRINT_HIDE_NAMES", "").lower() not in ("0", "no", "off", "false")
# How many claims are checked at the same time. A laptop can only do one.
LLM_PARALLEL = max(1, int(os.getenv("LLM_PARALLEL", "") or (1 if LLM_PROVIDER == "ollama" else 4)))

