"""The server between the screens and the agent. AREA 1.

It runs on one computer for one person. Uploaded files stay in data/uploads/ and runs
in data/runs/, but the list of runs is kept in memory, so a restart forgets it.

The tools read one folder at a time (config.UPLOAD_DIR), so only one review can work
at a time. A review that waits for the analyst does not block the others.
"""
from __future__ import annotations

import shutil
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from fineprint import config
from fineprint.agent.followup import Answered
from fineprint.agent.run import CreditReview, ready_tools
from fineprint.agent.state import Claim, Decision
from fineprint.api.activity import Part, Step, describe
from fineprint.contract import DocumentInfo, Finding
from fineprint.outputs.case import Case as FinishedCase
from fineprint.outputs.files import make_files, save_files
from fineprint.outputs.sample import PACKAGE, PreparedReplies
from fineprint.tools.documents import KINDS, ignored_files, list_documents

REQUEST = "Check this loan application before we lend."
MAX_FILES = 20
MAX_BYTES = 50 * 1024 * 1024  # for one file
PROVIDER_NAMES = {"scnet": "SCNet.AI"}


# What the screens get. frontend/src/lib/types.ts has the same shapes. ---------------


class Settings(BaseModel):
    model: str
    sends_to: str | None = Field(description="Who gets the text of the files. None: it stays here")
    practice: bool


class CaseInfo(BaseModel):
    """One borrower's files."""

    case_id: str
    is_example: bool
    documents: list[DocumentInfo]
    ignored: dict[str, str] = Field(description="Files that will not be read, and why")


class OutputFile(BaseModel):
    kind: Literal["memo", "slides", "report"]
    name: str
    file_name: str
    url: str


class RunInfo(BaseModel):
    run_id: str
    status: Literal["running", "waiting_for_review", "writing", "done", "failed"] = "running"
    activity: list[Step] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    passed: dict[str, str] = Field(default_factory=dict)
    not_checked: dict[str, str] = Field(default_factory=dict)
    measures: dict[str, str] = Field(default_factory=dict)
    files: list[OutputFile] = Field(default_factory=list)
    error: str | None = None


class StartRun(BaseModel):
    case_id: str
    is_made_up: bool = Field(default=False, description="The analyst says these are not a real borrower's files")


class Decisions(BaseModel):
    decisions: dict[str, Decision]


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)


# What the server remembers ----------------------------------------------------------


class _Case:
    def __init__(self, folder: Path, is_example: bool = False):
        self.id = uuid4().hex
        self.folder = folder
        self.is_example = is_example
        self.is_locked = False  # a review has started, so the files must not change


class _Run:
    def __init__(self, case: _Case):
        self.case = case
        self.info = RunInfo(run_id=uuid4().hex)
        self.review: CreditReview | None = None
        self.files: list[Path] = []
        self.parts: list[list[Part]] = []  # the details of each step in info.activity

    def listen(self, event: str, details: dict) -> None:
        if found := describe(event, details, self.info.activity):
            step, parts = found
            self.parts.append(parts)  # first, so a step on the screen always has its details
            self.info.activity.append(step)

    def work(self, step: Callable[[], None]) -> None:
        """Do one step of the review. A problem ends the run and is shown on the screen."""
        try:
            step()
        except Exception as error:
            self.info.error = str(error) or type(error).__name__
            self.info.status = "failed"


