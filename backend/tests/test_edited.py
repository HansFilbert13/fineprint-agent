"""The memo and the slides, changed by the user."""
import io

import docx
import pptx
import pytest
from test_server import answer, create, example, fake_review, folders, start, wait_for  # noqa: F401

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from fineprint import config
from fineprint.api import server
from fineprint.api.server import create_app
from fineprint.outputs import files as output_files
from fineprint.outputs.edited import NOTE

ORIGINAL = "Changed by hand"


@pytest.fixture
def done():
    """A finished research: the client, its id and what the screen shows."""
    client = TestClient(create_app(make_review=fake_review))
    research = example(client)
    start(client, research)
    answer(client, research, wait_for(client, research, "waiting_for_review", "failed"))
    return client, research, wait_for(client, research, "done", "failed")


def change_memo(content):
    memo = docx.Document(io.BytesIO(content))
    memo.paragraphs[0].insert_paragraph_before(ORIGINAL)
    return saved(memo)


def saved(document):
    target = io.BytesIO()
    document.save(target)
    return target.getvalue()


def words(content):
    return "\n".join(p.text for p in docx.Document(io.BytesIO(content)).paragraphs)


def save(client, research, shown, number, content, name=None):
    return client.put(
        f"/api/researches/{research}/files/{number}",
        data={"name": name or shown["files"][number]["file_name"]}, files={"file": ("edited", content)},
    )


def test_an_edited_memo_replaces_the_original_until_the_user_goes_back(done):
    client, research, shown = done
    memo, slides = shown["files"]
    before = client.get(memo["url"]).content
    once = save(client, research, shown, 0, change_memo(before)).json()
    new, same = once["files"]
    assert new["is_edited"] and new["kind"] == "memo" and new["name"] == "Credit memo" and "-edited-memo.docx" in new["file_name"]
    assert new["url"] != memo["url"] and same == slides
    content = client.get(new["url"]).content
    assert ORIGINAL in words(content) and words(content).count(NOTE) == 1

    twice = save(client, research, once, 0, change_memo(content)).json()  # its own words are not repeated
    content = client.get(twice["files"][0]["url"]).content
    assert twice["files"][0]["url"] != new["url"] and words(content).count(ORIGINAL) == 2 and words(content).count(NOTE) == 1

    again = TestClient(create_app(make_review=fake_review))  # after a restart
    url = f"/api/researches/{research}"
    assert again.get(url).json()["files"] == twice["files"]
    back = again.delete(f"{url}/files/0/edit", params={"name": new["file_name"]}).json()
    assert back["files"] == shown["files"] and again.get(memo["url"]).content == before
    assert not list(config.RUN_DIR.glob("*-edited-*"))


def test_an_edited_deck_says_so_on_its_last_slide(done):
    client, research, shown = done
    deck = pptx.Presentation(io.BytesIO(client.get(shown["files"][1]["url"]).content))
    now = save(client, research, shown, 1, saved(deck)).json()["files"][1]
    slides = pptx.Presentation(io.BytesIO(client.get(now["url"]).content)).slides
    said = [[s.text_frame.text for s in slide.shapes if s.has_text_frame].count(NOTE) for slide in slides]
    assert said == [0] * (len(said) - 1) + [1]


def test_edits_stay_with_their_design_and_are_there_again_when_the_user_comes_back(done):
    client, research, shown = done
    url = f"/api/researches/{research}/design"
    edited = save(client, research, shown, 0, change_memo(client.get(shown["files"][0]["url"]).content)).json()
    other = client.post(url, json={"design": "ledger"}).json()["files"]
    assert not other[0]["is_edited"] and ORIGINAL not in words(client.get(other[0]["url"]).content)
    # The other design is on the screen now, so an editor that is still open must not change it.
    late = save(client, research, edited, 0, b"")
    assert late.status_code == 409 and "Download your version" in late.json()["detail"]
    back = client.post(url, json={"design": shown["design"]}).json()["files"]
    assert back[0]["is_edited"] and ORIGINAL in words(client.get(back[0]["url"]).content)


@pytest.mark.parametrize("content", [b"", b"not a file", b"PK\x03\x04 broken"])
def test_a_damaged_file_changes_nothing(done, content):
    client, research, shown = done
    assert save(client, research, shown, 0, content).status_code == 400
    assert client.get(f"/api/researches/{research}").json()["files"] == shown["files"]
    assert not list(config.RUN_DIR.glob("*-edited-*"))


def test_the_pdf_copy_follows_the_edit(monkeypatch):
    def fake_pdf(path):
        target = output_files.Path(path).with_suffix(".pdf")
        target.write_bytes(b"PDF of " + target.name.encode())
        return str(target)

    monkeypatch.setattr(output_files, "to_pdf", fake_pdf)
    monkeypatch.setattr(server, "to_pdf", fake_pdf)
    client = TestClient(create_app(make_review=fake_review))
    research = create(client, outputs=["memo"])
    client.post(f"/api/researches/{research}/example")
    start(client, research)
    answer(client, research, wait_for(client, research, "waiting_for_review", "failed"))
    shown = wait_for(client, research, "done", "failed")
    assert [f["name"] for f in shown["files"]] == ["Credit memo", "Credit memo (PDF)"]
    assert save(client, research, shown, 1, b"%PDF").status_code == 400  # a PDF is only a copy
    memo = change_memo(client.get(shown["files"][0]["url"]).content)
    edited = save(client, research, shown, 0, memo).json()
    assert [f["is_edited"] for f in edited["files"]] == [True, True]
    assert b"-edited-memo.pdf" in client.get(edited["files"][1]["url"]).content

    monkeypatch.setattr(server, "to_pdf", lambda path: None)  # LibreOffice fails, so an old copy must not stay
    now = save(client, research, edited, 0, memo).json()
    assert [f["name"] for f in now["files"]] == ["Credit memo"]
    back = client.delete(f"/api/researches/{research}/files/0/edit", params={"name": now["files"][0]["file_name"]}).json()
    assert back["files"] == shown["files"]


def test_deleting_the_research_deletes_the_edited_files(done):
    client, research, shown = done
    save(client, research, shown, 0, change_memo(client.get(shown["files"][0]["url"]).content))
    assert list(config.RUN_DIR.glob("*-edited-*"))
    client.delete(f"/api/researches/{research}")
    assert list(config.RUN_DIR.iterdir()) == []
