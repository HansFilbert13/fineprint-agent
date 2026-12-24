"""Check that the real LLM works. Needs Ollama, or LLM_PROVIDER=scnet. Not part of pytest."""
import time

from pydantic import BaseModel

from fineprint import config
from fineprint.agent.llm import ChatLLM
from fineprint.agent.state import Verdict


class Check(BaseModel):
    verdict: Verdict
    reason: str


PROMPT = """Does the quote support the claim?
Claim: Revenue was HK$120 million in 2025.
Quote: Audited revenue was HK$95 million in 2025."""

print(f"Asking {config.LLM_MODEL} at {config.LLM_BASE_URL} ...")
start = time.time()
check = ChatLLM().ask("skeptic", PROMPT, Check)
print(f"Verdict: {check.verdict}")
print(f"Reason: {check.reason}")
print(f"Time: {time.time() - start:.0f} seconds")
print("PASS" if check.verdict in ("does_not_support", "conflicts") else "WRONG VERDICT")