def create_app(practice: bool = False, make_review: Callable[[], CreditReview] | None = None) -> FastAPI:
    """practice: use prepared answers instead of a model. make_review is for tests."""
    app = FastAPI(title="Fine Print")
    # Only this computer may use it. Without this, a web page could reach it through its own name.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
    uploads = config.UPLOAD_DIR
    cases: dict[str, _Case] = {}
    runs: dict[str, _Run] = {}
    reading = threading.Lock()  # held while the tools use config.UPLOAD_DIR

    def take_turn() -> None:
        if not reading.acquire(blocking=False):
            raise HTTPException(409, "Another review is still working. Try again when it is done.")

    @contextmanager
    def files_of(case: _Case) -> Iterator[None]:
        """Point the tools at one borrower's files. Call take_turn() first."""
        before, config.UPLOAD_DIR = config.UPLOAD_DIR, case.folder
        try:
            yield
        finally:
            config.UPLOAD_DIR = before
            reading.release()

    def in_background(run: _Run, step: Callable[[], None]) -> None:
        def work() -> None:
            with files_of(run.case):
                run.work(step)

        threading.Thread(target=work, daemon=True).start()

    def find_case(case_id: str) -> _Case:
        if case_id not in cases:
            raise HTTPException(404, "These files are no longer open. Add them again.")
        return cases[case_id]

    def find_run(run_id: str) -> _Run:
        if run_id not in runs:
            raise HTTPException(404, "This review is no longer open, because the server was restarted.")
        return runs[run_id]

    def describe_case(case: _Case) -> CaseInfo:
        take_turn()
        with files_of(case):
            documents = list_documents().data
            ignored = ignored_files()
        return CaseInfo(case_id=case.id, is_example=case.is_example, documents=documents, ignored=ignored)

    def new_review(case: _Case) -> CreditReview:
        if make_review:
            return make_review()
        if practice:
            tools = {n: t for n, t in ready_tools().items() if n not in ("web_search", "fetch_url")}
            # In their own folder, so nobody mistakes them for real runs.
            review = CreditReview(PreparedReplies(), tools, config.RUN_DIR / "practice")
            review.trace.add("settings", sample=True, model="prepared answers, no model", folder=case.folder)
            return review
        # Langfuse gets whole prompts, so only the example company may be sent there.
        return CreditReview(observe=case.is_example)

    # The files ------------------------------------------------------------------

    @app.get("/api/settings")
    def settings() -> Settings:
        if practice:
            return Settings(model="Prepared answers", sends_to=None, practice=True)
        name = config.LLM_PROVIDER
        sends_to = None if name == "ollama" else PROVIDER_NAMES.get(name, name)
        return Settings(model=config.LLM_MODEL, sends_to=sends_to, practice=False)

    @app.post("/api/cases/example")
    def open_example() -> CaseInfo:
        case = _Case(PACKAGE, is_example=True)
        info = describe_case(case)
        cases[case.id] = case
        return info

    @app.post("/api/cases")
    def upload(files: list[UploadFile], case_id: str | None = None) -> CaseInfo:
        """Add files to a case, or to a new one."""
        if practice:
            raise HTTPException(409, "Practice mode has prepared answers for the example company only.")
        case = find_case(case_id) if case_id else _Case(uploads / uuid4().hex)
        if case.is_example or case.is_locked:
            raise HTTPException(409, "These files cannot be changed any more. Start over to use other files.")
        names = [_safe_name(file.filename) for file in files]
        kept = {p.name for p in case.folder.iterdir()} if case.folder.is_dir() else set()
        if len(kept | set(names)) > MAX_FILES:
            raise HTTPException(400, f"Add at most {MAX_FILES} files.")
        for file, name in zip(files, names):
            if file.size and file.size > MAX_BYTES:
                raise HTTPException(413, f"{name} is too large. The limit is {MAX_BYTES // 1024 // 1024} MB.")

        take_turn()  # so nothing is saved while another review works
        reading.release()
        case.folder.mkdir(parents=True, exist_ok=True)
        for file, name in zip(files, names):
            with (case.folder / name).open("wb") as target:
                shutil.copyfileobj(file.file, target)
        cases[case.id] = case
        return describe_case(case)

    @app.get("/api/cases/{case_id}/documents/{name}")
    def open_document(case_id: str, name: str) -> FileResponse:
        folder = find_case(case_id).folder
        # Compare with the real names, so "../" can never leave the folder.
        path = next((p for p in folder.iterdir() if p.name == name and p.suffix.lower() in KINDS), None)
        if path is None:
            raise HTTPException(404, "There is no such file.")
        return FileResponse(
            path, filename=name, content_disposition_type="inline", headers={"X-Content-Type-Options": "nosniff"}
        )

    # The review -----------------------------------------------------------------

    @app.post("/api/runs")
    def start_run(start: StartRun) -> RunInfo:
        case = find_case(start.case_id)
        if settings().sends_to and not case.is_example and not start.is_made_up:
            raise HTTPException(400, "Only files of a made-up company may be sent to an online model.")
        take_turn()
        case.is_locked = True
        run = _Run(case)
        runs[run.info.run_id] = run

        def first_part() -> None:
            run.review = new_review(case)
            run.review.trace.listener = run.listen
            run.info.claims = run.review.start(REQUEST)
            if run.info.claims:
                run.info.status = "waiting_for_review"
            else:
                finish(run)

        in_background(run, first_part)
        return run.info

    def finish(run: _Run) -> None:
        review = run.review
        assert review is not None
        if practice:  # save_files would say that a real model was used
            made = make_files(FinishedCase.from_log(review.trace.path), review.trace.path.parent)
        else:
            made = save_files(review)
        run.files = [Path(path) for path in made]
        run.info.files = [_describe_file(run.info.run_id, n, path) for n, path in enumerate(run.files)]
        run.info.findings, run.info.passed = review.findings, review.passed
        run.info.not_checked, run.info.measures = review.not_checked, review.measures
        run.info.status = "done"

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str) -> RunInfo:
        return find_run(run_id).info

    @app.get("/api/runs/{run_id}/steps/{number}")
    def get_step(run_id: str, number: int) -> list[Part]:
        """What was sent and what came back in one step of the log. The first step is number 1."""
        parts = find_run(run_id).parts
        if not 1 <= number <= len(parts):
            raise HTTPException(404, "There is no such step.")
        return parts[number - 1]

    @app.post("/api/runs/{run_id}/decisions")
    def decide(run_id: str, answer: Decisions) -> RunInfo:
        run = find_run(run_id)
        if any(claim.claim_id not in answer.decisions for claim in run.info.claims):
            raise HTTPException(400, "Decide on every claim first.")
        take_turn()
        if run.info.status != "waiting_for_review":
            reading.release()
            raise HTTPException(409, "This review is not waiting for you.")
        run.info.status = "writing"

        def last_part() -> None:
            assert run.review is not None
            run.review.decide(answer.decisions)
            finish(run)

        in_background(run, last_part)
        return run.info

    @app.post("/api/runs/{run_id}/questions")
    def ask(run_id: str, asked: Question) -> Answered:
        run = find_run(run_id)
        if run.info.status != "done" or run.review is None:
            raise HTTPException(409, "You can ask questions when the review is done.")
        if practice:
            raise HTTPException(409, "Practice mode has no model, so it cannot answer questions.")
        try:
            return run.review.ask(asked.question)
        except Exception as error:
            raise HTTPException(502, f"The model did not answer: {error}") from error

    @app.get("/api/runs/{run_id}/files/{number}")
    def download(run_id: str, number: int) -> FileResponse:
        files = find_run(run_id).files
        if not 0 <= number < len(files) or not files[number].is_file():
            raise HTTPException(404, "There is no such file.")
        return FileResponse(files[number], filename=files[number].name)

    return app


def _safe_name(given: str | None) -> str:
    """Only the last part of a file name, so an upload cannot be written somewhere else."""
    name = (given or "").replace("\\", "/").split("/")[-1].strip().lstrip(".")
    if not name or "\0" in name or len(name.encode()) > 200:
        raise HTTPException(400, "A file has a name that cannot be used. Rename it and try again.")
    if Path(name).suffix.lower() not in KINDS:
        raise HTTPException(400, f"{name} cannot be read. Send a PDF, Word (.docx), Excel (.xlsx), .csv or .txt file.")
    return name


def _describe_file(run_id: str, number: int, path: Path) -> OutputFile:
    kind: Literal["memo", "slides", "report"] = "report"
    name = "Plain report"
    if path.stem.endswith("-memo"):
        kind, name = "memo", "Credit memo"
    elif path.stem.endswith("-slides"):
        kind, name = "slides", "Slides"
    if path.suffix == ".pdf":
        name += " (PDF)"
    return OutputFile(kind=kind, name=name, file_name=path.name, url=f"/api/runs/{run_id}/files/{number}")
