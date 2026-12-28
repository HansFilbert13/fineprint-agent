"""What the main agent may do, and that only the user's click does it."""
import pytest
from test_server import APPLICATION, REPORT, answer, create, example, fake_review, no_model, start, upload, wait_for

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from fineprint import config
from fineprint.agent.actions import ACTIONS, CannotDo, Card, make_card
from fineprint.api.server import _say_card, create_app
from fineprint.api.store import Message, Store
from fineprint.outputs.designs import DESIGNS
from test_server import folders  # noqa: F401  used for every test here


def offer(research, action, status="not_started", /, **arguments):
    """The agent asks for something. Gives back the number of the message."""
    message = Message(role="agent", text="Shall I?", card=make_card(action, arguments, status))
    return Store(config.DB_PATH).add_message(research, message).number


def press(client, research, number, button="approve", **sent):
    return client.post(f"/api/researches/{research}/chat/{number}/{button}", json=sent)


def card_of(answered, number):
    return next(m["card"] for m in answered.json()["messages"] if m["number"] == number)


@pytest.mark.parametrize("name, arguments, status, words", [
    ("delete_research", {}, "done", "no action"),
    ("write_report", {}, "done", "not possible now"),
    ("check_again", {}, "running", "not possible now"),
    ("change_design", {"design": "neon"}, "done", "choose from"),
    ("make_file", {"kind": "song"}, "done", "memo"),
    ("rename", {}, "done", "name"),
    ("rename", {"name": "A", "folder": "/"}, "done", "folder"),
])
def test_an_action_that_is_not_allowed_makes_no_card(name, arguments, status, words):
    with pytest.raises(CannotDo, match=words):
        make_card(name, arguments, status)


def test_every_action_can_be_done_and_says_what_it_does():
    assert set(create_app(make_review=no_model).state.actions) == set(ACTIONS)
    card = make_card("change_design", {"design": "harbour-dusk"}, "done")
    assert card.title == "Change the design to Harbour Dusk" and not card.uses_credit
    assert make_card("rename", {"name": "{design} {x}"}, "done").title.endswith("{design} {x}")


def test_nothing_happens_before_the_click_and_a_second_click_does_nothing():
    client = TestClient(create_app(make_review=no_model))
    research = create(client, name="Before")
    number = offer(research, "rename", name="After")
    assert client.get(f"/api/researches/{research}").json()["name"] == "Before"
    done = press(client, research, number)
    assert done.json()["research"]["name"] == "After" and card_of(done, number)["status"] == "approved"
    assert press(client, research, number).status_code == 409
    assert press(client, research, number, "cancel").status_code == 409
    assert press(client, research, 99).status_code == 404

    other = offer(research, "rename", name="Never")
    assert card_of(press(client, research, other, "cancel"), other)["status"] == "cancelled"
    assert press(client, research, other).status_code == 409
    assert client.get(f"/api/researches/{research}").json()["name"] == "After"


def test_the_names_in_the_files_need_their_own_yes(monkeypatch):
    if hasattr(config, "HIDE_NAMES"):
        monkeypatch.setattr(config, "HIDE_NAMES", False)
    client = TestClient(create_app(make_review=fake_review))
    research = create(client)
    upload(client, research, "loan.pdf", APPLICATION)
    number = offer(research, "start_without_report")
    asked = press(client, research, number)
    assert card_of(asked, number)["status"] == "waiting" and card_of(asked, number)["asks_names"]
    assert asked.json()["research"]["status"] == "not_started"
    assert card_of(press(client, research, number, may_send_names=True), number)["status"] == "approved"
    assert wait_for(client, research, "waiting_for_review", "failed")["error"] is None


def test_a_whole_review_with_approvals_only():
    client = TestClient(create_app(make_review=fake_review))
    research = example(client)
    press(client, research, offer(research, "start_review"))
    shown = wait_for(client, research, "waiting_for_review", "failed")
    number = offer(research, "write_report", "waiting_for_review")
    if any(c["handling"] == "ask" for c in shown["claims"]):  # not before every question has an answer
        assert card_of(press(client, research, number), number)["problem"] == "Answer every question first."
        kept = {c["claim_id"]: "confirmed" for c in shown["claims"]}
        client.put(f"/api/researches/{research}/decisions", json={"decisions": kept})
        number = offer(research, "write_report", "waiting_for_review")
    assert card_of(press(client, research, number), number)["status"] == "approved"
    assert wait_for(client, research, "done", "failed")["findings"]
    done = press(client, research, offer(research, "change_design", "done", design="ledger")).json()
    assert done["research"]["design"] == "ledger"


def test_an_action_that_fails_says_why():
    client = TestClient(create_app(make_review=fake_review))
    research = create(client)
    upload(client, research, "loan.pdf", REPORT)
    start(client, research, may_send_names=True)
    answer(client, research, wait_for(client, research, "waiting_for_review", "failed"))
    wait_for(client, research, "done", "failed")
    number = offer(research, "remove_file", "done", name="loan.pdf")
    card = card_of(press(client, research, number), number)
    assert card["status"] == "failed" and "used in this review" in card["problem"]


def test_a_card_that_was_working_when_the_power_went_off_is_not_done_again():
    client = TestClient(create_app(make_review=no_model))
    research = create(client)
    number = offer(research, "rename", name="After")
    Store(config.DB_PATH).move_card(research, number, "waiting", status="working")
    again = TestClient(create_app(make_review=no_model))
    (message,) = again.get(f"/api/researches/{research}/chat").json()["messages"]
    assert message["card"]["status"] == "failed" and press(again, research, number).status_code == 409


def test_the_agent_is_told_what_it_was_before_so_it_can_go_back():
    client = TestClient(create_app(make_review=no_model))
    research = create(client, name="First")
    old = client.get(f"/api/researches/{research}").json()["design"]
    new = next(design for design in DESIGNS if design != old)
    design = offer(research, "change_design", design=new)
    card = card_of(press(client, research, design), design)
    assert card["before"] == DESIGNS[old] and f"Before: {DESIGNS[old]}" in _say_card(Card(**card))
    name = offer(research, "rename", name="Second")
    assert card_of(press(client, research, name), name)["before"] == "First"
    cancelled = offer(research, "rename", name="Third")
    assert card_of(press(client, research, cancelled, "cancel"), cancelled)["before"] == ""
