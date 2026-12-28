"""The server between the screens and the agent. AREA 1.

It runs on one computer for one person. Every research is saved in a database, see
store.py. Uploaded files stay in data/uploads/, and logs, memos and slides in data/runs/.

The tools read one folder at a time (config.UPLOAD_DIR), so only one review can work
at a time. A review that waits for the analyst does not block the others.
"""
from __future__ import annotations

import shutil
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import uuid4

from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from fineprint import config
from fineprint.agent.actions import Card
from fineprint.agent.assistant import Situation, assist
from fineprint.agent.llm import LLM, ChatLLM
from fineprint.agent.notes import Note, review_notes
from fineprint.agent.run import CreditReview, ready_tools
from fineprint.agent.state import Decision
from fineprint.api.activity import Part, Step, describe
from fineprint.api.store import WORKING, Agent, Message, OutputFile, OutputKind, Record, Research, Store, Summary
from fineprint.outputs.case import Case
from fineprint.outputs.designs import DEFAULT_DESIGN, DESIGNS
from fineprint.outputs.edited import CannotSave, can_edit, edited_path, save_edited
from fineprint.outputs.files import make_files, save_files
from fineprint.outputs.memo import to_pdf
from fineprint.outputs.sample import PACKAGE, PreparedReplies
from fineprint.tools.documents import KINDS, every_text, ignored_files, list_documents
from fineprint.tools.reports import CannotAdd, Missing, download_report, find_reports, likely_borrower, missing_files
from fineprint.tools.titles import find_titles

REQUEST = "Check this loan application before we lend."
UNTITLED = "Untitled research"
CAN_START = ("not_started", "waiting_for_accounts", "failed", "stopped")
REVIEWED = ("waiting_for_review", "done")  # there is a result, so new files need a new check
# What checking again replaces. It comes back if the new check fails.
RESULT = (
    "made",
    "status", "claims", "decisions", "findings", "passed", "not_checked", "measures", "ratios", "files", "paths",
    "log", "run_ids", "error", "new_files",
)
MAX_FILES = 20
MAX_BYTES = 50 * 1024 * 1024  # for one file
PROVIDER_NAMES = {"scnet": "SCNet.AI"}


# What the screens send and get. frontend/src/lib/types.ts has the same shapes. ------


class Settings(BaseModel):
    model: str
    sends_to: str | None = Field(description="Who gets the text of the files. None: it stays here")
    practice: bool
    uses_web: bool = Field(description="A web search sends the name of the borrower to the search service")


class OpenResearch(Research):
    activity: list[Step] = Field(description="What the agent has done so far, newest last")


class Name(BaseModel):
    name: str = Field(default="", max_length=100, validate_default=True)

    @field_validator("name")
    @classmethod
    def never_empty(cls, name: str) -> str:
        return " ".join(name.split()) or UNTITLED


class DesignChoice(BaseModel):
    design: str = DEFAULT_DESIGN

    @field_validator("design")
    @classmethod
    def must_exist(cls, design: str) -> str:
        if design not in DESIGNS:
            raise ValueError(f"choose from {', '.join(DESIGNS)}")
        return design


class NewResearch(Name, DesignChoice):
    agent: Agent = "credit"
    outputs: list[OutputKind] = Field(default=["memo", "slides"], min_length=1)


class Start(BaseModel):
    may_send_names: bool = Field(default=False, description="Needed if the model is online: the user may send the names in the files")
    without_report: bool = Field(default=False, description="Go on, although there is no audited annual report")


class Company(BaseModel):
    company: str = Field(min_length=2, max_length=100)


class Chosen(BaseModel):
    url: str


class Decisions(BaseModel):
    decisions: dict[str, Decision]


