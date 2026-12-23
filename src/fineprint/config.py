"""Settings read from environment variables. Copy .env.example to .env locally.

Never commit a real key. .env is ignored by git.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

UPLOAD_DIR = Path(os.getenv("FINEPRINT_UPLOAD_DIR", ROOT / "data" / "uploads"))
SNAPSHOT_DIR = Path(os.getenv("FINEPRINT_SNAPSHOT_DIR", ROOT / "data" / "snapshots"))
RUN_DIR = Path(os.getenv("FINEPRINT_RUN_DIR", ROOT / "data" / "runs"))
RULES_DIR = Path(os.getenv("FINEPRINT_RULES_DIR", ROOT / "data" / "rules"))
ALLOWLIST_PATH = Path(os.getenv("FINEPRINT_ALLOWLIST", ROOT / "data" / "allowlist.yaml"))

FIRECRAWL_API_KEY = os.getenv("FIRECRAWL_API_KEY", "")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")

# The defaults use Ollama on this computer. Change these to switch provider.
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3.5:9b")
# "none" turns off long hidden thinking. Leave empty if a provider rejects it.
LLM_REASONING = os.getenv("LLM_REASONING", "none")
LLM_API_KEY = os.getenv("LLM_API_KEY", "") or "ollama"  # Ollama ignores the key
