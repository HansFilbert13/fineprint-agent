"""Sends a run to Langfuse, so we can see each step, its tokens and its score.

This is off unless the caller asks for it and .env has the Langfuse keys. It
sends whole prompts, so use it only with the synthetic test company.
"""
from __future__ import annotations

import logging
from typing import Any

from pydantic_core import to_jsonable_python

from fineprint import config

log = logging.getLogger(__name__)


def make_client() -> Any | None:
    """The Langfuse client, or None if there are no keys or it is not installed. A review never needs it."""
    if not (config.LANGFUSE_PUBLIC_KEY and config.LANGFUSE_SECRET_KEY):
        return None
    try:
        from langfuse import Langfuse
    except ImportError:
        log.warning("Langfuse has keys but is not installed, so this run is not sent to it. See 'observe' in pyproject.toml")
        return None

    return Langfuse(
        public_key=config.LANGFUSE_PUBLIC_KEY,
        secret_key=config.LANGFUSE_SECRET_KEY,
        base_url=config.LANGFUSE_BASE_URL,
    )


class Observer:
    """One run in Langfuse. Without a client, every method does nothing."""

    def __init__(self, run_id: str, group: str | None = None, client: Any | None = None):
        self.client = client
        self.labels = {"trace_name": "credit review", "session_id": group or run_id}
        self.root = None
        if client:
            self.root = self._start(client, "credit review", "agent", metadata={"run_id": run_id})

    def _start(self, parent: Any, name: str, kind: str, **details) -> Any:
        from langfuse import propagate_attributes

        with propagate_attributes(**self.labels):
            return parent.start_observation(name=name, as_type=kind, **details)

    def start(self, name: str, kind: str, given: Any, **details) -> Any | None:
        """Call this before a step. Give the result to end() after it."""
        if not self.root:
            return None
        return self._start(self.root, name, kind, input=to_jsonable_python(given), **details)

    def end(self, step: Any | None, result: Any = None, error: str | None = None, **details) -> None:
        if step:
            if error:
                details |= {"level": "ERROR", "status_message": error}
            step.update(output=to_jsonable_python(result), **details)
            step.end()

    def score(self, name: str, value: float) -> None:
        if self.client and self.root:
            self.client.create_score(name=name, value=float(value), trace_id=self.root.trace_id)

    def close(self, result: Any = None, error: str | None = None) -> None:
        """End the run and wait until everything is sent. Scores can still be added."""
        self.end(self.root, result, error)
        self.flush()

    def flush(self) -> None:
        if self.client:
            self.client.flush()