class NewMessage(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    may_send_names: bool = Field(default=False, description="Needed once if the model is online: it sees the chat and the names in it")

    @field_validator("text")
    @classmethod
    def not_blank(cls, text: str) -> str:
        if not text.strip():
            raise ValueError("write something first")
        return text.strip()


class Approval(BaseModel):
    may_send_names: bool = Field(default=False, description="Only for a card with asks_names")


class Chat(BaseModel):
    messages: list[Message]
    research: OpenResearch = Field(description="As it is now, because an approved card can change it")


class NewFile(BaseModel):
    kind: OutputKind


def create_app(
    practice: bool = False, make_review: Callable[..., CreditReview] | None = None, make_llm: Callable[[], LLM] = ChatLLM,
) -> FastAPI:
    """practice: use prepared answers instead of a model. make_review and make_llm (for the chat) are for tests."""
    app = FastAPI(title="Fine Print")
    # Only this computer may use it. Without this, a web page could reach it through its own name.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
    uploads = config.UPLOAD_DIR
    # Practice results are in their own file and folder, so nobody mistakes them for real ones.
    store = Store(config.DB_PATH.with_stem(f"{config.DB_PATH.stem}-practice") if practice else config.DB_PATH)
    run_dir = config.RUN_DIR / "practice" if practice else config.RUN_DIR
    texts: dict[str, list[str]] = {}  # the pages of a research, because reading a PDF is slow
    results: dict[str, Case] = {}  # read from the log once, because a long file takes minutes
    reviews: dict[str, CreditReview] = {}  # opened since the server started, by research
    reading = threading.Lock()  # held while the tools use config.UPLOAD_DIR

    def take_turn() -> None:
        if reading.acquire(blocking=False):
            return
        # Counting pages takes seconds, so wait for that. A review takes minutes.
        is_review = any(card.status in WORKING for card in store.summaries())
        if is_review or not reading.acquire(timeout=60):
            raise HTTPException(409, "Another review is still working. Try again when it is done.")

    @contextmanager
    def files_of(folder: Path) -> Iterator[None]:
        """Point the tools at one borrower's files. Call take_turn() first."""
        before, config.UPLOAD_DIR = config.UPLOAD_DIR, folder
        try:
            yield
        finally:
            config.UPLOAD_DIR = before
            reading.release()

    def in_background(record: Record, step: Callable[[], None]) -> None:
        """Do one step of the review. A problem ends it and is shown on the screen."""
        assert record.folder is not None

        def work(folder: Path) -> None:
            with files_of(folder):
                try:
                    step()
                except Exception as error:
                    if find(record.id).status == "running" and store.restore(record.id, str(error) or type(error).__name__):
                        reviews.pop(record.id, None)
                        return
                    # The answers are saved, so after a problem with writing only that part is done again.
                    status = "waiting_for_review" if find(record.id).status == "writing" else "failed"
                    store.change(record.id, status=status, error=str(error) or type(error).__name__)

        threading.Thread(target=work, args=(record.folder,), daemon=True).start()

    def find(research_id: str) -> Record:
        if record := store.get(research_id):
            return record
        raise HTTPException(404, "This research does not exist any more.")

    def show(record: Record) -> OpenResearch:
        """Without the parts that only the server needs, such as paths on this computer."""
        shown = record.model_dump(include=set(Research.model_fields))
        return OpenResearch(**shown, activity=store.steps(record.id))

    def save_documents(record: Record, folder: Path, is_example: bool = False, web: dict[str, str] | None = None) -> Record:
        texts.pop(record.id, None)
        take_turn()
        with files_of(folder):
            documents, ignored, titles = list_documents().data, ignored_files(), find_titles()
        record = find(record.id)
        names = {path.name for path in folder.iterdir()}
        changes: dict[str, Any] = {"web_files": {n: url for n, url in (record.web_files | (web or {})).items() if n in names}}
        if record.status in REVIEWED:
            known = {d.doc_id for d in record.documents} - set(record.new_files)
            changes["new_files"] = [d.doc_id for d in documents if d.doc_id not in known]
        elif record.status == "waiting_for_accounts":
            changes["status"] = "not_started"  # the user looks at the new file and starts it again
        return store.change(
            record.id, folder=folder, documents=documents, titles=titles, ignored=ignored, is_example=is_example, **changes
        )

    def find_document(record: Record, name: str) -> Path:
        # Compare with the real names, so "../" can never leave the folder.
        inside = record.folder.iterdir() if record.folder and record.folder.is_dir() else ()
        path = next((p for p in inside if p.name == name and p.suffix.lower() in KINDS), None)
        if path is None:
            raise HTTPException(404, "There is no such file.")
        return path

    def can_start(record: Record) -> bool:
        """The first time, after a problem, or again because there are new files."""
        return record.status in CAN_START or (record.status in REVIEWED and bool(record.new_files))

    def refuse_if_working(record: Record) -> None:
        if record.status in WORKING:
            raise HTTPException(409, "The agent is still reading the files. Add or remove files when it is done.")

    def refuse_if_used(record: Record, name: str) -> None:
        """The findings quote the files of a review, so those must stay as they are."""
        refuse_if_working(record)
        if record.status not in CAN_START and name not in record.new_files:
            raise HTTPException(409, f"{name} is used in this review, so it cannot be removed or replaced.")

    def add_files(record: Record, new: dict[str, Any], web: dict[str, str] | None = None) -> OpenResearch:
        """Save files, by name. new: something to read each one from."""
        if practice:
            raise HTTPException(409, "Practice mode has prepared answers for the example company only.")
        refuse_if_working(record)
        if record.is_example:
            raise HTTPException(409, "The example company has its own files. Create a new research to use yours.")
        folder = record.folder or uploads / uuid4().hex
        kept = {p.name for p in folder.iterdir()} if folder.is_dir() else set()
        if len(kept | set(new)) > MAX_FILES:
            raise HTTPException(400, f"Add at most {MAX_FILES} files.")
        take_turn()  # so nothing is saved while another review works
        try:
            record = find(record.id)
            for name in kept & set(new):
                refuse_if_used(record, name)
            refuse_if_working(record)
            store.change(record.id, folder=folder)  # first, so deleting the research always finds the files
            folder.mkdir(parents=True, exist_ok=True)
            for name, file in new.items():
                with (folder / name).open("wb") as target:
                    shutil.copyfileobj(file, target)
        finally:
            reading.release()
        return show(save_documents(record, folder, web=web))

    # The home page --------------------------------------------------------------

    @app.get("/api/settings")
    def settings() -> Settings:
        if practice:
            return Settings(model="Prepared answers", sends_to=None, practice=True, uses_web=False)
        name = config.LLM_PROVIDER
        sends_to = None if name == "ollama" else PROVIDER_NAMES.get(name, name)
        return Settings(model=config.LLM_MODEL, sends_to=sends_to, practice=False, uses_web="web_search" in ready_tools())

    @app.get("/api/researches")
    def list_researches() -> list[Summary]:
        return store.summaries()

    @app.post("/api/researches")
    def create_research(new: NewResearch) -> OpenResearch:
        return show(store.create(new.name, new.agent, list(dict.fromkeys(new.outputs)), new.design))

    @app.get("/api/researches/{research_id}")
    def open_research(research_id: str) -> OpenResearch:
        return show(find(research_id))

    @app.patch("/api/researches/{research_id}")
    def rename_research(research_id: str, new: Name) -> OpenResearch:
        find(research_id)
        return show(store.change(research_id, name=new.name))

    @app.delete("/api/researches/{research_id}", status_code=204)
    def delete_research(research_id: str) -> None:
        """Delete it from this computer, with its uploaded files, log, memo and slides."""
        record = find(research_id)
        if record.status in WORKING:
            raise HTTPException(409, "The agent is still working on this. Delete it when the agent is done.")
        store.delete(research_id)
        reviews.pop(research_id, None)
        texts.pop(research_id, None)
        results.pop(research_id, None)
        # Only ever a folder that upload() made. The example company must stay.
        if record.folder and record.folder.parent == uploads and not record.is_example:
            shutil.rmtree(record.folder, ignore_errors=True)
        for run_id in record.run_ids:
            for path in run_dir.glob(f"{run_id}*"):
                path.unlink(missing_ok=True)

    # The files ------------------------------------------------------------------

    @app.post("/api/researches/{research_id}/example")
    def use_example(research_id: str) -> OpenResearch:
        record = find(research_id)
        refuse_if_working(record)
        if record.documents:
            raise HTTPException(409, "This research already has files.")
        return show(save_documents(record, PACKAGE, is_example=True))

    @app.post("/api/researches/{research_id}/documents")
    def upload(research_id: str, files: list[UploadFile]) -> OpenResearch:
        """Also after a review. It is only used once the user checks the application again."""
        record = find(research_id)
        names = [_safe_name(file.filename) for file in files]
        for file, name in zip(files, names):
            if file.size and file.size > MAX_BYTES:
                raise HTTPException(413, f"{name} is too large. The limit is {MAX_BYTES // 1024 // 1024} MB.")
        return add_files(record, {name: file.file for file, name in zip(files, names)})

    # An annual report from the web. The user asks for the search and picks the file ---

    @app.post("/api/researches/{research_id}/reports/search")
    def search_reports(research_id: str, asked: Company) -> OpenResearch:
        record = find(research_id)
        refuse_if_working(record)
        if practice or record.is_example:
            raise HTTPException(409, "The example company is made up, so there is nothing to find on the web.")
        company = " ".join(asked.company.split())
        try:
            return show(store.change(research_id, borrower=company, reports=find_reports(company)))
        except CannotAdd as error:
            raise HTTPException(502, str(error)) from error

    @app.post("/api/researches/{research_id}/reports/add")
    def add_report(research_id: str, chosen: Chosen) -> OpenResearch:
        """Download one of the results that the user was shown. Never another address."""
        record = find(research_id)
        refuse_if_working(record)
        if not any(r.url == chosen.url and r.is_file for r in record.reports or []):
            raise HTTPException(400, "Choose one of the files that the search found.")
        try:
            name, content = download_report(chosen.url, MAX_BYTES)
        except CannotAdd as error:
            raise HTTPException(502, str(error)) from error
        name = _safe_name(name)
        if any(d.doc_id == name for d in record.documents):
            raise HTTPException(409, f"There is already a file with the name {name}.")
        return add_files(record, {name: BytesIO(content)}, web={name: chosen.url})

    @app.get("/api/researches/{research_id}/documents/{name}")
    def open_document(research_id: str, name: str) -> FileResponse:
        path = find_document(find(research_id), name)
        return FileResponse(
            path, filename=name, content_disposition_type="inline", headers={"X-Content-Type-Options": "nosniff"}
        )

    @app.delete("/api/researches/{research_id}/documents/{name}")
    def remove_document(research_id: str, name: str) -> OpenResearch:
        """Remove a file that no review has used. After that the findings quote it, so it must stay."""
        record = find(research_id)
        refuse_if_used(record, name)
        if record.is_example or record.folder is None:
            raise HTTPException(409, "The files of the example company cannot be removed.")
        path = find_document(record, name)
        take_turn()  # so a review cannot start while the file is removed
        try:
            refuse_if_used(find(research_id), name)
            path.unlink(missing_ok=True)
        finally:
            reading.release()
        return show(save_documents(record, record.folder))

    # The review -----------------------------------------------------------------

    def new_review(record: Record, run_id: str | None = None) -> CreditReview:
        """A review that has not started, or a saved one if run_id is given."""
        if make_review:
            review = make_review(saver=store.saver, run_id=run_id)
        elif practice:
            tools = {n: t for n, t in ready_tools().items() if n not in ("web_search", "fetch_url")}
            review = CreditReview(PreparedReplies(), tools, run_dir, saver=store.saver, run_id=run_id)
            if not run_id:
                review.trace.add("settings", sample=True, model="prepared answers, no model", folder=record.folder)
        else:
            # Langfuse gets whole prompts, so only the example company may be sent there.
            review = CreditReview(observe=record.is_example, saver=store.saver, run_id=run_id)

        def listen(event: str, details: dict) -> None:
            if found := describe(event, details, store.steps(record.id)):
                store.add_step(record.id, *found)

        review.trace.listener = listen
        reviews[record.id] = review
        return review

    def saved_review(record: Record) -> CreditReview:
        """The review as it was, also after a restart."""
        if review := reviews.get(record.id):
            return review
        review = new_review(record, record.run_ids[-1])
        review.reopen()
        return review

    @app.post("/api/researches/{research_id}/start")
    def start(research_id: str, asked: Start) -> OpenResearch:
        record = find(research_id)
        if not record.documents:
            raise HTTPException(400, "Add the files first.")
        take_turn()
        # Read again, because another click can have started it a moment ago.
        record = find(research_id)
        may_send = asked.may_send_names or (record.status == "waiting_for_accounts" and record.names_allowed)
        if not can_start(record):
            reading.release()
            raise HTTPException(409, "This review has already been started.")
        if settings().sends_to and not record.is_example and not may_send:
            reading.release()
            raise HTTPException(400, "The model will see every name in the files. Confirm that you are allowed to send them.")
        store.clear_steps(record.id)
        is_again = record.status in REVIEWED
        earlier = record.model_dump(mode="json", include=set(RESULT)) if is_again else None
        without_report = record.without_report or asked.without_report
        is_first = not is_again  # a user who has a result is not asked for the report again
        record = store.change(
            record.id, status="running", error=None, claims=[], decisions={},
            passed={}, not_checked={}, measures={}, ratios=[], findings=[], files=[], paths=[],
            without_report=without_report, names_allowed=may_send,
            chat_allowed=record.chat_allowed or may_send, new_files=[], earlier=earlier, rerun_error=None,
        )

        def first_part() -> None:
            pages = texts.get(record.id) or every_text(quick=True)
            missing = missing_files(record.documents, pages)
            if set(missing) & {"evidence", "report"} and record.id not in texts:
                pages = every_text()  # read with care before we say that there is no audited report
                missing = missing_files(record.documents, pages)
            texts[record.id] = pages
            is_missing = bool({"evidence", "report"} & set(missing))  # no audited report, which is a red flag
            if missing and is_first and not without_report:
                # Ask before the model is used, so the user does not pay for a review that must be done again.
                store.change(
                    record.id, status="waiting_for_accounts", missing=missing, borrower=record.borrower or likely_borrower(pages)
                )
                return
            review = new_review(record)
            store.change(record.id, run_ids=[*record.run_ids, review.run_id], log=review.trace.path)
            if claims := review.start(REQUEST, is_missing, _say_where_from(record.web_files)):
                # Everything found so far, because the user sees the whole analysis before the report is written.
                store.change(record.id, status="waiting_for_review", claims=claims, earlier=None, **_describe_results(review))
            else:
                save_results(record.id, review)

        in_background(record, first_part)
        return show(record)

    def save_results(research_id: str, review: CreditReview) -> None:
        record = find(research_id)
        results.pop(research_id, None)
        if practice:  # save_files would say that a real model was used
            made = make_files(Case.from_log(review.trace.path), run_dir, record.outputs, record.design)
        else:
            made = save_files(review, record.outputs, record.design)
        store.change(
            research_id, status="done", earlier=None, **_describe_files(record, made, record.design),
            findings=review.findings, **_describe_results(review),
        )

    @app.get("/api/researches/{research_id}/steps/{number}")
    def get_step(research_id: str, number: int) -> list[Part]:
        """What was sent and what came back in one step of the log. The first step is number 1."""
        parts = store.parts(research_id, number)
        if parts is None:
            raise HTTPException(404, "There is no such step.")
        return parts

    @app.put("/api/researches/{research_id}/decisions", status_code=204)
    def keep_answers(research_id: str, answer: Decisions) -> None:
        """Save the answers so far. The report is written after POST. All of them each time, so one can be taken back."""
        record = find(research_id)
        if record.status != "waiting_for_review":
            raise HTTPException(409, "This review is not waiting for you.")
        ids = {claim.claim_id for claim in record.claims}
        store.change(research_id, decisions={i: d for i, d in answer.decisions.items() if i in ids})

    @app.post("/api/researches/{research_id}/decisions")
    def decide(research_id: str, answer: Decisions) -> OpenResearch:
        record = find(research_id)
        # Claims from before there were questions have no handling, so each one needs an answer.
        if any(c.claim_id not in answer.decisions for c in record.claims if c.handling in ("ask", None)):
            raise HTTPException(400, "Answer every question first.")
        decisions: dict[str, Decision] = {c.claim_id: answer.decisions.get(c.claim_id, "confirmed") for c in record.claims}
        take_turn()
        if find(research_id).status != "waiting_for_review":
            reading.release()
            raise HTTPException(409, "This review is not waiting for you.")
        record = store.change(research_id, status="writing", error=None, decisions=decisions)

        def last_part() -> None:
            review = saved_review(record)
            review.decide(decisions)
            save_results(research_id, review)

        in_background(record, last_part)
        return show(record)

    # What it makes --------------------------------------------------------------

    @app.post("/api/researches/{research_id}/files")
    def make_file(research_id: str, wanted: NewFile) -> OpenResearch:
        """Make the memo or the slides later, from the saved log. No model is needed."""
        record = find(research_id)
        if record.status != "done" or record.log is None or record.folder is None:
            raise HTTPException(409, "The review must be done first.")
        if any(file.kind == wanted.kind for file in record.files):
            raise HTTPException(409, "This file already exists.")
        made = make_again(record, [wanted.kind], record.design)
        files = _describe_files(record, [*(record.made or record.paths), *made], record.design)
        return show(store.change(research_id, outputs=[*record.outputs, wanted.kind], **files))

    @app.post("/api/researches/{research_id}/design")
    def choose_design(research_id: str, choice: DesignChoice) -> OpenResearch:
        """Another look for the memo and the slides, with the same content. No model is needed."""
        record = find(research_id)
        if record.status in WORKING:
            raise HTTPException(409, "The agent is still working on this. Choose a design when it is done.")
        if record.status != "done" or record.log is None or record.folder is None:
            return show(store.change(research_id, design=choice.design))  # used when the files are made
        if record.files and all(f"-{choice.design}-" in file.file_name for file in record.files):
            return show(record)  # not so for the plain report, or for files from before there were designs
        made = make_again(record, record.outputs, choice.design)
        return show(store.change(research_id, design=choice.design, **_describe_files(record, made, choice.design)))

    @app.put("/api/researches/{research_id}/files/{number}")
    def save_edit(research_id: str, number: int, name: Annotated[str, Form()], file: UploadFile) -> OpenResearch:
        """Keep what the user changed in the editor. The file that code made stays as it is.

        name: of the file that was opened. A new design or a new review can have replaced it since then.
        """
        record, original = find_made(research_id, number, name)
        if file.size and file.size > MAX_BYTES:
            raise HTTPException(413, f"The file is too large. The limit is {MAX_BYTES // 1024 // 1024} MB.")
        try:
            edited = save_edited(original, file.file.read())
        except CannotSave as error:
            raise HTTPException(400, str(error)) from error
        if original.with_suffix(".pdf") in (record.made or record.paths) and to_pdf(edited) is None:
            edited.with_suffix(".pdf").unlink(missing_ok=True)  # an older copy would show old words
        record = find(research_id)
        edits = record.edits | {original.name: record.edits.get(original.name, 0) + 1}
        return keep_edits(record, edits)

    @app.delete("/api/researches/{research_id}/files/{number}/edit")
    def undo_edit(research_id: str, number: int, name: str) -> OpenResearch:
        """Go back to the file that code made. The edited one is deleted."""
        record, original = find_made(research_id, number, name)
        shown = keep_edits(record, {n: times for n, times in record.edits.items() if n != original.name})
        for path in (edited_path(original), edited_path(original).with_suffix(".pdf")):
            path.unlink(missing_ok=True)
        return shown

    def find_made(research_id: str, number: int, name: str) -> tuple[Record, Path]:
        """The original of a file on the screen."""
        record = find(research_id)
        if record.status != "done":
            raise HTTPException(409, "The review must be done first.")
        if not 0 <= number < len(record.paths) or record.paths[number].name != name:
            raise HTTPException(409, "This file was replaced after you opened it, so nothing was saved here. Download your version to keep it.")
        shown = record.paths[number]
        original = next((p for p in record.made or record.paths if shown in (p, edited_path(p))), None) if can_edit(shown) else None
        if original is None or not original.is_file():
            raise HTTPException(400, "Only the memo and the slides can be edited, not a PDF copy or the plain report.")
        return record, original

    def keep_edits(record: Record, edits: dict[str, int]) -> OpenResearch:
        changed = record.model_copy(update={"edits": edits})
        return show(store.change(record.id, edits=edits, **_describe_files(changed, record.made or record.paths, record.design)))

    def make_again(record: Record, kinds: Sequence[str], design: str) -> list[str]:
        """Make files of a finished review from its saved log."""
        assert record.log is not None and record.folder is not None
        try:
            if record.id not in results:
                take_turn()  # the figures are read from the uploaded files again
                with files_of(record.folder):
                    results[record.id] = Case.from_log(record.log)
            return make_files(results[record.id], record.log.parent, kinds, design)
        except HTTPException:
            raise
        except Exception as error:
            raise HTTPException(500, f"The file could not be made: {error}") from error

    @app.get("/api/researches/{research_id}/files/{number}")
    def download(research_id: str, number: int) -> FileResponse:
        paths = find(research_id).paths
        if not 0 <= number < len(paths) or not paths[number].is_file():
            raise HTTPException(404, "There is no such file.")
        return FileResponse(paths[number], filename=paths[number].name)

    # The chat -------------------------------------------------------------------

    def show_chat(research_id: str) -> Chat:
        return Chat(messages=store.messages(research_id), research=show(find(research_id)))

    def find_message(research_id: str, number: int) -> Message:
        found = next((m for m in store.messages(research_id) if m.number == number and m.card), None)
        if found is None:
            raise HTTPException(404, "There is nothing to approve in that message.")
        return found

    def situation(record: Record) -> Situation:
        unanswered = sum(c.handling in ("ask", None) and c.claim_id not in record.decisions for c in record.claims)
        return Situation(
            name=record.name, status=record.status, status_words=_say_where_it_stands(record, unanswered), unanswered=unanswered,
            files={d.doc_id: record.titles.get(d.doc_id, d.doc_id) for d in record.documents}, new_files=record.new_files,
            borrower=record.borrower, design=record.design, made=[file.kind for file in record.files],
            links={r.url: r.title for r in record.reports or [] if r.is_file and r.url not in record.web_files.values()},
        )

    def notes_of(record: Record) -> list[Note]:
        """The work of all the agents. Read from the saved result, so it is the same as on the screen."""
        steps = store.steps(record.id)
        return review_notes(
            record.claims, record.decisions, record.findings, record.ratios, record.measures, record.passed, record.not_checked,
            record.ignored, [s.text for s in steps], sum(sum(s.tokens.values()) for s in steps if s.tokens), settings().model,
        )

    def reply(record: Record, text: str) -> Message:
        """The agent's answer. It is always saved, also if it is a problem, so the user sees what happened."""
        if practice:
            return Message(role="agent", text="Practice mode has no model, so it cannot answer questions.", is_problem=True)
        if record.status in WORKING:
            return Message(role="agent", text="I am still working on the review. Ask me again when it is ready.", is_problem=True)
        earlier = [(m.role, m.text + _say_card(m.card)) for m in store.messages(record.id)[:-1]]
        try:
            review = saved_review(record) if record.status in REVIEWED else None  # before that, no page has been read
            said = assist(
                text, make_llm(), situation(record), earlier, review.sources if review else [], notes_of(record),
            )
            if review:
                review.trace.add("question", question=text, answer=said)
        except Exception as error:
            return Message(role="agent", text=f"The model did not answer: {error}", is_problem=True)
        return Message(role="agent", **said.model_dump())

    @app.get("/api/researches/{research_id}/chat")
    def open_chat(research_id: str) -> Chat:
        return show_chat(research_id)

    @app.post("/api/researches/{research_id}/chat")
    def send_message(research_id: str, new: NewMessage) -> Chat:
        record = find(research_id)
        if settings().sends_to and not record.is_example and not record.chat_allowed:
            if not new.may_send_names:
                raise HTTPException(400, "The model will see your messages and the names in them. Confirm that you are allowed to send them.")
            record = store.change(research_id, chat_allowed=True)
        store.add_message(research_id, Message(role="user", text=new.text))
        answer = reply(record, new.text)
        find(research_id)  # it can have been deleted while the model was thinking
        store.add_message(research_id, answer)
        return show_chat(research_id)

    # How each action of agent/actions.py is done: the same functions as the buttons, so the same checks count.
    DO: dict[str, Callable[[str, dict[str, Any], bool], Any]] = {
        "start_review": lambda i, _, names: start(i, Start(may_send_names=names)),
        "start_without_report": lambda i, _, names: start(i, Start(may_send_names=names, without_report=True)),
        "check_again": lambda i, _, names: start(i, Start(may_send_names=names)),
        "find_report": lambda i, given, _: search_reports(i, Company(**given)),
        "add_report": lambda i, given, _: add_report(i, Chosen(**given)),
        "remove_file": lambda i, given, _: remove_document(i, given["name"]),
        "write_report": lambda i, *_: decide(i, Decisions(decisions=find(i).decisions)),
        "make_file": lambda i, given, _: make_file(i, NewFile(**given)),
        "change_design": lambda i, given, _: choose_design(i, DesignChoice(**given)),
        "rename": lambda i, given, _: rename_research(i, Name(**given)),
    }
    app.state.actions = tuple(DO)  # for the test that every action can be done

    @app.post("/api/researches/{research_id}/chat/{number}/approve")
    def approve(research_id: str, number: int, approval: Approval) -> Chat:
        """Only the user's click comes here. The model has no way to call it."""
        find(research_id)
        find_message(research_id, number)
        card = store.move_card(research_id, number, "waiting", status="working", problem="")
        if card is None:
            raise HTTPException(409, "This was already approved or cancelled.")
        store.move_card(research_id, number, "working", **do(research_id, card, approval.may_send_names))
        return show_chat(research_id)

    def do(research_id: str, card: Card, may_send_names: bool) -> dict[str, Any]:
        """Do what a card says. Gives back what changes on the card."""
        starts = card.action in ("start_review", "start_without_report", "check_again")
        now = find(research_id)
        before = {"change_design": DESIGNS.get(now.design, now.design), "rename": now.name}.get(card.action, "")
        try:
            DO[card.action](research_id, card.arguments, may_send_names)
        except HTTPException as error:
            if starts and error.status_code == 400 and find(research_id).documents and not may_send_names:
                # The only thing that is missing is the user's word that the names may be sent.
                return {"status": "waiting", "asks_names": True}
            return {"status": "failed", "problem": str(error.detail)}
        except Exception as error:
            return {"status": "failed", "problem": str(error) or type(error).__name__}
        return {"status": "approved", "before": before}

    @app.post("/api/researches/{research_id}/chat/{number}/cancel")
    def cancel(research_id: str, number: int) -> Chat:
        find(research_id)
        find_message(research_id, number)
        if store.move_card(research_id, number, "waiting", status="cancelled") is None:
            raise HTTPException(409, "This was already approved or cancelled.")
        return show_chat(research_id)

    return app


def _safe_name(given: str | None) -> str:
    """Only the last part of a file name, so an upload cannot be written somewhere else."""
    name = (given or "").replace("\\", "/").split("/")[-1].strip().lstrip(".")
    if not name or "\0" in name or len(name.encode()) > 200:
        raise HTTPException(400, "A file has a name that cannot be used. Rename it and try again.")
    if Path(name).suffix.lower() not in KINDS:
        raise HTTPException(400, f"{name} cannot be read. Send a PDF, Word (.docx), Excel (.xlsx), .csv or .txt file.")
    return name


def _say_where_it_stands(record: Record, unanswered: int) -> str:
    """For the chat, so the agent can say what comes next."""
    match record.status:
        case "waiting_for_accounts":
            return _say_what_is_missing(record.missing)
        case "waiting_for_review" if unanswered:
            return f"The files are read. {unanswered} questions wait for the user's answer in the Review tab. Then the report can be written."
        case "waiting_for_review":
            return "The files are read and every question is answered. The report can be written."
        case "done" if record.new_files:
            return "The report is written, but there are new files that it does not know. They can be checked."
        case "done":
            return "The report is written. The user can ask about it, and open the memo and slides in the Studio."
        case "failed" | "stopped":
            return f"The review stopped: {record.error}. It can be started again."
    if record.documents:
        return "Not started. The files are here, so the review can start."
    return "Not started. The user must first add the loan application under Sources on the left."


def _say_what_is_missing(missing: list[Missing]) -> str:
    """The same as the screen says, see ReportNeeded.tsx."""
    if missing == ["application"]:
        return "The files hold no loan application. The user can add it, or go on without it."
    found = "only a loan application" if "evidence" in missing else "no audited annual report"
    if "application" in missing:
        found = "no loan application and no audited annual report"
    return f"The files hold {found}. The user can add what is missing, search for the annual report on the web, or go on without it."


def _say_card(card: Card | None) -> str:
    if card is None:
        return ""
    before = f". Before: {card.before}" if card.before else ""
    return f" [You suggested: {card.title}. {card.problem or card.status}{before}]"


def _say_where_from(web_files: dict[str, str]) -> dict[str, str]:
    """Goes into the memo, so a reader knows that the borrower did not send these files."""
    return {
        f"source of {name}": f"downloaded from {url}, not sent by the borrower. Check that it is the right company and year"
        for name, url in web_files.items()
    }


def _describe_results(review: CreditReview) -> dict[str, Any]:
    """What code found besides the claims."""
    return {
        "passed": review.passed, "not_checked": review.not_checked,
        "measures": review.measures, "ratios": review.ratios,
    }


def _describe_files(record: Record, made: Sequence[str | Path], design: str = DEFAULT_DESIGN) -> dict[str, list]:
    """The lists that are saved for the files of a research. made: as code made them.

    An edited file takes the place of its original, also when the user comes back to that design.
    """
    originals, paths, times = [Path(path) for path in made], [], []
    for original in originals:
        source = next((p for p in originals if can_edit(p) and p.with_suffix(original.suffix) == original), original)
        edits = record.edits.get(source.name, 0)
        path = edited_path(original) if edits else original
        if edits and not path.is_file():
            if original.suffix == ".pdf":
                continue  # LibreOffice could not make a copy of the edited file
            path, edits = original, 0
        paths.append(path)
        times.append(edits)
    files = [_describe_file(record.id, n, path, design, edits) for n, (path, edits) in enumerate(zip(paths, times))]
    return {"made": originals, "paths": paths, "files": files}


def _describe_file(research_id: str, number: int, path: Path, design: str, edits: int = 0) -> OutputFile:
    kind: Literal["memo", "slides", "report"] = "report"
    name = "Plain report"
    if path.stem.endswith("-memo"):
        kind, name = "memo", "Credit memo"
    elif path.stem.endswith("-slides"):
        kind, name = "slides", "Slides"
    if path.suffix == ".pdf":
        name += " (PDF)"
    # The design and the edits are only there to make the address new, so a browser never shows an older look it has kept.
    url = f"/api/researches/{research_id}/files/{number}?design={design}&edit={edits}"
    return OutputFile(kind=kind, name=name, is_edited=edits > 0, file_name=path.name, url=url)
