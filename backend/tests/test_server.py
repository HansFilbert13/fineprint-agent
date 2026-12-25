"""The server, with a fake LLM or prepared answers. No model and no API key."""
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
from fineprint.api.server import create_app
from fineprint.outputs import files, sample

PDF = (sample.PACKAGE / "announcement.pdf").read_bytes()


@pytest.fixture(autouse=True)
def folders(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RUN_DIR", tmp_path / "runs")
    monkeypatch.setattr(files, "to_pdf", lambda path: None)
    monkeypatch.setattr(config, "LLM_PROVIDER", "scnet")


def no_model():
    raise AssertionError("a test must never start a real model")


def wait_for(client, run_id, *statuses):
    for _ in range(400):
        run = client.get(f"/api/runs/{run_id}").json()
        if run["status"] in statuses:
            return run
        time.sleep(0.05)
    raise AssertionError(f"still {run['status']}")


def upload(client, name="loan.pdf", content=PDF, **query):
    return client.post("/api/cases", files=[("files", (name, content))], params=query)


def test_the_whole_flow_in_practice_mode():
    client = TestClient(create_app(practice=True))
    assert client.get("/api/settings").json() == {"model": "Prepared answers", "sends_to": None, "practice": True}
    case = client.post("/api/cases/example").json()
    assert [d["pages"] for d in case["documents"]] == [1, 6, 1]

    run_id = client.post("/api/runs", json={"case_id": case["case_id"]}).json()["run_id"]
    run = wait_for(client, run_id, "waiting_for_review", "failed")
    steps = [step["text"] for step in run["activity"]]
    assert "Read annual_report.pdf, page 6" in steps and "Challenged claim 13" in steps

    def open_step(text):
        return client.get(f"/api/runs/{run_id}/steps/{steps.index(text) + 1}").json()

    call, result = open_step("Read annual_report.pdf, page 6")
    assert call["text"] == 'get_page(doc_id="annual_report.pdf", page=6)'
    assert "Notes to the financial statements" in result["text"]
    request, reply = open_step("Challenged claim 1")
    assert request["title"] == "Request to the model, as the skeptic" and len(request["text"]) > 100
    assert "verdict" in reply["text"]
    assert client.get(f"/api/runs/{run_id}/steps/0").status_code == 404
    assert client.get(f"/api/runs/{run_id}/steps/{len(steps) + 1}").status_code == 404

    ids = [claim["claim_id"] for claim in run["claims"]]
    decisions = {i: "confirmed" for i in ids} | {ids[0]: "rejected"}
    missing = client.post(f"/api/runs/{run_id}/decisions", json={"decisions": {ids[0]: "confirmed"}})
    assert missing.status_code == 400
    assert client.post(f"/api/runs/{run_id}/decisions", json={"decisions": decisions}).json()["status"] == "writing"

    run = wait_for(client, run_id, "done", "failed")
    assert run["error"] is None
    assert f"f-{ids[0]}" not in [f["finding_id"] for f in run["findings"]]
    assert run["not_checked"][ids[0]].startswith("removed by the reviewer")
    assert [f["kind"] for f in run["files"]] == ["memo", "slides"]
    assert [f["file_name"].rsplit(".")[-1] for f in run["files"]] == ["docx", "pptx"]
    for file in run["files"]:
        assert client.get(file["url"]).content.startswith(b"PK")
    assert client.post(f"/api/runs/{run_id}/decisions", json={"decisions": decisions}).status_code == 409
    assert not list(config.RUN_DIR.glob("*.jsonl")) and list(config.RUN_DIR.glob("practice/*.jsonl"))


def test_practice_mode_never_answers_about_your_own_files():
    client = TestClient(create_app(practice=True))
    assert upload(client).status_code == 409


def test_files_are_kept_apart_and_can_be_opened():
    client = TestClient(create_app(make_review=no_model))
    first = upload(client).json()
    second = upload(client, "accounts.pdf").json()
    assert [d["name"] for d in first["documents"]] == ["loan.pdf"]
    assert [d["name"] for d in second["documents"]] == ["accounts.pdf"]
    more = upload(client, "notes.txt", b"hello", case_id=first["case_id"]).json()
    assert [d["name"] for d in more["documents"]] == ["loan.pdf", "notes.txt"]

    url = f"/api/cases/{first['case_id']}/documents"
    assert client.get(f"{url}/loan.pdf").content == PDF
    assert client.get(f"{url}/accounts.pdf").status_code == 404
    assert client.get(f"{url}/..%2F..%2Fsecret.pdf").status_code == 404


@pytest.mark.parametrize("name", ["../../evil.pdf", "C:\\temp\\evil.pdf", "..evil.pdf"])
def test_an_upload_stays_in_its_folder(name):
    base = config.UPLOAD_DIR
    case = upload(TestClient(create_app(make_review=no_model)), name).json()
    assert [d["name"] for d in case["documents"]] == ["evil.pdf"]
    (saved,) = base.rglob("*.pdf")
    assert saved.parent.parent == base


def test_files_we_cannot_read_are_refused():
    client = TestClient(create_app(make_review=no_model))
    answer = upload(client, "page.html", b"<script>")
    assert answer.status_code == 400 and "cannot be read" in answer.json()["detail"]


def test_real_borrower_files_are_not_sent_to_an_online_model(monkeypatch):
    client = TestClient(create_app(make_review=no_model))
    case_id = upload(client).json()["case_id"]
    refused = client.post("/api/runs", json={"case_id": case_id})
    assert refused.status_code == 400 and "made-up" in refused.json()["detail"]
    # A model on this computer sends nothing away, so there is nothing to confirm.
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    assert client.post("/api/runs", json={"case_id": case_id}).status_code == 200


def test_a_problem_is_shown_and_the_next_review_still_works():
    base = config.UPLOAD_DIR
    client = TestClient(create_app(make_review=no_model))
    case = client.post("/api/cases/example").json()
    run_id = client.post("/api/runs", json={"case_id": case["case_id"]}).json()["run_id"]
    assert "never start a real model" in wait_for(client, run_id, "failed")["error"]
    assert client.post("/api/cases/example").status_code == 200
    assert config.UPLOAD_DIR == base


def test_only_one_review_works_at_a_time():
    go_on = threading.Event()

    def slow_review():
        go_on.wait(10)
        return CreditReview(make_llm(), FAKE_TOOLS)

    client = TestClient(create_app(make_review=slow_review))
    case = client.post("/api/cases/example").json()
    run_id = client.post("/api/runs", json={"case_id": case["case_id"]}).json()["run_id"]
    assert client.post("/api/runs", json={"case_id": case["case_id"]}).status_code == 409
    assert upload(client).status_code == 409
    assert not list(config.UPLOAD_DIR.rglob("loan.pdf"))
    go_on.set()
    wait_for(client, run_id, "waiting_for_review")
    assert upload(client).status_code == 200  # waiting for a person does not block others


def test_questions_are_answered_when_the_review_is_done(monkeypatch):
    monkeypatch.setattr(CreditReview, "ask", lambda self, question: Answered(answer=f"About: {question}"))
    client = TestClient(create_app(make_review=lambda: CreditReview(make_llm(), FAKE_TOOLS)))
    case = client.post("/api/cases/example").json()
    run_id = client.post("/api/runs", json={"case_id": case["case_id"]}).json()["run_id"]
    run = wait_for(client, run_id, "waiting_for_review", "failed")
    question = {"question": "When are the loans due?"}
    assert client.post(f"/api/runs/{run_id}/questions", json=question).status_code == 409
    client.post(f"/api/runs/{run_id}/decisions", json={"decisions": {c["claim_id"]: "confirmed" for c in run["claims"]}})
    assert wait_for(client, run_id, "done", "failed")["files"]
    assert client.post(f"/api/runs/{run_id}/questions", json=question).json()["answer"] == "About: When are the loans due?"


def test_a_forgotten_run_and_a_strange_host_are_refused():
    client = TestClient(create_app(make_review=no_model))
    assert client.get("/api/runs/unknown").status_code == 404
    assert client.get("/api/settings", headers={"host": "evil.example"}).status_code == 400
