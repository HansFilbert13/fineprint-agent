"""Keeps every research in one SQLite file, so a restart forgets nothing. AREA 1.

The file is data/fineprint.db, on this computer only. It is not encrypted, and it holds
text from the uploaded files, so it must never be committed.

researches   one row each: name, agent, status, and the rest as JSON in "details"
steps        one row for each line of the log
messages     one row for each message in the chat
checkpoints, writes   made by LangGraph: the state of the agent, so a paused run can go on
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver
from pydantic import BaseModel, Field, TypeAdapter

from fineprint.agent.actions import Card
from fineprint.agent.graph import SERDE
from fineprint.agent.state import Claim, Decision, Ratio
from fineprint.api.activity import Part, Step
from fineprint.contract import Citation, DocumentInfo, Finding
from fineprint.outputs.designs import DEFAULT_DESIGN
from fineprint.tools.reports import FoundReport, Missing

Agent = Literal["credit"]  # add the next agent here, and to frontend/src/lib/agents.ts
OutputKind = Literal["memo", "slides"]
Status = Literal["not_started", "running", "waiting_for_accounts", "waiting_for_review", "writing", "done", "failed", "stopped"]
WORKING = ("running", "writing")

STOPPED = "The server was stopped while the agent was working. Start the review again."
_PARTS = TypeAdapter(list[Part])


class OutputFile(BaseModel):
    kind: Literal["memo", "slides", "report"]
    name: str
    is_edited: bool = Field(default=False, description="The user changed it by hand")
    file_name: str
    url: str


class Message(BaseModel):
    """One message in the chat about a research."""

    number: int = Field(default=0, description="The first one is 1. Set when it is saved")
    role: Literal["user", "agent"]
    text: str
    citations: list[Citation] = Field(default_factory=list)
    based_on: list[str] = Field(default_factory=list, description="The parts of the review it rests on")
    card: Card | None = Field(default=None, description="A change that the user must approve")
    is_problem: bool = Field(default=False, description="It could not be answered, and text says why")
    at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Summary(BaseModel):
    """One card on the home page."""

    id: str
    name: str
    agent: Agent = "credit"
    status: Status = "not_started"
    created_at: datetime
    updated_at: datetime
    file_count: int = 0
    finding_count: int = 0


class Research(BaseModel):
    """Everything the page of one research shows, except the log."""

    id: str
    name: str
    agent: Agent = "credit"
    status: Status = "not_started"
    created_at: datetime
    updated_at: datetime
    outputs: list[OutputKind] = Field(description="The files the user wants")
    design: str = Field(default=DEFAULT_DESIGN, description="How the memo and the slides look")
    is_example: bool = False
    documents: list[DocumentInfo] = Field(default_factory=list)
    titles: dict[str, str] = Field(default_factory=dict, description="A clean name for a file, only to show. Quotes use the real one")
    ignored: dict[str, str] = Field(default_factory=dict, description="Files that will not be read, and why")
    claims: list[Claim] = Field(default_factory=list)
    decisions: dict[str, Decision] = Field(default_factory=dict, description="Saved after each answer")
    findings: list[Finding] = Field(default_factory=list)
    passed: dict[str, str] = Field(default_factory=dict)
    not_checked: dict[str, str] = Field(default_factory=dict)
    measures: dict[str, str] = Field(default_factory=dict)
    ratios: list[Ratio] = Field(default_factory=list, description="Empty for a review from before there was a panel")
    files: list[OutputFile] = Field(default_factory=list)
    error: str | None = None
    borrower: str = Field(default="", description="The company's name as code found it, to search for its report")
    missing: list[Missing] = Field(default_factory=list, description="What code did not find in the files, while waiting for them")
    without_report: bool = Field(default=False, description="The user chose to go on without an audited annual report")
    reports: list[FoundReport] | None = Field(default=None, description="What the last web search found. None: not searched")
    web_files: dict[str, str] = Field(default_factory=dict, description="Files that came from the web, and their address")
    new_files: list[str] = Field(default_factory=list, description="Added after the review, so it does not know them yet")
    chat_allowed: bool = Field(default=False, description="The user let the online model see the chat and the names in it")
    rerun_error: str | None = Field(default=None, description="Why checking again failed. The older result is kept")


class Record(Research):
    """A research with what only the server needs."""

    folder: Path | None = Field(default=None, description="Where its uploaded files are")
    run_ids: list[str] = Field(default_factory=list, description="Newest last. More than one if it was started again")
    log: Path | None = None
    names_allowed: bool = Field(default=False, description="The user allowed the names just now, and was then asked for the report")
    earlier: dict[str, Any] | None = Field(default=None, description="The older result, until checking again has worked")
    paths: list[Path] = Field(default_factory=list, description="The memo and slides, in the order of files")
    made: list[Path] = Field(default_factory=list, description="The same as code made them, before the user changed any")
    edits: dict[str, int] = Field(default_factory=dict, description="How often each made file was edited, by its name")


_COLUMNS = ("id", "name", "agent", "status", "created_at", "updated_at")


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(mode=0o600)  # other users of this computer cannot read it
        self.path = path
        self._lock = threading.RLock()
        self._db = self._connect()
        self.saver = SqliteSaver(self._connect(), serde=SERDE)
        self.saver.setup()
        with self._lock, self._db:
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS researches (id TEXT PRIMARY KEY, name TEXT NOT NULL, agent TEXT NOT NULL,"
                " status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, details TEXT NOT NULL)"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS steps (research_id TEXT NOT NULL, number INTEGER NOT NULL,"
                " step TEXT NOT NULL, parts TEXT NOT NULL, PRIMARY KEY (research_id, number))"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS messages (research_id TEXT NOT NULL, number INTEGER NOT NULL,"
                " message TEXT NOT NULL, PRIMARY KEY (research_id, number))"
            )
        self._after_a_stop()

    def _connect(self) -> sqlite3.Connection:
        # Each connection is used by many threads, one at a time.
        db = sqlite3.connect(self.path, check_same_thread=False, timeout=30)
        db.execute("PRAGMA secure_delete = ON")  # deleted text is overwritten, not only hidden
        return db

    def _after_a_stop(self) -> None:
        """Nothing can be working when the server has just started."""
        for summary in self.summaries():
            if summary.status == "running":
                if not self.restore(summary.id, STOPPED):
                    self.change(summary.id, status="stopped", error=STOPPED)
            elif summary.status == "writing":  # the answers are saved, so only the writing is done again
                self.change(summary.id, status="waiting_for_review")
            for message in self.messages(summary.id):
                if message.card and message.card.status == "working":
                    self.move_card(summary.id, message.number, "working", status="failed", problem="The server was stopped.")

    # Researches -------------------------------------------------------------------

    def create(self, name: str, agent: Agent, outputs: list[OutputKind], design: str = DEFAULT_DESIGN) -> Record:
        now = datetime.now(timezone.utc)
        record = Record(
            id=uuid4().hex, name=name, agent=agent, outputs=outputs, design=design, created_at=now, updated_at=now
        )
        self.add(record)
        return record

    def add(self, record: Record) -> None:
        with self._lock, self._db:
            self._db.execute("INSERT INTO researches VALUES (?, ?, ?, ?, ?, ?, ?)", self._row(record))

    def summaries(self) -> list[Summary]:
        """Newest change first."""
        with self._lock:
            rows = self._db.execute(
                f"SELECT {', '.join(_COLUMNS)}, json_array_length(details, '$.documents'),"
                " json_array_length(details, '$.findings') FROM researches ORDER BY updated_at DESC"
            ).fetchall()
        names = (*_COLUMNS, "file_count", "finding_count")
        return [Summary.model_validate(dict(zip(names, row))) for row in rows]

    def get(self, research_id: str) -> Record | None:
        with self._lock:
            row = self._db.execute(
                f"SELECT {', '.join(_COLUMNS)}, details FROM researches WHERE id = ?", (research_id,)
            ).fetchone()
        return Record.model_validate(json.loads(row[-1]) | dict(zip(_COLUMNS, row))) if row else None

    def change(self, research_id: str, **changes: Any) -> Record:
        """Save new values for some fields. KeyError if it was deleted."""
        with self._lock:
            record = self.get(research_id)
            if record is None:
                raise KeyError(research_id)
            record = record.model_copy(update={"updated_at": datetime.now(timezone.utc)} | changes)
            with self._db:
                self._db.execute(
                    "UPDATE researches SET id=?, name=?, agent=?, status=?, created_at=?, updated_at=?, details=?"
                    " WHERE id=?", (*self._row(record), research_id),
                )
        return record

    def restore(self, research_id: str, problem: str) -> bool:
        """Bring back the older result after checking again did not work. False if there was none."""
        record = self.get(research_id)
        if record is None or record.earlier is None:
            return False
        older = Record.model_validate(record.model_dump(mode="json") | record.earlier)
        # The last run in the list is the one that a question or an answer goes to.
        run_ids = [r for r in record.run_ids if r not in older.run_ids] + older.run_ids
        changes = {name: getattr(older, name) for name in record.earlier}
        self.change(research_id, **changes | {"run_ids": run_ids, "earlier": None, "rerun_error": problem})
        return True

    def delete(self, research_id: str) -> None:
        """Forget the research, its log and the saved state of the agent. The caller deletes the files."""
        record = self.get(research_id)
        if record is None:
            return
        for run_id in record.run_ids:
            self.saver.delete_thread(run_id)
        with self._lock:
            with self._db:
                self._db.execute("DELETE FROM steps WHERE research_id = ?", (research_id,))
                self._db.execute("DELETE FROM messages WHERE research_id = ?", (research_id,))
                self._db.execute("DELETE FROM researches WHERE id = ?", (research_id,))
            # New rows go to a second file first, so clear that one too.
            self._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    @staticmethod
    def _row(record: Record) -> tuple:
        details = record.model_dump_json(exclude=set(_COLUMNS))
        dates = record.created_at.isoformat(), record.updated_at.isoformat()
        return record.id, record.name, record.agent, record.status, *dates, details

    # The chat ---------------------------------------------------------------------

    def add_message(self, research_id: str, message: Message) -> Message:
        with self._lock, self._db:
            (last,) = self._db.execute(
                "SELECT COALESCE(MAX(number), 0) FROM messages WHERE research_id = ?", (research_id,)
            ).fetchone()
            message = message.model_copy(update={"number": last + 1})
            self._db.execute(
                "INSERT INTO messages VALUES (?, ?, ?)", (research_id, message.number, message.model_dump_json())
            )
        return message

    def messages(self, research_id: str) -> list[Message]:
        """Oldest first."""
        with self._lock:
            rows = self._db.execute(
                "SELECT message FROM messages WHERE research_id = ? ORDER BY number", (research_id,)
            ).fetchall()
        return [Message.model_validate_json(row[0]) for row in rows]

    def move_card(self, research_id: str, number: int, start: str, **changes: Any) -> Card | None:
        """Change the card of a message if it is still in the state start. None if not, so two clicks never do it twice."""
        with self._lock, self._db:
            row = self._db.execute(
                "SELECT message FROM messages WHERE research_id = ? AND number = ?", (research_id, number)
            ).fetchone()
            message = Message.model_validate_json(row[0]) if row else None
            if message is None or message.card is None or message.card.status != start:
                return None
            card = message.card.model_copy(update=changes)
            self._db.execute(
                "UPDATE messages SET message = ? WHERE research_id = ? AND number = ?",
                (message.model_copy(update={"card": card}).model_dump_json(), research_id, number),
            )
        return card

    # The log ----------------------------------------------------------------------

    def add_step(self, research_id: str, step: Step, parts: list[Part]) -> None:
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO steps SELECT ?, COALESCE(MAX(number), 0) + 1, ?, ? FROM steps WHERE research_id = ?",
                (research_id, step.model_dump_json(), _PARTS.dump_json(parts).decode(), research_id),
            )

    def steps(self, research_id: str) -> list[Step]:
        with self._lock:
            rows = self._db.execute(
                "SELECT step FROM steps WHERE research_id = ? ORDER BY number", (research_id,)
            ).fetchall()
        return [Step.model_validate_json(row[0]) for row in rows]

    def parts(self, research_id: str, number: int) -> list[Part] | None:
        with self._lock:
            row = self._db.execute(
                "SELECT parts FROM steps WHERE research_id = ? AND number = ?", (research_id, number)
            ).fetchone()
        return _PARTS.validate_json(row[0]) if row else None

    def clear_steps(self, research_id: str) -> None:
        with self._lock, self._db:
            self._db.execute("DELETE FROM steps WHERE research_id = ?", (research_id,))
