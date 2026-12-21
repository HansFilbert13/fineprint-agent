"""Settings read from environment variables. Copy .env.example to .env locally.

Never commit a real key. .env is ignored by git.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

UPLOAD_DIR = Path(os.getenv("FINEPRINT_UPLOAD_DIR", ROOT / "data" / "uploads"))
SNAPSHOT_DIR = Path(os.getenv("FINEPRINT_SNAPSHOT_DIR", ROOT / "data" / "snapshots"))
RULES_DIR = Path(os.getenv("FINEPRINT_RULES_DIR", ROOT / "data" / "rules"))
ALLOWLIST_PATH = Path(os.getenv("FINEPRINT_ALLOWLIST", ROOT / "data" / "allowlist.yaml"))

FIRECRAWL_API_KEY = os.getenv("FIRECRAWL_API_KEY", "")
# The LLM provider is still undecided. Keep any provider code behind one module
# so we can swap it without touching the tools.
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
