"""The server, with a fake LLM or prepared answers. No model and no API key."""
import sqlite3
import threading
import time

import pytest
from fakes import FAKE_TOOLS
from test_run import make_llm

pytest.importorskip("fastapi")
pytest.importorskip("pptx")
from fastapi.testclient import TestClient

from fineprint import config
from fineprint.agent.followup import Answered
from fineprint.agent.run import CreditReview
from fineprint.api import store
from fineprint.api.server import create_app
from fineprint.outputs import files, sample
from fineprint.tools.reports import CannotAdd, FoundReport

PDF = (sample.PACKAGE / "announcement.pdf").read_bytes()
APPLICATION = (sample.PACKAGE / "loan_application.pdf").read_bytes()
REPORT = (sample.PACKAGE / "annual_report.pdf").read_bytes()


@pytest.fixture(autouse=True)
def folders(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUN_DIR", tmp_path / "runs")
    monkeypatch.setattr(files, "to_pdf", lambda path: None)
    monkeypatch.setattr(config, "LLM_PROVIDER", "scnet")


def no_model(**_):
    raise AssertionError("a test must never start a real model")


def fake_review(**saved):
    return CreditReview(make_llm(), FAKE_TOOLS, **saved)


def create(client, **new):
    return client.post("/api/researches", json=new).json()["id"]


def example(client):
    """A new research with the example company's files."""
    research = create(client)
    assert client.post(f"/api/researches/{research}/example").status_code == 200
    return research


def start(client, research, **asked):
    return client.post(f"/api/researches/{research}/start", json={"without_report": True} | asked)


def wait_for(client, research, *statuses):
    for _ in range(400):
        shown = client.get(f"/api/researches/{research}").json()
        if shown["status"] in statuses:
            return shown
        time.sleep(0.05)
    raise AssertionError(f"still {shown['status']}, {shown['error']}")


def answer(client, research, shown, decision="confirmed"):
    decisions = {claim["claim_id"]: decision for claim in shown["claims"]}
    return client.post(f"/api/researches/{research}/decisions", json={"decisions": decisions})


def upload(client, research, name="loan.pdf", content=PDF):
    return client.post(f"/api/researches/{research}/documents", files=[("files", (name, content))])


def test_the_whole_flow_in_practice_mode():
    client = TestClient(create_app(practice=True))
    settings = client.get("/api/settings").json()
    assert settings["practice"] and settings["sends_to"] is None and not settings["hides_names"]
    research = example(client)
    url = f"/api/researches/{research}"
    assert [d["pages"] for d in client.get(url).json()["documents"]] == [1, 6, 1]

    assert start(client, research).json()["status"] == "running"
    shown = wait_for(client, research, "waiting_for_review", "failed")
    steps = [step["text"] for step in shown["activity"]]
    assert "Read annual_report.pdf, page 6" in steps and "Challenged claim 13" in steps

    def open_step(text):
        return client.get(f"{url}/steps/{steps.index(text) + 1}").json()

    call, result = open_step("Read annual_report.pdf, page 6")
    assert call["text"] == 'get_page(doc_id="annual_report.pdf", page=6)'
    assert "Notes to the financial statements" in result["text"]
    request, reply = open_step("Challenged claim 1")
    assert request["title"] == "Request to the model, as the skeptic" and len(request["text"]) > 100
    assert "verdict" in reply["text"]
    assert client.get(f"{url}/steps/0").status_code == 404
    assert client.get(f"{url}/steps/{len(steps) + 1}").status_code == 404

    ids = [claim["claim_id"] for claim in shown["claims"]]
    decisions = {i: "confirmed" for i in ids} | {ids[0]: "rejected"}
    missing = client.post(f"{url}/decisions", json={"decisions": {ids[0]: "confirmed"}})
    assert missing.status_code == 400
    assert client.post(f"{url}/decisions", json={"decisions": decisions}).json()["status"] == "writing"

    shown = wait_for(client, research, "done", "failed")
    assert shown["error"] is None
    assert f"f-{ids[0]}" not in [f["finding_id"] for f in shown["findings"]]
    assert shown["not_checked"][ids[0]].startswith("removed by the reviewer")
    assert [f["kind"] for f in shown["files"]] == ["memo", "slides"]
    assert [f["file_name"].rsplit(".")[-1] for f in shown["files"]] == ["docx", "pptx"]
    for file in shown["files"]:
        assert client.get(file["url"]).content.startswith(b"PK")
    assert client.post(f"{url}/decisions", json={"decisions": decisions}).status_code == 409
    assert not list(config.RUN_DIR.glob("*.jsonl")) and list(config.RUN_DIR.glob("practice/*.jsonl"))
    # Paths on this computer are for the server only.
    assert not {"folder", "paths", "log", "run_ids"} & shown.keys()


def test_practice_researches_are_kept_apart_from_real_ones():
    create(TestClient(create_app(practice=True)), name="Practice")
    assert TestClient(create_app(make_review=no_model)).get("/api/researches").json() == []


def test_practice_mode_never_answers_about_your_own_files():
    client = TestClient(create_app(practice=True))
    assert upload(client, create(client)).status_code == 409


# The home page ----------------------------------------------------------------------


def test_a_research_is_listed_renamed_and_sorted():
    client = TestClient(create_app(make_review=no_model))
    first, second = create(client, name="  Chi  Ho loan "), create(client)
    assert [r["name"] for r in client.get("/api/researches").json()] == ["Untitled research", "Chi Ho loan"]
    upload(client, first)
    assert client.patch(f"/api/researches/{first}", json={"name": "Chi Ho"}).json()["name"] == "Chi Ho"
    (newest, oldest) = client.get("/api/researches").json()
    assert (newest["id"], newest["name"], newest["file_count"]) == (first, "Chi Ho", 1)
    assert (oldest["id"], oldest["status"], oldest["agent"]) == (second, "not_started", "credit")


@pytest.mark.parametrize("new", [{"outputs": []}, {"outputs": ["song"]}, {"agent": "startup"}, {"design": "nope"}, {"name": "x" * 101}])
def test_a_research_we_cannot_make_is_refused(new):
    client = TestClient(create_app(make_review=no_model))
    assert client.post("/api/researches", json=new).status_code == 422
    assert client.get("/api/researches").json() == []


def test_only_the_chosen_file_is_made_and_the_other_one_later():
    client = TestClient(create_app(practice=True))
    research = create(client, outputs=["slides"])
    client.post(f"/api/researches/{research}/example")
    start(client, research)
    answer(client, research, wait_for(client, research, "waiting_for_review", "failed"))
    assert [f["kind"] for f in wait_for(client, research, "done", "failed")["files"]] == ["slides"]

    later = client.post(f"/api/researches/{research}/files", json={"kind": "memo"}).json()
    assert [f["kind"] for f in later["files"]] == ["slides", "memo"] and later["outputs"] == ["slides", "memo"]
    assert all(client.get(file["url"]).content.startswith(b"PK") for file in later["files"])
    assert client.post(f"/api/researches/{research}/files", json={"kind": "memo"}).status_code == 409


def test_the_design_is_chosen_first_and_can_be_changed_later():
    client = TestClient(create_app(practice=True))
    research = create(client, outputs=["slides"], design="redline")
    url = f"/api/researches/{research}"
    client.post(f"{url}/example")
    assert client.post(f"{url}/design", json={"design": "swiss-grid"}).json()["design"] == "swiss-grid"  # not made yet
    start(client, research)
    answer(client, research, wait_for(client, research, "waiting_for_review", "failed"))
    (first,) = wait_for(client, research, "done", "failed")["files"]
    assert "swiss-grid-slides" in first["file_name"]

    changed = client.post(f"{url}/design", json={"design": "night-desk"}).json()
    (second,) = changed["files"]  # only the output that was asked for
    assert changed["design"] == "night-desk" and "night-desk-slides" in second["file_name"]
    assert second["url"] != first["url"] and client.get(second["url"]).content.startswith(b"PK")
    later = client.post(f"{url}/files", json={"kind": "memo"}).json()
    assert ["night-desk" in f["file_name"] for f in later["files"]] == [True, True]
    assert client.post(f"{url}/design", json={"design": "../nope"}).status_code == 422

    again = TestClient(create_app(practice=True))  # after a restart
    assert again.get(url).json()["design"] == "night-desk"
    assert len(again.post(f"{url}/design", json={"design": "front-page"}).json()["files"]) == 2

    # Files from before there were designs can be made again, also in the default design.
    db = store.Store(config.DB_PATH.with_stem(f"{config.DB_PATH.stem}-practice"))
    old = [store.OutputFile(kind="slides", name="Slides", file_name="run-slides.pptx", url="x")]
    db.change(research, design="house-style", files=old)
    made = again.post(f"{url}/design", json={"design": "house-style"}).json()["files"]
    assert all("house-style" in f["file_name"] for f in made)
    client.delete(url)
    assert not list(config.RUN_DIR.rglob("*.pptx"))  # in every design


def test_a_research_from_before_the_designs_still_opens():
    db = store.Store(config.DB_PATH)
    record = db.create("Old", "credit", ["memo"])
    with db._db:
        db._db.execute("UPDATE researches SET details = json_remove(details, '$.design')")
    assert db.get(record.id).design == "house-style"


# After a restart --------------------------------------------------------------------


def test_a_finished_research_opens_after_a_restart(monkeypatch):
    client = TestClient(create_app(make_review=fake_review))
    research = example(client)
    start(client, research)
    answer(client, research, wait_for(client, research, "waiting_for_review", "failed"))
    before = wait_for(client, research, "done", "failed")

    asked = []
    monkeypatch.setattr(
        CreditReview, "ask", lambda self, question: asked.append(self.sources) or Answered(answer=question)
    )
    again = TestClient(create_app(make_review=fake_review))
    assert again.get(f"/api/researches/{research}").json() == before
    assert again.get(f"/api/researches/{research}/steps/1").json()
    assert again.get(before["files"][0]["url"]).status_code == 200
    assert again.post(f"/api/researches/{research}/questions", json={"question": "When?"}).json()["answer"] == "When?"
    assert asked[0] and asked[0][0].text  # the pages it had read are still there


def test_only_the_questions_need_an_answer():
    client = TestClient(create_app(practice=True))
    research = example(client)
    start(client, research)
    shown = wait_for(client, research, "waiting_for_review", "failed")
    # The whole analysis is there before anything is written.
    assert shown["ratios"] and shown["passed"] and shown["not_checked"] and shown["findings"] == []
    asked = [c["claim_id"] for c in shown["claims"] if c["handling"] == "ask"]
    other = next(c["claim_id"] for c in shown["claims"] if c["handling"] == "kept" and c["check_id"] == "C01")
    assert 0 < len(asked) < len(shown["claims"])
    url = f"/api/researches/{research}/decisions"
    assert client.post(url, json={"decisions": {other: "rejected"}}).status_code == 400
    # A claim that needed no answer can still be removed. The others are kept.
    assert client.post(url, json={"decisions": {i: "confirmed" for i in asked} | {other: "rejected"}}).status_code == 200
    done = wait_for(client, research, "done", "failed")
    found = {f["finding_id"] for f in done["findings"]}
    assert f"f-{other}" not in found and {f"f-{i}" for i in asked} < found and "f-rule-dscr_low" in found
    assert done["decisions"].keys() == {c["claim_id"] for c in shown["claims"]} and done["ratios"] == shown["ratios"]


def test_a_review_goes_on_after_a_restart():
    client = TestClient(create_app(practice=True))
    research = example(client)
    start(client, research)
    shown = wait_for(client, research, "waiting_for_review", "failed")
    first = shown["claims"][0]["claim_id"]
    url = f"/api/researches/{research}/decisions"
    assert client.put(url, json={"decisions": {first: "rejected", "unknown": "confirmed"}}).status_code == 204

    again = TestClient(create_app(practice=True))
    shown = again.get(f"/api/researches/{research}").json()
    assert shown["status"] == "waiting_for_review" and shown["decisions"] == {first: "rejected"}
    everything = {c["claim_id"]: "confirmed" for c in shown["claims"]} | shown["decisions"]
    again.post(url, json={"decisions": everything})
    done = wait_for(again, research, "done", "failed")
    assert done["error"] is None and len(done["files"]) == 2
    assert first in done["not_checked"] and len(done["findings"]) > 10


def test_a_review_that_was_working_can_be_started_again():
    client = TestClient(create_app(practice=True))
    research = example(client)
    store.Store(practice_file()).change(research, status="running")  # the power went off
    again = TestClient(create_app(practice=True))
    shown = again.get(f"/api/researches/{research}").json()
    assert shown["status"] == "stopped" and "stopped" in shown["error"]
    assert start(again, research).status_code == 200
    first = wait_for(again, research, "waiting_for_review", "failed")
    assert first["error"] is None and len({step["text"] for step in first["activity"]}) > 5


def test_a_problem_while_writing_keeps_the_answers(monkeypatch):
    client = TestClient(create_app(practice=True))
    research = example(client)
    start(client, research)
    shown = wait_for(client, research, "waiting_for_review", "failed")

    def broken(*_):
        raise RuntimeError("no connection")

    monkeypatch.setattr("fineprint.agent.graph.write", broken)
    answer(client, research, shown, "rejected")
    time.sleep(0.1)
    stopped = wait_for(client, research, "waiting_for_review", "failed", "done")
    assert stopped["status"] == "waiting_for_review" and stopped["error"] == "no connection"
    assert set(stopped["decisions"].values()) == {"rejected"}


def test_the_last_answers_count_when_writing_is_done_again(monkeypatch):
    from fineprint.agent import graph

    write, calls = graph.write, []

    def fails_once(state, llm):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("no connection")
        return write(state, llm)

    monkeypatch.setattr(graph, "write", fails_once)
    client = TestClient(create_app(practice=True))
    research = example(client)
    start(client, research)
    shown = wait_for(client, research, "waiting_for_review", "failed")
    answer(client, research, shown, "rejected")
    while client.get(f"/api/researches/{research}").json()["status"] == "writing":
        time.sleep(0.02)
    again = TestClient(create_app(practice=True))
    answer(again, research, shown, "confirmed")
    done = wait_for(again, research, "done", "failed")
    assert done["findings"] and not any(note.startswith("removed") for note in done["not_checked"].values())


# Deleting ---------------------------------------------------------------------------


def practice_file():
    return config.DB_PATH.with_stem(f"{config.DB_PATH.stem}-practice")


def test_deleting_leaves_nothing_behind():
    client = TestClient(create_app(make_review=fake_review))
    keep, research = create(client, name="Keep"), create(client, name="Secret Borrower Limited")
    upload(client, keep, "keep.pdf")
    upload(client, research, "secret-file.pdf")
    start(client, research, may_send_names=True)
    answer(client, research, wait_for(client, research, "waiting_for_review", "failed"))
    wait_for(client, research, "done", "failed")
    assert list(config.RUN_DIR.iterdir())

    assert client.delete(f"/api/researches/{research}").status_code == 204
    assert client.get(f"/api/researches/{research}").status_code == 404
    assert [p.name for p in config.UPLOAD_DIR.rglob("*.pdf")] == ["keep.pdf"]
    assert list(config.RUN_DIR.iterdir()) == []
    with sqlite3.connect(config.DB_PATH) as db:
        for table in ("checkpoints", "writes", "steps"):
            assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
    for path in config.DB_PATH.parent.iterdir():
        assert b"Secret Borrower" not in path.read_bytes() and b"secret-file" not in path.read_bytes()
    assert [r["name"] for r in client.get("/api/researches").json()] == ["Keep"]


def test_deleting_never_touches_the_example_company():
    client = TestClient(create_app(make_review=no_model))
    before = sorted(p.name for p in sample.PACKAGE.iterdir())
    assert client.delete(f"/api/researches/{example(client)}").status_code == 204
    assert sorted(p.name for p in sample.PACKAGE.iterdir()) == before


def test_the_database_is_only_for_this_user():
    TestClient(create_app(make_review=no_model))
    assert config.DB_PATH.stat().st_mode & 0o077 == 0


# Files ------------------------------------------------------------------------------


def test_files_are_kept_apart_and_can_be_opened():
    client = TestClient(create_app(make_review=no_model))
    first, second = create(client), create(client)
    assert [d["name"] for d in upload(client, first).json()["documents"]] == ["loan.pdf"]
    assert [d["name"] for d in upload(client, second, "accounts.pdf").json()["documents"]] == ["accounts.pdf"]
    more = upload(client, first, "notes.txt", b"hello").json()
    assert [d["name"] for d in more["documents"]] == ["loan.pdf", "notes.txt"]

    url = f"/api/researches/{first}/documents"
    assert client.get(f"{url}/loan.pdf").content == PDF
    assert client.get(f"{url}/accounts.pdf").status_code == 404
    assert client.get(f"{url}/..%2F..%2Fsecret.pdf").status_code == 404


@pytest.mark.parametrize("name", ["../../evil.pdf", "C:\\temp\\evil.pdf", "..evil.pdf"])
def test_an_upload_stays_in_its_folder(name):
    base = config.UPLOAD_DIR
    client = TestClient(create_app(make_review=no_model))
    assert [d["name"] for d in upload(client, create(client), name).json()["documents"]] == ["evil.pdf"]
    (saved,) = base.rglob("*.pdf")
    assert saved.parent.parent == base


def test_files_we_cannot_read_are_refused():
    client = TestClient(create_app(make_review=no_model))
    refused = upload(client, create(client), "page.html", b"<script>")
    assert refused.status_code == 400 and "cannot be read" in refused.json()["detail"]


def test_one_file_can_be_removed_before_the_start():
    client = TestClient(create_app(make_review=no_model))
    research, other = create(client), create(client)
    for name in ("loan.pdf", "wrong file 100%.pdf"):
        upload(client, research, name)
    upload(client, other)
    url = f"/api/researches/{research}/documents"
    assert [d["name"] for d in client.delete(f"{url}/wrong%20file%20100%25.pdf").json()["documents"]] == ["loan.pdf"]
    assert client.delete(f"{url}/wrong%20file%20100%25.pdf").status_code == 404
    assert client.delete(f"{url}/..%2F..%2Fsecret.pdf").status_code == 404
    assert client.delete(f"{url}/loan.pdf").json()["documents"] == []
    assert [p.name for p in config.UPLOAD_DIR.rglob("*.pdf")] == ["loan.pdf"]  # of the other research
    assert upload(client, research).status_code == 200  # and it can be added again


def test_a_file_in_use_and_the_example_cannot_be_removed():
    client = TestClient(create_app(make_review=fake_review))
    research, sample_research = create(client), example(client)
    refused = client.delete(f"/api/researches/{sample_research}/documents/loan_application.pdf")
    assert refused.status_code == 409 and (sample.PACKAGE / "loan_application.pdf").is_file()

    upload(client, research)
    start(client, research, may_send_names=True)
    shown = wait_for(client, research, "waiting_for_review", "failed")
    url = f"/api/researches/{research}/documents/loan.pdf"
    assert client.delete(url).status_code == 409
    answer(client, research, shown)
    wait_for(client, research, "done", "failed")
    assert client.delete(url).status_code == 409
    assert client.get(url).content == PDF


def test_files_can_be_added_after_the_review_and_checked_again():
    client = TestClient(create_app(make_review=fake_review))
    research = create(client)
    url = f"/api/researches/{research}"
    assert start(client, research, may_send_names=True).status_code == 400  # no files yet
    upload(client, research)
    start(client, research, may_send_names=True)
    answer(client, research, wait_for(client, research, "waiting_for_review"))
    done = wait_for(client, research, "done", "failed")
    assert done["new_files"] == [] and start(client, research, may_send_names=True).status_code == 409  # nothing is new
    assert upload(client, research, "loan.pdf", REPORT).status_code == 409  # the findings quote it

    added = upload(client, research, "late.pdf", REPORT).json()
    assert added["new_files"] == ["late.pdf"] and added["status"] == "done" and added["findings"] == done["findings"]
    assert client.delete(f"{url}/documents/late.pdf").json()["new_files"] == []
    upload(client, research, "late.pdf", REPORT)
    assert start(client, research).status_code == 400  # the names in the new file need a yes too
    assert start(client, research, may_send_names=True).json()["findings"] == []
    again = wait_for(client, research, "waiting_for_review", "failed")
    assert again["new_files"] == [] and again["claims"]
    assert client.delete(f"{url}/documents/late.pdf").status_code == 409
    answer(client, research, again)
    assert wait_for(client, research, "done", "failed")["error"] is None


@pytest.mark.parametrize("stop", ["problem", "power"])
def test_the_older_result_stays_if_checking_again_fails(stop):
    broken = []

    def review(**saved):
        if broken and not saved["run_id"]:
            raise RuntimeError("no credit left")
        return fake_review(**saved)

    client = TestClient(create_app(make_review=review))
    research = create(client)
    upload(client, research)
    start(client, research, may_send_names=True)
    answer(client, research, wait_for(client, research, "waiting_for_review"))
    done = wait_for(client, research, "done")
    upload(client, research, "late.pdf", REPORT)
    broken.append(True)
    start(client, research, may_send_names=True)
    shown = wait_for(client, research, "done", "failed")
    problem = "no credit left"
    if stop == "power":
        saved = store.Store(config.DB_PATH)
        record = saved.get(research)
        earlier = record.model_dump(mode="json", include={"status", "findings", "new_files", "run_ids"})
        saved.change(research, status="running", findings=[], new_files=[], earlier=earlier, run_ids=[*record.run_ids, "new"])
        client = TestClient(create_app(make_review=review))
        shown, problem = client.get(f"/api/researches/{research}").json(), store.STOPPED
        assert store.Store(config.DB_PATH).get(research).run_ids == ["new", *record.run_ids]
    assert shown["status"] == "done" and shown["rerun_error"] == problem and shown["new_files"] == ["late.pdf"]
    assert shown["findings"] == done["findings"] and client.get(shown["files"][0]["url"]).status_code == 200


# An application without an annual report ------------------------------------------------


def only_an_application(client):
    research = create(client)
    upload(client, research, "loan_application.pdf", APPLICATION)
    start(client, research, may_send_names=True, without_report=False)
    return research, wait_for(client, research, "waiting_for_accounts", "waiting_for_review", "failed")


def test_the_user_is_asked_for_the_annual_report_before_the_model_is_used():
    client = TestClient(create_app(make_review=no_model))
    research, shown = only_an_application(client)
    assert shown["status"] == "waiting_for_accounts" and shown["borrower"]
    added = upload(client, research, "annual_report.pdf", REPORT).json()
    assert added["status"] == "not_started" and len(added["documents"]) == 2


def test_with_the_report_nothing_is_asked():
    client = TestClient(create_app(practice=True))
    research = example(client)
    start(client, research, without_report=False)
    shown = wait_for(client, research, "waiting_for_accounts", "waiting_for_review", "failed")
    assert shown["status"] == "waiting_for_review" and "missing-report" not in [c["claim_id"] for c in shown["claims"]]


def test_going_on_without_the_report_is_a_red_flag_in_the_result():
    client = TestClient(create_app(make_review=fake_review))
    research, _ = only_an_application(client)
    assert client.post(f"/api/researches/{research}/start", json={"without_report": True}).status_code == 200  # asked once
    shown = wait_for(client, research, "waiting_for_review", "failed")
    (flag,) = [c for c in shown["claims"] if c["claim_id"] == "missing-report"]
    assert flag["rule_id"] == "accounts_old_or_unaudited" and flag["severity"] == "medium"
    answer(client, research, shown)
    done = wait_for(client, research, "done", "failed")
    assert "No audited annual report" in [f["title"] for f in done["findings"]] and len(done["files"]) == 2


def test_a_report_from_the_web_is_chosen_by_the_user(monkeypatch):
    found = [
        FoundReport(url="https://ir.demo.com/ar.pdf", title="Annual report", site="ir.demo.com", is_file=True),
        FoundReport(url="https://demo.com/investors", title="Investors", site="demo.com", is_file=False),
    ]
    monkeypatch.setattr("fineprint.api.server.find_reports", lambda company: found)
    monkeypatch.setattr("fineprint.api.server.download_report", lambda url, limit: ("ar.pdf", REPORT))
    client = TestClient(create_app(make_review=fake_review))
    research, _ = only_an_application(client)
    url = f"/api/researches/{research}/reports"
    shown = client.post(f"{url}/search", json={"company": " Demo  Trading "}).json()
    assert shown["borrower"] == "Demo Trading" and len(shown["reports"]) == 2 and len(shown["documents"]) == 1
    for other in ("https://evil.example/ar.pdf", found[1].url):
        assert client.post(f"{url}/add", json={"url": other}).status_code == 400
    added = client.post(f"{url}/add", json={"url": found[0].url}).json()
    assert added["web_files"] == {"ar.pdf": found[0].url} and added["status"] == "not_started"
    assert client.post(f"{url}/add", json={"url": found[0].url}).status_code == 409

    start(client, research, may_send_names=True, without_report=False)
    shown = wait_for(client, research, "waiting_for_accounts", "waiting_for_review", "failed")
    assert shown["status"] == "waiting_for_review" and found[0].url in shown["not_checked"]["source of ar.pdf"]


def test_a_refused_download_says_what_to_do(monkeypatch):
    def refuse(url, limit):
        raise CannotAdd("error 429. Open the link")

    report = FoundReport(url="https://ir.demo.com/ar.pdf", title="", site="ir.demo.com", is_file=True)
    monkeypatch.setattr("fineprint.api.server.find_reports", lambda company: [report])
    monkeypatch.setattr("fineprint.api.server.download_report", refuse)
    client = TestClient(create_app(make_review=no_model))
    research, _ = only_an_application(client)
    client.post(f"/api/researches/{research}/reports/search", json={"company": "Demo"})
    answered = client.post(f"/api/researches/{research}/reports/add", json={"url": report.url})
    assert answered.status_code == 502 and "Open the link" in answered.json()["detail"]
    assert client.get(f"/api/researches/{research}").json()["status"] == "waiting_for_accounts"


def test_a_quick_lookup_waits_for_another_one(monkeypatch):
    client = TestClient(create_app(make_review=no_model))
    research = create(client)
    upload(client, research, "notes.txt", b"Ms. Ho Wing Shan")

    def slow(tools):
        time.sleep(0.3)
        return ["Ms. Ho Wing Shan"]

    monkeypatch.setattr("fineprint.api.server.read_everything", slow)
    answers = []
    ask = lambda: answers.append(client.get(f"/api/researches/{research}/privacy").status_code)  # noqa: E731
    both = [threading.Thread(target=ask) for _ in range(2)]
    [thread.start() for thread in both]
    [thread.join() for thread in both]
    assert answers == [200, 200]


def test_the_user_sees_what_is_hidden_and_can_add_to_it():
    client = TestClient(create_app(make_review=fake_review))
    research = create(client)
    url = f"/api/researches/{research}/privacy"
    assert client.get(url).json() == {"found": [], "also_hide": [], "hide_names": True}
    upload(client, research, "notes.txt", b"Ms. Ho Wing Shan runs bamboo garden.")
    assert [w["text"] for w in client.get(url).json()["found"]] == ["Ho Wing Shan"]
    more = client.put(url, json={"also_hide": [" bamboo  garden", "bamboo garden"]}).json()
    assert more["also_hide"] == ["bamboo garden"]
    assert {w["text"] for w in more["found"]} == {"Ho Wing Shan", "bamboo garden"}
    assert client.put(url, json={"also_hide": ["x"]}).status_code == 422
    # A file with the same name can have other words in it.
    client.delete(f"/api/researches/{research}/documents/notes.txt")
    upload(client, research, "notes.txt", b"Mr. Yau Sze Yeung runs it.")
    assert "Yau Sze Yeung" in [w["text"] for w in client.get(url).json()["found"]]

    start(client, research, may_send_names=True)
    wait_for(client, research, "waiting_for_review", "failed")
    assert client.put(url, json={"also_hide": []}).status_code == 409


def test_the_user_can_turn_the_privacy_filter_off(monkeypatch):
    """The choice is saved, reaches the review, and cannot change once something was sent."""
    used = []

    class Spy(CreditReview):
        def __init__(self, *, observe=False, also_hide=(), hide_names=None, **saved):
            used.append(hide_names)
            super().__init__(make_llm(), FAKE_TOOLS, **saved)

    monkeypatch.setattr("fineprint.api.server.CreditReview", Spy)
    monkeypatch.setattr(config, "HIDE_NAMES", True)
    client = TestClient(create_app())
    on, off = example(client), example(client)
    url = f"/api/researches/{off}/privacy"
    assert client.get(url).json()["hide_names"] is True  # unless the user says otherwise
    assert client.put(url, json={"hide_names": False, "also_hide": ["bamboo garden"]}).json()["hide_names"] is False
    client = TestClient(create_app())  # after a restart
    assert client.get(url).json()["hide_names"] is False and client.get(url).json()["also_hide"] == ["bamboo garden"]

    for research in (on, off):
        start(client, research)
        wait_for(client, research, "waiting_for_review", "failed")
    assert used == [True, False]
    assert [client.get(f"/api/researches/{r}").json()["names_hidden"] for r in (on, off)] == [True, False]
    assert client.put(url, json={"hide_names": True, "also_hide": []}).status_code == 409


# The review -------------------------------------------------------------------------


@pytest.mark.parametrize("server_hides, user_hides, may_start", [(True, True, True), (True, False, False), (False, True, False)])
def test_names_are_only_sent_if_the_user_allows_it(monkeypatch, server_hides, user_hides, may_start):
    monkeypatch.setattr(config, "HIDE_NAMES", server_hides)
    client = TestClient(create_app(make_review=no_model))
    research = create(client)
    upload(client, research)
    client.put(f"/api/researches/{research}/privacy", json={"hide_names": user_hides, "also_hide": []})
    first = start(client, research)
    assert first.status_code == (200 if may_start else 400)
    if not may_start:
        assert "allowed to send them" in first.json()["detail"]
        assert client.get(f"/api/researches/{research}").json()["status"] == "not_started"
        assert start(client, research, may_send_names=True).status_code == 200
    wait_for(client, research, "failed")  # or it would still be working during the next test


def test_a_model_on_this_computer_needs_no_permission(monkeypatch):
    monkeypatch.setattr(config, "HIDE_NAMES", False)
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    client = TestClient(create_app(make_review=no_model))
    research = create(client)
    upload(client, research)
    assert start(client, research).status_code == 200
    wait_for(client, research, "failed")


def test_a_problem_is_shown_and_the_next_review_still_works():
    base = config.UPLOAD_DIR
    client = TestClient(create_app(make_review=no_model))
    research = example(client)
    start(client, research)
    assert "never start a real model" in wait_for(client, research, "failed")["error"]
    example(client)
    assert config.UPLOAD_DIR == base


def test_only_one_review_works_at_a_time():
    go_on = threading.Event()

    def slow_review(**saved):
        go_on.wait(10)
        return fake_review(**saved)

    client = TestClient(create_app(make_review=slow_review))
    research, other = example(client), example(client)
    empty = create(client)
    start(client, research)
    assert start(client, other).status_code == 409
    assert client.get(f"/api/researches/{other}").json()["status"] == "not_started"
    assert upload(client, empty).status_code == 409
    assert client.delete(f"/api/researches/{research}").status_code == 409
    assert not list(config.UPLOAD_DIR.rglob("loan.pdf"))
    go_on.set()
    wait_for(client, research, "waiting_for_review")
    assert upload(client, empty).status_code == 200  # waiting for a person does not block others


def test_questions_are_answered_when_the_review_is_done(monkeypatch):
    monkeypatch.setattr(CreditReview, "ask", lambda self, question: Answered(answer=f"About: {question}"))
    client = TestClient(create_app(make_review=fake_review))
    research = example(client)
    start(client, research)
    shown = wait_for(client, research, "waiting_for_review", "failed")
    url, question = f"/api/researches/{research}/questions", {"question": "When are the loans due?"}
    assert client.post(url, json=question).status_code == 409
    answer(client, research, shown)
    assert wait_for(client, research, "done", "failed")["files"]
    assert client.post(url, json=question).json()["answer"] == "About: When are the loans due?"


def test_an_unknown_research_and_a_strange_host_are_refused():
    client = TestClient(create_app(make_review=no_model))
    assert client.get("/api/researches/unknown").status_code == 404
    assert client.delete("/api/researches/unknown").status_code == 404
    assert client.get("/api/settings", headers={"host": "evil.example"}).status_code == 400
